"""Command-line build of the synthetic reference and two-stage fixtures."""

import argparse
import shutil
from collections import Counter
from dataclasses import asdict
from datetime import timedelta
from pathlib import Path

from .adjudicate import adjudicate, deadline, item_index
from .degrade import LEVELS, degrade_page, downsample
from .documents import BILL, CARD, CBC, FORM, INVESTIGATION, NOTE, SCHEDULE, SUMMARY, render_case, script_face
from .fixtures import Case, build_case
from .policy_pdf import render_policy
from .reference import DATA, REFERENCE, load_policies, read_json, tariff_book, write_json
from .scenarios import HEAVY_CASE_IDS, SAMPLE_CASE_IDS, SCENARIOS, SCRIPT_CASE_IDS

DEFAULT_SEED = 20261209
LANE_ORDER = {'GREEN': 0, 'AMBER': 1, 'RED': 2}
KNOWN_PDFS = {BILL, CARD, CBC, FORM, INVESTIGATION, NOTE, SCHEDULE, SUMMARY}


def _image_name(path: str, page: int) -> str:
    return f'degraded/{path.removesuffix(".pdf").replace("/", "__")}__p{page:02}.jpg'


def field_source(documents: dict, path: str, key: str):
    return {'document': path, 'page': documents[path]['fields'][key]['page'], 'field': key}


def _sources(result: dict, documents: dict, lines: list[dict], stage: str) -> None:
    line_sources = {line['id']: line['source'] | {'line_id': line['id']} for line in lines}
    for item in [*result['deductions'], *result['warnings']]:
        if 'bill_lines' in item:
            item['evidence'] = [line_sources[line] for line in item['bill_lines']]
        if item['code'] == 'TARIFF_ABOVE_TOLERANCE':
            item['tariff_reference'] = 'reference/tariffs.json'
        if item['code'] == 'UNDECLARED_PED_CLUE':
            item['evidence'] = [field_source(documents, NOTE, 'home_medications'),
                                field_source(documents, SCHEDULE, 'declared_ped')]
        if item['code'] == 'DIAGNOSIS_PROCEDURE_MISMATCH':
            path = FORM if stage == 'PRE_AUTH' else SUMMARY
            item['evidence'] = [field_source(documents, NOTE, 'assessment')]
            if path in documents:
                item['evidence'].append(field_source(documents, path, 'procedure'))
    for reason in result['eligibility']['reasons']:
        code = reason['code']
        if code == 'IDENTITY_MISMATCH':
            reason['evidence'] = [field_source(documents, d, field) for d in (FORM, SCHEDULE)
                                  for field in ('patient_name', 'policy_number')]
        elif code in {'INITIAL_WAIT', 'SPECIFIC_WAIT', 'PED_WAIT'}:
            reason['evidence'] = [field_source(documents, SCHEDULE, 'continuous_since'),
                                  field_source(documents, FORM, 'icd10')]
            if code == 'PED_WAIT':
                reason['evidence'].append(field_source(documents, SCHEDULE, 'declared_ped'))
        elif code == 'INVESTIGATION_ONLY':
            reason['evidence'] = [field_source(documents, NOTE, 'history')]


def make_truth(case: Case, directory: Path, item_aliases: dict, level: str, hand,
               *, degraded: bool, seed: int) -> dict:
    documents, estimate, bill = render_case(directory, case, hand)
    images = []
    for path, info in documents.items():
        if degraded:
            for page in range(1, info['page_count'] + 1):
                output = _image_name(path, page)
                degrade_page(directory / path, page, level, f'{seed}:{case.id}:{path}:{page}',
                             case.provider['hospital_id'], directory / output)
                images.append({'document': path, 'page': page, 'image': output})
    for path in KNOWN_PDFS - documents.keys():
        (directory / path).unlink(missing_ok=True)
    # Only remove stale JPEGs using the generator's own page naming convention.
    current = {i['image'] for i in images}
    for jpg in (directory / 'degraded').glob('*__p[0-9][0-9].jpg'):
        if jpg.relative_to(directory).as_posix() not in current:
            jpg.unlink()
    results, claims = {}, {}
    for stage, rows, expected in [('PRE_AUTH', estimate, case.scenario.pre_lane),
                                  ('DISCHARGE', bill, case.scenario.discharge_lane)]:
        doc_types = frozenset(v['type'] for v in documents.values()
                              if v['stage'] == stage and v['role'] == 'hospital_submission')
        claim = case.claim(stage, doc_types)
        result = adjudicate(case.policy, claim, item_aliases)
        if result['expected_lane'] != expected:
            raise ValueError(f'{case.id}/{stage}: expected {expected}; got {result["expected_lane"]}: '
                             f'{result["routing_reasons"]}; deductions: {result["deductions"]}')
        _sources(result, documents, rows, stage)
        results[stage] = result
        claims[stage] = {'procedure_code': claim.procedure_code, 'eyes_treated': claim.eyes_treated,
                         'agreed_package_inr': claim.package_inr, 'compatible_diagnoses': claim.procedure_diagnoses}
    tags = [case.scenario.tag]
    if hand:
        tags.append('handwriting_style')
    if case.scenario.extras:
        tags.extend(f'list_{number.lower()}' for number in
                    dict.fromkeys(code.split('-')[0] for code in case.scenario.extras))
    clocks = {}
    for stage, stamp, doc in [('PRE_AUTH', case.pre_receipt, FORM), ('DISCHARGE', case.discharge_receipt, BILL)]:
        question_at = stamp + timedelta(minutes=22) if results[stage]['missing_documents'] else None
        clocks[stage] = {'received_at': stamp, 'deadline_at': deadline(stage, stamp),
                         'query_at': question_at, 'query_pauses_clock': False,
                         'receipt_evidence': field_source(documents, doc, 'receipt_at')}
    dx = case.claim('DISCHARGE', frozenset())
    return {
        'schema_version': 1, 'synthetic': True, 'seed': seed, 'case_id': case.id, 'scenario_tags': tags,
        'policy_id': case.policy['policy_id'], 'hospital_id': case.provider['hospital_id'], 'currency': 'INR',
        'policy_sources': {
            'wording': f'reference/policies/{case.policy["policy_id"]}.pdf',
            'rules': f'reference/policies/{case.policy["policy_id"]}.rules.json',
            'member_schedule': SCHEDULE,
        },
        'admission_at': case.admission_at, 'discharge_at': case.discharge_at,
        'facts': {'diagnosis_code': dx.diagnosis_code, 'accident': dx.accident,
                  'exclusion_codes': dx.exclusion_codes, 'related_ped': dx.related_ped,
                  'ped_clues': [asdict(clue) for clue in dx.ped_clues],
                  'room_category': dx.room_category, 'stages': claims},
        'clock': clocks,
        'degradation': {'level': level, 'settings': asdict(LEVELS[level]), 'pages': images},
        'documents': documents,
        'pre_auth_estimate': {'stated_total_inr': case.estimate_inr, 'lines': estimate},
        'bill': {'stated_total_inr': case.billed_inr, 'lines': bill},
        'adjudication': results,
        'expected_lane': max((r['expected_lane'] for r in results.values()), key=LANE_ORDER.__getitem__),
    }


def _publish_sample(case_path: Path, truth: dict) -> None:
    path = DATA / 'samples' / case_path.name
    for relative in truth['documents']:
        target = path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(case_path / relative, target)
    for relative in KNOWN_PDFS - truth['documents'].keys():
        (path / relative).unlink(missing_ok=True)
    wanted = (NOTE, BILL) if 'handwriting_style' in truth['scenario_tags'] else (FORM, BILL)
    sample_images = {_image_name(doc, 1) for doc in wanted}
    sample_images.add(_image_name(BILL, truth['documents'][BILL]['page_count']))
    for image in sorted(sample_images):
        downsample(case_path / image, path / image)
    for jpg in (path / 'degraded').glob('*__p[0-9][0-9].jpg'):
        if jpg.relative_to(path).as_posix() not in sample_images:
            jpg.unlink()
    shutil.copyfile(case_path / 'truth.json', path / 'truth.json')


def _scenario_index(truths: list[dict]) -> None:
    counts = Counter(row['expected_lane'] for row in truths)
    header = [
        '# Synthetic case matrix', '',
        f'Default seed: `{DEFAULT_SEED}`. {len(truths)} admissions, each with two stages. '
        f'Case lanes: **{counts["GREEN"]} GREEN / {counts["AMBER"]} AMBER / {counts["RED"]} RED**. '
        'Case lane is the more cautious of the two stage lanes, not a final insurer decision.', '',
        'All truth files are in `truth/`. A check mark indicates a miniature bundle in `samples/`. '
        'Generate complete bundles with `cd datagen && uv run preauth-datagen` from the repository.', '',
        '| Case | Scenario | Product | Pre-auth | Discharge | Case lane | Scan | Sample |',
        '|---|---|---|---|---|---|---|---|',
    ]
    for truth in truths:
        case_id = truth['case_id']
        desc = truth['scenario_tags'][0].replace('_', ' ')
        if 'handwriting_style' in truth['scenario_tags']:
            desc += '; handwriting-style note'
        row = [f'[{case_id}](truth/{case_id}.json)', desc, truth['policy_id'],
               truth['adjudication']['PRE_AUTH']['expected_lane'], truth['adjudication']['DISCHARGE']['expected_lane'],
               truth['expected_lane'], truth['degradation']['level'], '✓' if case_id in SAMPLE_CASE_IDS else '']
        header.append('| ' + ' | '.join(row) + ' |')
    (DATA / 'scenarios.md').write_text('\n'.join(header) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=DEFAULT_SEED)
    parser.add_argument('--case', choices=tuple(SCENARIOS), action='append', help='Generate selected case(s) in an ignored preview directory.')
    parser.add_argument('--pdf-only', action='store_true', help='Preview mode: omit degraded images.')
    args = parser.parse_args()
    if not args.pdf_only and shutil.which('pdftoppm') is None:
        parser.error('Poppler (pdftoppm) is required for degraded pages.')
    publish = args.seed == DEFAULT_SEED and not args.case and not args.pdf_only
    folder = DATA / 'generated'
    if args.case or args.pdf_only:
        folder /= f'preview-{args.seed}'
    elif not publish:
        folder /= f'seed-{args.seed}'
    policies = load_policies()
    catalog = read_json(REFERENCE / 'hospitals.json')
    providers = {h['hospital_id']: h for h in catalog['hospitals']}
    tariffs = tariff_book(catalog['hospitals'])
    packages = {card['hospital_id']: card['package_inr'] for card in tariffs['network_tariffs']}
    items = read_json(REFERENCE / 'non_payables.json')['items']
    extras = {f'{i["list"]}-{i["num"]}': i for i in items}
    aliases = item_index(items)
    selection = args.case or list(SCENARIOS)
    hand = script_face() if SCRIPT_CASE_IDS.intersection(selection) else None
    if hand:
        print(f'Handwriting-style renderer: {hand[1]}', flush=True)
    if publish:
        diagnoses = {d['code']: d['name'] for d in read_json(REFERENCE / 'icd10_subset.json')['conditions']}
        write_json(REFERENCE / 'tariffs.json', tariffs)
        for p in policies.values():
            render_policy(p, providers, diagnoses)
    truths = []
    for case_id in dict.fromkeys(selection):
        scenario = SCENARIOS[case_id]
        path = folder / 'cases' / case_id
        case = build_case(case_id, scenario, policies[f'FIC-{scenario.plan}'], providers[scenario.provider],
                          tuple(catalog['room_order']), packages.get(scenario.provider, {}), extras, args.seed)
        truth = make_truth(case, path, aliases, 'heavy' if case_id in HEAVY_CASE_IDS else 'light',
                           hand if case_id in SCRIPT_CASE_IDS else None, degraded=not args.pdf_only, seed=args.seed)
        write_json(path / 'truth.json', truth, compact=True)
        if publish:
            write_json(DATA / 'truth' / f'{case_id}.json', truth, compact=True)
            if case_id in SAMPLE_CASE_IDS:
                _publish_sample(path, truth)
        truths.append(truth)
        print(f'{case_id} {truth["expected_lane"]:5} {scenario.tag}', flush=True)
    if publish:
        _scenario_index(truths)
    print(f'{len(truths)} admissions written to {folder / "cases"}.', flush=True)


if __name__ == '__main__':
    main()
