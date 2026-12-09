"""Render two-stage hospital bundles and expose the printed field/page labels."""

from dataclasses import asdict
from datetime import timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab import __file__ as reportlab_file
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import registerFont
from reportlab.pdfbase.ttfonts import TTFont

from .clinical import EPISODES
from .fixtures import Case
from .pdf_base import (
    CONTENT,
    MARGIN,
    MUTED,
    PALE,
    STYLES,
    Document,
    H,
    Style,
    W,
    day,
    indian_amount,
    local_time,
)
from .reference import CATEGORIES

FORM = 'pre_auth/cashless_request.pdf'
NOTE = 'pre_auth/admission_note.pdf'
INVESTIGATION = 'pre_auth/investigation_1.pdf'
CBC = 'pre_auth/investigation_2.pdf'
CARD = 'pre_auth/kyc_card.pdf'
SCHEDULE = 'pre_auth/member_schedule.pdf'
SUMMARY = 'discharge/discharge_summary.pdf'
BILL = 'discharge/final_bill.pdf'

HAND_FONT = Path('/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf')
INSURER_STYLE = Style('#304757', 'Helvetica', 'Helvetica-Bold', 'rules')


def script_face() -> tuple[str, str]:
    if HAND_FONT.is_file():
        registerFont(TTFont('FixtureBradley', str(HAND_FONT)))
        return 'FixtureBradley', 'Bradley Hand Bold (macOS)'
    return 'Times-Italic', 'Times-Italic fallback (no installed Bradley Hand)'


def _hospital(doc: Document, c: Case, division: str) -> None:
    h = c.provider
    doc.page.masthead(h['name'], f'{h["city"]}  |  {division}', h['hospital_id'])
    doc.record('hospital_name', h['name'], h['name'])
    doc.record('hospital_city', h['city'], h['city'])
    doc.record('hospital_id', h['hospital_id'], h['hospital_id'])


def _hospital_doc(directory: Path, path: str, kind: str, title: str, c: Case) -> Document:
    stage = 'PRE_AUTH' if path.startswith('pre_auth') else 'DISCHARGE'
    return Document(directory, path, kind, stage, title, c.provider['name'], STYLES[c.provider['hospital_id']])


def _grid(doc: Document, y, cells):
    width = CONTENT / len(cells)
    for i, (key, label, value, *printed) in enumerate(cells):
        doc.label(MARGIN + width * i, y, width - 9, key, label, value, *printed)


def _identity(doc: Document, c: Case, y):
    _grid(doc, y, [('patient_name', 'Patient name', c.patient), ('member_id', 'Member ID', c.member_id),
                   ('ip_number', 'IP number', f'FXIP-{c.id[-3:]}')])


def _ledger_row(line, path: str, page: int):
    data = asdict(line)
    data.pop('billed_amount')
    data['amount_inr'] = line.amount
    data['source'] = {'document': path, 'page': page}
    return data


def pre_auth(directory: Path, c: Case):
    doc = _hospital_doc(directory, FORM, 'pre_auth_form', 'Request for cashless hospitalisation', c)
    page = doc.page
    _hospital(doc, c, 'Cashless desk / insurance liaison')
    page.title('Request for cashless hospitalisation', 'PART C   /   HOSPITAL REQUEST   /   ESTIMATE ONLY')
    page.section(157, 'A. Patient and insurance particulars')
    _grid(doc, 179, [('patient_name', 'Patient name', c.submitted_patient),
                     ('policy_number', 'Policy number', c.submitted_policy_number), ('member_id', 'Member ID', c.member_id)])
    _grid(doc, 216, [('insurer', 'Insurer', c.policy['insurer']), ('age_sex', 'Age / sex', f'{c.age} yrs / {c.sex}'),
                     ('receipt_at', 'Request received', c.pre_receipt, local_time(c.pre_receipt))])
    page.section(253, 'B. Clinical and proposed admission details')
    _grid(doc, 276, [('treating_doctor', 'Treating doctor', c.doctor), ('department', 'Department', c.episode.service),
                     ('admission_at', 'Admission time', c.admission_at, local_time(c.admission_at))])
    _grid(doc, 312, [('provisional_diagnosis', 'Provisional diagnosis', c.episode.diagnosis),
                     ('icd10', 'ICD-10', c.episode.dx), ('accident', 'Accident related?', c.episode.accident,
                      'Yes - same day' if c.episode.accident else 'No')])
    _grid(doc, 347, [('procedure', 'Proposed treatment / procedure', EPISODES[c.pre_proc].treatment),
                     ('procedure_code', 'Local procedure ID', c.pre_proc)])
    _grid(doc, 382, [('room_category', 'Room requested', c.scenario.room, c.scenario.room.title()),
                     ('expected_nights', 'Estimated stay', EPISODES[c.pre_proc].nights, f'{EPISODES[c.pre_proc].nights} night(s)'),
                     ('icu_days', 'Estimated ICU days', c.scenario.icu_days)])
    if c.pre_proc == 'CAT':
        page.text(W - MARGIN, 374, 'Eyes planned: 1 (right)', 8.4, align='right')
        doc.record('eyes_treated', 1, 'Eyes planned: 1 (right)')
    page.section(419, 'C. Itemised cost estimate (INR)')
    for x, text in [(MARGIN + 7, 'REF'), (MARGIN + 55, 'HEAD OF EXPENSE'), (400, 'QTY'), (461, 'RATE')]:
        page.text(x, 440, text, 8, bold=True)
    page.text(W - MARGIN - 6, 440, 'EST. AMOUNT', 8, bold=True, align='right')
    y = 457
    records = []
    for line in c.estimate:
        if len(records) % 2 == 0:
            page.rect(MARGIN, y - 11, CONTENT, 14, '#f5f7f8')
        page.text(MARGIN + 7, y, line.id, 8.8)
        page.text(MARGIN + 55, y, line.particulars, 8.8, max_width=295)
        for x, value in [(418, str(line.quantity)), (486, indian_amount(line.rate_inr)),
                         (W - MARGIN - 6, indian_amount(line.amount))]:
            page.text(x, y, value, 8.8, align='right')
        records.append(_ledger_row(line, FORM, page.number))
        y += 16
    page.line(MARGIN, y - 9, W - MARGIN)
    page.text(MARGIN + 7, y + 4, 'TOTAL ESTIMATED COST', 10, bold=True)
    total = indian_amount(c.estimate_inr)
    page.text(W - MARGIN - 6, y + 4, total, 11, bold=True, align='right')
    doc.record('estimated_total_inr', c.estimate_inr, total)
    y = max(y + 36, 690)
    page.para(MARGIN, y, 'I certify that the particulars are from the hospital record. This is a provisional '
              'estimate and is not the final itemised bill. Any material change will be notified to the insurer.', size=9)
    page.line(MARGIN, y + 41, MARGIN + 175)
    page.text(MARGIN, y + 54, 'Cashless desk / authorised signatory', 8.4, color=MUTED)
    return doc.finish(c.id), records


def admission_note(directory: Path, c: Case, hand: tuple[str, str] | None):
    doc = _hospital_doc(directory, NOTE, 'admission_note', 'Admission / initial assessment', c)
    page = doc.page
    _hospital(doc, c, f'{c.episode.service} / Inpatient records')
    page.title('Admission / initial assessment', 'MEDICAL OFFICER ENTRY  /  ADMISSION SHEET')
    _identity(doc, c, 155)
    _grid(doc, 192, [('entry_at', 'Entered at', c.admission_at, local_time(c.admission_at)),
                     ('treating_doctor', 'Consultant', c.doctor), ('department', 'Department', c.episode.service)])
    if hand:
        font = hand[0]
        for y in range(239, 739, 19):
            page.line(MARGIN, y, W - MARGIN, color='#dbe4ec', width=0.38)
        page.rect(MARGIN + 6, 233, 0.6, 505, '#ebd6d7')
    else:
        font = None
    size, left = (13, MARGIN + 15) if hand else (10.3, MARGIN)
    y = 245
    for key, label, text in [
        ('history', 'Presenting history', c.episode.history),
        ('past_history', 'Past history / co-morbidity', c.history_addendum),
        ('examination', 'Examination', c.episode.examination),
        ('home_medications', 'Medication reconciliation / on arrival', c.medications),
        ('assessment', 'Working diagnosis', f'{c.episode.diagnosis} ({c.episode.dx})'),
        ('plan', 'Plan', f'{c.episode.treatment}. Admit under {c.episode.service}; see attached investigation request/results.'),
    ]:
        y = doc.block(left, y, key, label, text, width=CONTENT - (left - MARGIN), font=font,
                      size=size, leading=17 if hand else 14.2)
    page.line(left, y + 3, left + 172)
    page.text(left, y + 19, f'Recorded by {c.doctor}', 11, font=font, color='#223d62')
    doc.meta['writing_style'] = hand[1] if hand else 'typed'
    return doc.finish(c.id)


def investigation(directory: Path, c: Case, cbc=False):
    e = c.episode
    path = CBC if cbc else INVESTIGATION
    doc = _hospital_doc(directory, path, 'investigation', 'Investigation report', c)
    page = doc.page
    lab_like = cbc or e.dx in {'A97.0', 'E11.9', 'J44.9'}
    _hospital(doc, c, 'Laboratory services' if lab_like else 'Diagnostic services')
    page.title('Investigation report', 'INPATIENT DIAGNOSTICS  /  VERIFIED RESULT')
    _identity(doc, c, 158)
    report_no = f'FDR-{c.id[-3:]}-{2 if cbc else 1}'
    # Investigations used in the request are reported after arrival and before request receipt.
    collected = c.admission_at + timedelta(minutes=4 + int(cbc) * 3)
    issued = c.admission_at + timedelta(minutes=30 + int(cbc) * 4)
    _grid(doc, 197, [('report_number', 'Accession / reference', report_no),
                     ('collected_at', 'Collected / acquired', collected, local_time(collected)),
                     ('reported_at', 'Reported', issued, local_time(issued))])
    page.section(239, 'Report findings')
    test = 'Complete blood count (EDTA whole blood)' if cbc else e.investigation
    doc.block(MARGIN, 267, 'investigation', 'Test / study', test, size=11)
    if cbc:
        page.line(MARGIN, 309, W - MARGIN)
        for x, text in [(MARGIN + 3, 'ANALYTE'), (251, 'RESULT'), (331, 'UNIT'), (423, 'ADULT REF. INTERVAL')]:
            page.text(x, 327, text, 8.4, bold=True)
        if e.dx == 'A97.0':
            platelet = '104000'
        else:
            platelet = str(233000 + int(c.id[-3:]) * 1000)
        results = [
            ('Haemoglobin', '12.8', 'g/dL', '12.0 - 16.5'),
            ('Total leucocyte count', '12.4' if e.dx in {'K35.8', 'J18.9'} else '7.2', 'x10^3/uL', '4.0 - 11.0'),
            ('Platelets', platelet, '/uL', '150000 - 450000'),
            ('Haematocrit', '42' if e.dx == 'A97.0' else '39', '%', '36 - 50'),
        ]
        for i, row in enumerate(results):
            y = 350 + 23 * i
            page.rect(MARGIN, y - 13, CONTENT, 20, PALE if i % 2 == 0 else '#ffffff')
            for x, value in zip((MARGIN + 3, 251, 331, 423), row, strict=True):
                page.text(x, y, value, 9.4)
            doc.record(f'lab_result_{i+1}', dict(zip(('analyte', 'result', 'unit', 'reference'), row, strict=True)), list(row))
        doc.block(MARGIN, 459, 'comment', 'Comment', 'Correlate with the clinical history and serial results if requested.')
    else:
        doc.block(MARGIN, 332, 'findings', 'Findings / impression', e.finding, size=11)
    _grid(doc, 548, [('requested_by', 'Requested by', c.doctor), ('department', 'Referring department', e.service)])
    page.line(MARGIN, 612, MARGIN + 148)
    page.text(MARGIN, 630, 'Verified in the synthetic diagnostics register', 9, color=MUTED)
    return doc.finish(c.id)


def member_schedule(directory: Path, c: Case):
    p = c.policy
    doc = Document(directory, SCHEDULE, 'member_schedule', 'PRE_AUTH', 'Member insurance schedule',
                   p['insurer'], INSURER_STYLE, role='insurer_reference')
    page = doc.page
    page.masthead(p['insurer'], 'Member services / health indemnity', 'SCHED')
    doc.record('insurer', p['insurer'], p['insurer'])
    page.title('Member insurance schedule', 'INSURER-SIDE RECORD  /  NOT A HOSPITAL SUBMISSION')
    page.section(157, 'Insured identification')
    _grid(doc, 181, [('patient_name', 'Insured member', c.patient), ('member_id', 'Member ID', c.member_id),
                     ('birth_date', 'Date of birth', c.birth_date, day(c.birth_date))])
    _grid(doc, 222, [('policy_number', 'Policy no.', c.policy_number), ('product', 'Plan', p['product']),
                     ('policy_id', 'Wording reference', p['policy_id'])])
    page.section(266, 'Term and continuity')
    cover = c.cover
    _grid(doc, 287, [('valid_from', 'Current term from', cover.valid_from, day(cover.valid_from)),
                     ('valid_through', 'Current term through', cover.valid_through, day(cover.valid_through)),
                     ('continuous_since', 'Continuous cover since', cover.continuous_from, day(cover.continuous_from))])
    _grid(doc, 325, [('age_at_enrolment', 'Age at first enrolment', cover.age_at_enrolment),
                     ('cover_type', 'Membership class', p['membership']['type'])])
    page.section(367, 'Benefit register at date of admission')
    si = p['coverage']['sum_insured_inr']
    _grid(doc, 389, [('sum_insured_inr', 'Annual limit (INR)', si, indian_amount(si)),
                     ('used_inr', 'Previous use (INR)', cover.used_inr, indian_amount(cover.used_inr)),
                     ('available_inr', 'Unutilised (INR)', si - cover.used_inr, indian_amount(si - cover.used_inr))])
    declared = ', '.join(cover.declared_ped) or 'None declared on accepted schedule'
    doc.block(MARGIN, 457, 'ped_declaration_text', 'Accepted declaration of pre-existing diseases', declared)
    doc.record('declared_ped', list(cover.declared_ped), declared)
    page.para(MARGIN, 560, 'This schedule is to be read with the numbered policy wording and any endorsement '
              'recorded for the member. The available benefit is not a payment guarantee.', size=10.5)
    return doc.finish(c.id)


def id_card(directory: Path, c: Case):
    doc = _hospital_doc(directory, CARD, 'id_card', 'Specimen patient ID capture', c)
    page = doc.page
    _hospital(doc, c, 'Cashless desk / identity attachment')
    page.title('Identity attachment', 'SCAN OF FICTIONAL FACILITY CARD  /  SPECIMEN ONLY')
    image = Image.new('RGB', (1160, 650), '#fbfaf3')
    draw = ImageDraw.Draw(image)
    fonts = Path(reportlab_file).parent / 'fonts'
    def regular(size):
        return ImageFont.truetype(str(fonts / 'Vera.ttf'), size)

    def bold(size):
        return ImageFont.truetype(str(fonts / 'VeraBd.ttf'), size)
    draw.rounded_rectangle((8, 8, 1152, 642), radius=36, fill='#eeefe7', outline='#376268', width=5)
    draw.rounded_rectangle((27, 27, 1133, 155), radius=18, fill='#24494f')
    draw.text((54, 51), 'SPECIMEN', font=bold(54), fill='#ffffff')
    draw.text((54, 111), 'FICTIONAL FACILITY PATIENT CARD', font=bold(24), fill='#edf3ef')
    draw.rounded_rectangle((47, 204, 276, 505), radius=31, fill='#d2e3df')
    draw.ellipse((117, 262, 211, 356), fill='#53827f')
    draw.rounded_rectangle((87, 365, 240, 462), radius=42, fill='#53827f')
    card_id = f'SPEC-{c.id[-3:]}-QZ'
    fields = [('patient_name', 'PATIENT', c.patient, c.patient),
              ('card_number', 'SPECIMEN CARD NO.', card_id, card_id),
              ('date_of_birth', 'DATE OF BIRTH', c.birth_date, day(c.birth_date)),
              ('member_id', 'SYNTHETIC MEMBER REF.', c.member_id, c.member_id)]
    for i, (key, label, value, printed) in enumerate(fields):
        y = 192 + 92 * i
        draw.text((320, y), label, font=bold(24), fill='#335753')
        draw.text((319, y + 29), printed, font=regular(39), fill='#162f33')
        doc.record(key, value, printed, raster=True)
    draw.text((45, 586), 'TEST FIXTURE  /  NOT A GOVERNMENT OR KYC CREDENTIAL', font=bold(24), fill='#7b3434')
    doc.record('specimen_marking', 'SPECIMEN', 'SPECIMEN', raster=True)
    width, height = CONTENT - 26, (CONTENT - 26) * image.height / image.width
    page.canvas.drawImage(ImageReader(image), MARGIN + 13, H - 229 - height, width, height)
    page.para(MARGIN, 558, 'Non-government specimen: included only to exercise fraud-safe OCR and '
              'patient matching in the synthetic corpus.', size=10)
    return doc.finish(c.id)


def discharge_summary(directory: Path, c: Case):
    doc = _hospital_doc(directory, SUMMARY, 'discharge_summary', 'Inpatient discharge summary', c)
    page = doc.page
    _hospital(doc, c, c.episode.service + ' / Inpatient unit')
    page.title('Inpatient discharge summary', 'FINAL CLINICAL RECORD  /  COPY FOR CASHLESS DESK')
    _identity(doc, c, 157)
    _grid(doc, 193, [('policy_number', 'Policy reference', c.policy_number), ('treating_doctor', 'Consultant', c.doctor),
                      ('department', 'Responsible unit', c.episode.service)])
    _grid(doc, 232, [('admission_at', 'Admitted', c.admission_at, local_time(c.admission_at)),
                     ('release_at', 'Discharge time', c.discharge_at, local_time(c.discharge_at)),
                     ('stay_nights', 'Stay', c.stay, f'{c.stay} night(s)')])
    _grid(doc, 269, [('receipt_at', 'Final authorisation request received', c.discharge_receipt, local_time(c.discharge_receipt)),
                     ('disposition', 'Disposition', 'Home with follow-up')])
    page.section(316, 'Diagnosis and course in hospital')
    e = c.episode
    y = 352
    for key, label, text in [('final_diagnosis', 'Final diagnosis', e.diagnosis),
                             ('procedure', 'Treatment / procedure performed', e.treatment),
                             ('investigations', 'Salient investigation', e.finding),
                             ('hospital_course', 'Clinical course and condition at discharge', e.course),
                             ('follow_up', 'Discharge advice',
                              f'Follow up with {e.service} as advised on the treating unit sheet. '
                              'Return to the hospital for deterioration or new symptoms.')]:
        y = doc.block(MARGIN, y, key, label, text, size=10.5)
        if key == 'final_diagnosis':
            page.text(W - MARGIN, y - 30, f'ICD-10: {e.dx}', 9, bold=True, align='right')
            doc.record('icd10', e.dx, f'ICD-10: {e.dx}')
        if key == 'procedure':
            page.text(W - MARGIN, y - 30, f'Procedure ref: {c.scenario.episode}', 9, align='right')
            doc.record('procedure_code', c.scenario.episode, f'Procedure ref: {c.scenario.episode}')
            if c.scenario.episode == 'CAT':
                page.text(W - MARGIN, y - 19, 'Eyes treated: 1 (right)', 8.6, align='right')
                doc.record('eyes_treated', 1, 'Eyes treated: 1 (right)')
    page.line(MARGIN, y + 16, MARGIN + 166)
    page.text(MARGIN, y + 34, f'Reviewed by {c.doctor}', 9, bold=True)
    return doc.finish(c.id)


WIDTHS = {'id': 33, 'date': 69, 'particulars': CONTENT - 33 - 69 - 41 - 81 - 86,
          'qty': 41, 'rate': 81, 'amount': 86}
COLUMNS = {'id': 'REF', 'date': 'DATE', 'particulars': 'PARTICULARS', 'qty': 'QTY',
           'rate': 'RATE (INR)', 'amount': 'AMOUNT (INR)'}


def final_bill(directory: Path, c: Case):
    doc = _hospital_doc(directory, BILL, 'final_bill', 'Final itemised hospital bill', c)
    page = doc.page
    invoice = f'FXB-{c.id[-3:]}-{c.provider["hospital_id"]}'
    columns = page.style.bill_columns
    starts = {}
    x = MARGIN
    for key in columns:
        starts[key] = x
        x += WIDTHS[key]

    def column(key, y, text, *, bold=False, size=8.8):
        right = key in {'qty', 'rate', 'amount'}
        x = starts[key] + (WIDTHS[key] - 5 if right else 5)
        page.text(x, y, text, size, bold=bold, align='right' if right else 'left', max_width=WIDTHS[key] - 10)

    def table_head(y):
        page.rect(MARGIN, y - 13, CONTENT, 19, PALE)
        for key in columns:
            column(key, y, COLUMNS[key], bold=True, size=8)
        page.line(MARGIN, y + 6, W - MARGIN, color=page.style.accent, width=0.8)
        return y + 27

    _hospital(doc, c, 'Accounts / inpatient billing')
    page.title('Final itemised hospital bill', 'FINAL INVOICE  /  SERVICE DETAIL  /  CASHLESS COPY')
    _grid(doc, 154, [('bill_number', 'Bill no.', invoice), ('patient_name', 'Patient', c.patient),
                     ('member_id', 'Member ID', c.member_id)])
    _grid(doc, 190, [('bill_date', 'Bill issued', c.discharge_at.date(), day(c.discharge_at.date())),
                     ('policy_number', 'Policy reference', c.policy_number), ('room_category', 'Room', c.scenario.room, c.scenario.room.title())])
    _grid(doc, 226, [('admission_date', 'Date of admission', c.admission_at.date(), day(c.admission_at.date())),
                     ('release_date', 'Date of discharge', c.discharge_at.date(), day(c.discharge_at.date())),
                     ('receipt_at', 'Authorisation request received', c.discharge_receipt, local_time(c.discharge_receipt))])
    y = table_head(270)
    records = []
    for category, section in CATEGORIES.items():
        lines = [line for line in c.bill if line.category == category]
        if not lines:
            continue
        if y + (len(lines) + 2) * 14 + 44 > 767:
            page.footer(c.id)
            page.next_page()
            page.masthead(c.provider['name'], f'{c.provider["city"]}  |  Accounts / continued', c.provider['hospital_id'])
            page.title('Final bill continued', f'{invoice}  /  {c.patient}')
            y = table_head(156)
        page.text(MARGIN + 5, y - 5, section.upper(), 8.6, bold=True, color=page.style.accent)
        for i, line in enumerate(lines):
            y += 14
            if i % 2 == 0:
                page.rect(MARGIN, y - 11, CONTENT, 14, '#f5f7f8')
            cells = {'id': line.id, 'date': line.service_date.strftime('%d/%m/%y'), 'particulars': line.particulars,
                     'qty': str(line.quantity), 'rate': indian_amount(line.rate_inr), 'amount': indian_amount(line.amount)}
            for key in columns:
                column(key, y, cells[key])
            records.append(_ledger_row(line, BILL, page.number))
        y += 15
        page.line(MARGIN, y - 10, W - MARGIN, width=0.35)
        page.text(MARGIN + 5, y, section + ' subtotal', 8.4, color=MUTED)
        subtotal = sum(line.amount for line in lines)
        amount_text = indian_amount(subtotal)
        column('amount', y, amount_text, bold=True)
        doc.record(f'subtotal_{category}_inr', subtotal, amount_text)
        y += 22
    page.rect(MARGIN, y - 4, CONTENT, 31, page.style.accent)
    page.text(MARGIN + 10, y + 15, 'GRAND TOTAL (INR)', 11, bold=True, color='#ffffff')
    grand_total = indian_amount(c.billed_inr)
    page.text(W - MARGIN - 9, y + 15, grand_total, 14, bold=True, align='right', color='#ffffff')
    doc.record('stated_total_inr', c.billed_inr, grand_total)
    page.text(MARGIN, y + 45, 'Certified by billing section  /  Hospital invoice, not insurer settlement', 8.5, color=MUTED)
    return doc.finish(c.id), records


def render_case(directory: Path, c: Case, hand=None):
    form, estimates = pre_auth(directory, c)
    docs = {FORM: form, NOTE: admission_note(directory, c, hand), CARD: id_card(directory, c),
            SCHEDULE: member_schedule(directory, c)}
    if c.scenario.omit != 'investigation':
        docs[INVESTIGATION] = investigation(directory, c)
        if c.extra_report:
            docs[CBC] = investigation(directory, c, cbc=True)
    if c.scenario.omit != 'discharge_summary':
        docs[SUMMARY] = discharge_summary(directory, c)
    docs[BILL], bill = final_bill(directory, c)
    return docs, estimates, bill
