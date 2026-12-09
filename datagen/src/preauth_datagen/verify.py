"""End-to-end checks of the generated corpus, independent of the PDF drawing calls."""

import argparse
import json
import re
import shutil
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from subprocess import run

from PIL import Image

from .adjudicate import BillLine, Claim, Cover, PEDClue, adjudicate, deadline, item_index, money
from .clinical import EPISODES
from .degrade import raster_page
from .documents import BILL, FORM, NOTE, SCHEDULE
from .generate import LANE_ORDER
from .pdf_base import STYLES, indian_amount
from .reference import DATA, REFERENCE, _json_value, load_policies, read_json
from .scenarios import SAMPLE_CASE_IDS, SCENARIOS


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _pdf_pages(path):
    text = run(['pdftotext', '-layout', str(path), '-'], check=True, capture_output=True).stdout.decode()
    return text.rstrip('\f').split('\f')


def _space(text):
    return ' '.join(text.split())


def _fields(bundle, truth):
    pdfs = {}
    for document, meta in truth['documents'].items():
        pages = _pdf_pages(bundle / document)
        _check(len(pages) == meta['page_count'], f'{document}: page count')
        for key, item in meta['fields'].items():
            number = item['page']
            _check(1 <= number <= len(pages), f'{document}: invalid source page for {key}')
            if item.get('raster') or 'printed' not in item:
                continue
            expected = item['printed']
            expected = _space(' '.join(expected) if isinstance(expected, list) else expected)
            found = _space(pages[number - 1])
            # Poppler sometimes inserts a visual space between glyphs of the script face.
            if expected not in found and meta.get('writing_style', 'typed') != 'typed':
                expected, found = expected.replace(' ', ''), found.replace(' ', '')
            _check(expected in found, f'{document} p{number} {key}: expected {expected!r}')
        pdfs[document] = pages
    return pdfs


def _priced_lines(truth, pages, pre):
    key = 'pre_auth_estimate' if pre else 'bill'
    path = FORM if pre else BILL
    order = ('id', 'particulars', 'qty', 'rate', 'amount') if pre else STYLES[truth['hospital_id']].bill_columns
    lines, totals_by_category = [], Counter()
    for data in truth[key]['lines']:
        origin = data['source']
        _check(origin['document'] == path, f'{key}: wrong citation for {data["id"]}')
        number = origin['page']
        _check(1 <= number <= len(pages[path]), f'{key}: bad page for {data["id"]}')
        on = date.fromisoformat(data['service_date'])
        rate, amount = money(data['rate_inr']), money(data['amount_inr'])
        cells = {'id': data['id'], 'date': on.strftime('%d/%m/%y'), 'particulars': data['particulars'],
                 'qty': str(data['quantity']), 'rate': indian_amount(rate), 'amount': indian_amount(amount)}
        expected = ' '.join(cells[k] for k in order)
        visible_rows = {_space(row) for row in pages[path][number - 1].splitlines()}
        _check(expected in visible_rows, f'{path} p{number}: cannot find row {expected!r}')
        _check(amount == money(rate * data['quantity']), f'{key}: bad extension on {data["id"]}')
        totals_by_category[data['category']] += amount
        lines.append(BillLine(data['id'], on, data['category'], data['particulars'], data['quantity'], rate,
                              amount, data['room_sensitive']))
    target_field = 'estimated_total_inr' if pre else 'stated_total_inr'
    fields = truth['documents'][path]['fields']
    stated = money(truth[key]['stated_total_inr'])
    _check(stated == money(fields[target_field]['value']), f'{path}: grand total not tied to source')
    if not pre:
        for category, total in totals_by_category.items():
            _check(money(fields[f'subtotal_{category}_inr']['value']) == total, f'{path}: wrong {category} subtotal')
    observed = sum(totals_by_category.values())
    deliberate = not pre and truth['scenario_tags'][0] == 'bill_totals_mismatch'
    _check((observed != stated) == deliberate, f'{path}: unexpected total {observed} vs stated {stated}')
    return tuple(lines), stated


def _get(truth, path, name):
    return truth['documents'][path]['fields'][name]['value']


def _verify_results(truth, pages, policy, hospital, room_order, tariffs, items):
    def date_field(name):
        return date.fromisoformat(_get(truth, SCHEDULE, name))

    admit_at = datetime.fromisoformat(truth['admission_at'])
    discharge = datetime.fromisoformat(truth['discharge_at'])
    cover = Cover(date_field('continuous_since'), date_field('valid_from'), date_field('valid_through'),
                  _get(truth, SCHEDULE, 'age_at_enrolment'), money(_get(truth, SCHEDULE, 'used_inr')),
                  tuple(_get(truth, SCHEDULE, 'declared_ped')))
    _check(cover.continuous_from < admit_at.date() and
           cover.continuous_from <= cover.valid_from <= admit_at.date() <= discharge.date() <= cover.valid_through,
           'inception, active term and episode dates out of order')
    _check(admit_at < discharge, 'admission at or after discharge')
    for path, document in truth['documents'].items():
        if document['type'] == 'investigation':
            collected = datetime.fromisoformat(_get(truth, path, 'collected_at'))
            reported = datetime.fromisoformat(_get(truth, path, 'reported_at'))
            received = datetime.fromisoformat(_get(truth, FORM, 'receipt_at'))
            _check(admit_at <= collected < reported <= received, f'{path}: inconsistent specimen/report dates')
    mismatches = tuple(f'Request {label} differs from the member schedule.'
                       for key, label in [('patient_name', 'patient name'), ('policy_number', 'policy number')]
                       if _get(truth, FORM, key) != _get(truth, SCHEDULE, key))
    facts = truth['facts']
    clues = tuple(PEDClue(c['icd10'], date.fromisoformat(c['treatment_on']), c['text']) for c in facts['ped_clues'])
    _check(all(c.text in _get(truth, NOTE, 'home_medications') for c in clues), 'PED clue has no note support')
    _check(facts['diagnosis_code'] == _get(truth, FORM, 'icd10'), 'case diagnosis not tied to request')
    _check(facts['accident'] == _get(truth, FORM, 'accident'), 'case accident not tied to request')
    _check(facts['room_category'] == _get(truth, BILL, 'room_category'), 'case room not tied to bill')
    for stage, result in truth['adjudication'].items():
        pre = stage == 'PRE_AUTH'
        path = FORM if pre else BILL
        lines, total = _priced_lines(truth, pages, pre)
        _check(all(admit_at.date() <= line.service_date <= discharge.date() for line in lines),
               f'{stage}: service date outside stay')
        receipt = datetime.fromisoformat(_get(truth, path, 'receipt_at'))
        clock = truth['clock'][stage]
        _check(admit_at <= receipt <= discharge and clock['received_at'] == receipt.isoformat()
               and clock['deadline_at'] == deadline(stage, receipt).isoformat(), f'{stage}: clock not tied to receipt')
        _check(not clock['query_pauses_clock'], f'{stage}: pause not supported in fixtures')
        docs = frozenset(d['type'] for d in truth['documents'].values()
                         if stage == d['stage'] and d['role'] == 'hospital_submission')
        proc = facts['stages'][stage]['procedure_code']
        billing_sheet = FORM if pre else 'discharge/discharge_summary.pdf'
        if billing_sheet in truth['documents']:
            _check(proc == _get(truth, billing_sheet, 'procedure_code'), f'{stage}: procedure not tied to document')
        package_inr = tariffs.get(proc)
        claim = Claim(stage, admit_at.date(), cover, hospital['hospital_id'], hospital['network'], facts['room_category'],
                      hospital['rooms'], room_order, facts['diagnosis_code'], proc, (EPISODES[proc].dx,), lines,
                      total, docs, facts['accident'], tuple(facts['exclusion_codes']), tuple(facts['related_ped']),
                      clues, mismatches, facts['stages'][stage]['eyes_treated'],
                      money(package_inr) if package_inr is not None else None)
        fresh = adjudicate(policy, claim, items)
        fresh = json.loads(json.dumps(fresh, default=_json_value))
        # Citations are joined after pure adjudication. Compare all computed fields and values.
        def without_citations(node):
            if isinstance(node, dict):
                return {k: without_citations(v) for k, v in node.items() if k not in {'evidence', 'tariff_reference'}}
            if isinstance(node, list):
                return [without_citations(v) for v in node]
            return node

        _check(fresh == without_citations(result), f'{stage}: recomputed adjudication differs from truth')
        if result['pricing_status'] == 'PROVISIONAL':
            pending = {line.id: line.amount for line in lines}
            for d in result['deductions']:
                _check(sum(money(v) for v in d['line_amounts'].values()) == money(d['amount']),
                       f'{stage}: deduction allocations do not sum')
                _check({e['line_id'] for e in d['evidence']} == set(d['bill_lines']) == set(d['line_amounts']),
                       f'{stage}: deduction evidence does not match line IDs')
                for line_id, cut in d['line_amounts'].items():
                    pending[line_id] -= money(cut)
                    _check(pending[line_id] >= 0, f'{stage}: double deduction on {line_id}')
            _check(sum(pending.values()) == money(result['payable_amount']), f'{stage}: wrong final reconciliation')
    _check(truth['expected_lane'] == max((a['expected_lane'] for a in truth['adjudication'].values()),
                                        key=LANE_ORDER.__getitem__), 'case lane is not the maximum of stage lanes')


def _clauses(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == 'clause':
                yield item
            else:
                yield from _clauses(item)


def verify_all() -> None:
    policies = load_policies()
    hospitals = read_json(REFERENCE / 'hospitals.json')
    providers = {h['hospital_id']: h for h in hospitals['hospitals']}
    cards = {c['hospital_id']: c['package_inr'] for c in read_json(REFERENCE / 'tariffs.json')['network_tariffs']}
    items = item_index(read_json(REFERENCE / 'non_payables.json')['items'])
    generated = DATA / 'generated' / 'cases'
    counts = Counter()
    for case_id, scenario in SCENARIOS.items():
        bundle = generated / case_id
        truth = read_json(bundle / 'truth.json')
        _check(truth['case_id'] == case_id and truth['scenario_tags'][0] == scenario.tag, f'{case_id}: wrong metadata')
        try:
            pages = _fields(bundle, truth)
            _verify_results(truth, pages, policies[truth['policy_id']], providers[truth['hospital_id']],
                            tuple(hospitals['room_order']), cards.get(truth['hospital_id'], {}), items)
            docs = {str(p.relative_to(bundle)) for p in bundle.rglob('*.pdf')}
            _check(docs == truth['documents'].keys(), 'actual PDF paths differ from manifest')
            images = {(i['document'], i['page']) for i in truth['degradation']['pages']}
            _check(images == {(p, n) for p, v in pages.items() for n in range(1, len(v) + 1)}, 'JPEG page coverage')
            _check({i['image'] for i in truth['degradation']['pages']} ==
                   {str(p.relative_to(bundle)) for p in (bundle / 'degraded').glob('*.jpg')}, 'JPEG file set mismatch')
            for image in truth['degradation']['pages']:
                with Image.open(bundle / image['image']) as page:
                    _check(page.format == 'JPEG', 'not a JPEG')
                    page.verify()
            original = (bundle / 'truth.json').read_bytes()
            _check(original == (DATA / 'truth' / f'{case_id}.json').read_bytes(), 'compact truth differs')
            if case_id in SAMPLE_CASE_IDS:
                sample = DATA / 'samples' / case_id
                _check(original == (sample / 'truth.json').read_bytes(), 'sample truth differs')
                _check(2 <= len(list((sample / 'degraded').glob('*.jpg'))) <= 3, 'wrong sample image count')
                for p in pages:
                    _check((bundle / p).read_bytes() == (sample / p).read_bytes(), f'sample PDF differs: {p}')
            fields = [f for doc in truth['documents'].values() for f in doc['fields'].values()]
            counts.update({'PDFs': len(pages), 'pages': sum(map(len, pages.values())), 'JPEGs': len(images),
                           'text field anchors': sum(not f.get('raster') for f in fields),
                           'raster field anchors': sum(bool(f.get('raster')) for f in fields),
                           'bill lines': len(truth['bill']['lines']), 'estimate lines': len(truth['pre_auth_estimate']['lines'])})
        except (ValueError, OSError) as e:
            raise SystemExit(f'{case_id}: {e}') from e
    for policy_id, policy in policies.items():
        pages = _pdf_pages(REFERENCE / 'policies' / f'{policy_id}.pdf')
        _check(len(pages) == 8, f'{policy_id}: expected 8 policy pages')
        for clause in _clauses(policy):
            page = pages[int(clause.split('.')[0]) - 1]
            _check(re.search(rf'(?m)^\s*{re.escape(clause)}\s+\w', page), f'{policy_id}: missing clause {clause}')
    print(f'{len(SCENARIOS)} cases verified: ' + ', '.join(f'{v} {k}' for k, v in counts.items()) +
          f'; {len(policies)} policy wordings and their clause references.')


def _tokens(text):
    return Counter(re.findall(r'[a-z0-9]+', text.casefold()))


def ocr_report():
    output = DATA / 'generated' / 'qc'
    output.mkdir(parents=True, exist_ok=True)
    for case_id, path, p in [('PA-001', FORM, 1), ('PA-027', BILL, 1), ('PA-005', NOTE, 1)]:
        bundle = DATA / 'generated' / 'cases' / case_id
        reference = _tokens(_pdf_pages(bundle / path)[p - 1])
        truth = read_json(bundle / 'truth.json')
        clean_path = output / f'{case_id}-{Path(path).stem}-p{p:02}-clean.png'
        raster_page(bundle / path, p, 200).save(clean_path)
        photo = next(i['image'] for i in truth['degradation']['pages'] if (i['document'], i['page']) == (path, p))
        for item, variant in ((clean_path, 'clean'), (bundle / photo, truth['degradation']['level'])):
            output_text = run(['tesseract', str(item), 'stdout', '-l', 'eng', '--psm', '3'], check=True,
                              capture_output=True).stdout.decode()
            extracted = _tokens(output_text)
            shared = sum((reference & extracted).values())
            print(f'{case_id} {Path(path).stem} p{p} {variant}: {shared}/{reference.total()} '
                  f'({shared/reference.total():.1%}) reference tokens found; {extracted.total()} OCR tokens.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ocr', action='store_true', help='Also compare three clean pages and three degraded pages using Tesseract.')
    args = parser.parse_args()
    commands = ['pdftotext', 'pdftoppm', 'tesseract'] if args.ocr else ['pdftotext']
    for command in commands:
        if not shutil.which(command):
            parser.error(f'{command} is required for the requested checks')
    verify_all()
    if args.ocr:
        ocr_report()


if __name__ == '__main__':
    main()
