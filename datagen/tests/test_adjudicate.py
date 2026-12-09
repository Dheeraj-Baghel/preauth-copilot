"""Independent hand-worked expected values; use the same product JSON as the fixtures."""

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from preauth_datagen.adjudicate import (
    BillLine,
    Claim,
    Cover,
    PEDClue,
    adjudicate,
    deadline,
    item_index,
    money,
)
from preauth_datagen.reference import REFERENCE, load_policies, read_json

POLICIES = load_policies()
ITEMS = item_index(read_json(REFERENCE / 'non_payables.json')['items'])
H = read_json(REFERENCE / 'hospitals.json')
ADMISSION = date(2026, 8, 5)
BUNDLE = frozenset({'final_bill', 'discharge_summary'})


def row(id_, category, text, value, quantity=1, sensitive=False):
    return BillLine(id_, ADMISSION, category, text, quantity, money(value), room_sensitive=sensitive)


def claim(*lines, **overrides):
    base = Claim('DISCHARGE', ADMISSION, Cover(date(2022, 11, 2), date(2025, 11, 2), date(2026, 11, 1), 66),
                 'H01', True, 'single', H['hospitals'][0]['rooms'], tuple(H['room_order']), 'K35.8', 'APP',
                 ('K35.8',), lines, sum((line.amount for line in lines), money(0)), BUNDLE)
    return replace(base, **overrides)


def judge(plan, c):
    return adjudicate(POLICIES[f'FIC-{plan}'], c, ITEMS)


def cuts(result):
    return {tuple(d['bill_lines']): (d['code'], d['amount'], d['policy_clause']) for d in result['deductions']}


def test_room_ratio_icu_non_payables_and_copay_are_sequenced():
    c = claim(row('R', 'room', 'Single bed', 6600, 2),
              row('P', 'professional', 'Surgical fees', 6600, sensitive=True),
              row('O', 'ot', 'OT time', 9900, sensitive=True),
              row('F', 'ot', 'Recovery fixed fee', 1500),
              # These categories are protected from room-linked cuts even if marked sensitive.
              row('D', 'investigations', 'CT', 1000, sensitive=True),
              row('M', 'pharmacy', 'Drug', 2000, sensitive=True),
              row('C', 'consumables', 'IV tube', 140, sensitive=True),
              row('I', 'implants_devices', 'Mesh', 3000, sensitive=True),
              row('U', 'icu', 'ICU bed', 11600, sensitive=True),
              row('G', 'consumables', 'Examination gloves', 400),
              row('B', 'room', 'Patient ID wristband', 220))
    r = judge('CORE', c)
    assert r['totals']['line_sum_inr'] == 49560
    got = cuts(r)
    assert got[('R',)] == ('ROOM_RENT_EXCESS', 3200, '4.1')
    assert got[('P',)] == ('ROOM_RENT_PROPORTIONATE', 1600, '4.2')
    assert got[('O',)] == ('ROOM_RENT_PROPORTIONATE', 2400, '4.2')
    assert got[('U',)] == ('ICU_CAP_EXCESS', 1600, '4.3')
    assert got[('G',)] == ('NON_PAYABLE_LIST_I', 400, '5.1')
    assert got[('B',)] == ('NON_PAYABLE_LIST_II', 220, '5.1')
    assert got[('R', 'P', 'O', 'F', 'D', 'M', 'C', 'I', 'U')] == ('CO_PAY', 8028, '7.2')
    assert r['payable_amount'] == 32112
    assert r['expected_lane'] == 'AMBER'


def test_room_category_cap_without_differential_billing():
    hospital_2 = H['hospitals'][1]
    c = claim(row('R', 'room', 'Private room', 6100), row('P', 'professional', 'Surgeon', 6000),
              row('D', 'investigations', 'Diagnostic', 1000), room_rates=hospital_2['rooms'], hospital_id='H02')
    r = judge('PLUS', c)
    assert cuts(r) == {('R',): ('ROOM_RENT_EXCESS', 2400, '4.1')}
    assert r['payable_amount'] == 10700


@pytest.mark.parametrize(('plan', 'expected_payable', 'codes'), [
    ('PLUS', 10000, ['I', 'II', 'III', 'IV']), ('PRIME', 10200, ['II', 'III', 'IV']),
])
def test_list_i_rider_never_unbundles_other_lists(plan, expected_payable, codes):
    c = claim(row('S', 'professional', 'Surgical fees', 10000),
              row('X1', 'consumables', 'Nitrile exam gloves', 200), row('X2', 'room', 'Ward housekeeping fee', 150),
              row('X3', 'ot', 'Gauze swab sterile', 100), row('X4', 'admin', 'IP registration fee', 120))
    r = judge(plan, c)
    assert [d['code'] for d in r['deductions']] == [f'NON_PAYABLE_LIST_{code}' for code in codes]
    assert r['payable_amount'] == expected_payable


@pytest.mark.parametrize(('eyes', 'used', 'expected', 'cap_cut', 'copay', 'si_cut', 'lane'), [
    (1, 0, 21000, 22000, 7000, 0, 'AMBER'),
    (2, 0, 37500, 0, 12500, 0, 'AMBER'),
    (1, 591000, 9000, 22000, 7000, 12000, 'RED'),
    (1, 600000, 0, 22000, 7000, 21000, 'RED'),
])
def test_per_eye_limit_before_co_pay_and_available_si(eyes, used, expected, cap_cut, copay, si_cut, lane):
    c = claim(row('P', 'professional', 'Surgeon', 40000), row('R', 'room', 'Ward', 3900),
              row('L', 'investigations', 'Lab', 6100), diagnosis_code='H25.9', procedure_code='CAT',
              procedure_diagnoses=('H25.9',), eyes_treated=eyes)
    c = replace(c, cover=replace(c.cover, used_inr=money(used)))
    r = judge('SENIOR', c)
    amounts = {d['code']: d['amount'] for d in r['deductions']}
    assert amounts.get('SUB_LIMIT_EXCESS', 0) == cap_cut
    assert amounts['CO_PAY'] == copay
    assert amounts.get('SUM_INSURED_EXHAUSTED', 0) == si_cut
    assert r['payable_amount'] == expected
    assert r['expected_lane'] == lane
    for deduction in r['deductions']:
        assert sum(deduction['line_amounts'].values()) == deduction['amount']


def test_money_rounds_half_up_and_allocates_last_paise():
    c = claim(row('A', 'pharmacy', 'Drug A', '0.01'), row('B', 'pharmacy', 'Drug B', '0.01'))
    r = judge('SENIOR', c)
    assert r['payable_amount'] == Decimal('0.01')
    assert r['deductions'][0]['line_amounts'] == {'A': Decimal('0.01')}


@pytest.mark.parametrize(('amount', 'expected', 'lane'), [
    ('114999.99', '114999.99', 'GREEN'), ('115000.00', '115000.00', 'GREEN'),
    ('115000.01', '100000.00', 'RED'),
])
def test_tariff_strictly_above_threshold(amount, expected, lane):
    c = claim(row('P', 'professional', 'Surgeon', amount), package_inr=money(100000))
    r = judge('PRIME', c)
    assert r['expected_lane'] == lane
    assert r['payable_amount'] == Decimal(expected)
    if lane == 'RED':
        assert r['deductions'][0]['amount'] == Decimal('15000.01')
        assert r['warnings'][0]['code'] == 'TARIFF_ABOVE_TOLERANCE'


def test_tariff_warning_does_not_deduct_existing_room_adjustments_twice():
    c = claim(row('R', 'room', 'Single ward', 6600), row('P', 'professional', 'Room-linked fee', 6100, sensitive=True),
              package_inr=money(10000))
    r = judge('PLUS', c)
    assert r['expected_lane'] == 'RED'
    assert r['warnings'][0]['code'] == 'TARIFF_ABOVE_TOLERANCE'
    assert 'TARIFF_VARIANCE' not in {d['code'] for d in r['deductions']}
    # 3900 ward + round(6100*3900/6600)=3604.55 for linked fee.
    assert r['payable_amount'] == Decimal('7504.55')


@pytest.mark.parametrize(('days', 'accident', 'expected'), [(29, False, 0), (30, False, 1000), (2, True, 1000)])
def test_initial_wait_at_boundary_and_for_accident(days, accident, expected):
    c = claim(row('S', 'professional', 'Fee', 1000), accident=accident)
    first = ADMISSION - timedelta(days=days)
    r = judge('PLUS', replace(c, cover=replace(c.cover, continuous_from=first, valid_from=first)))
    assert r['payable_amount'] == expected
    if not expected:
        assert r['eligibility']['reasons'][0]['code'] == 'INITIAL_WAIT'


@pytest.mark.parametrize(('plan', 'related', 'expected', 'wait'), [
    ('GROUP', True, 1000, False), ('PLUS', True, 0, True), ('PLUS', False, 1000, False),
])
def test_only_related_declared_ped_has_wait(plan, related, expected, wait):
    c = claim(row('S', 'professional', 'Fee', 1000))
    start = ADMISSION - timedelta(days=180)
    c = replace(c, cover=replace(c.cover, continuous_from=start, valid_from=start, declared_ped=('E11',)),
                related_ped=('E11.9',) if related else ())
    r = judge(plan, c)
    assert r['payable_amount'] == expected
    assert ('PED_WAIT' in r['routing_reasons']) is wait


@pytest.mark.parametrize(('days', 'reasons'), [
    (729, ['SPECIFIC_WAIT', 'PED_WAIT']), (730, ['PED_WAIT']), (1095, ['CO_PAY']),
])
def test_specific_and_ped_waits_must_both_be_completed(days, reasons):
    start = ADMISSION - timedelta(days=days)
    c = claim(row('P', 'professional', 'Hernia repair fee', 1000),
              diagnosis_code='K40.9', procedure_code='HER', procedure_diagnoses=('K40.9',),
              cover=Cover(start, ADMISSION - timedelta(days=3), ADMISSION, 55, declared_ped=('K40.9',)),
              related_ped=('K40.9',))
    r = judge('CORE', c)
    assert r['routing_reasons'] == reasons
    assert r['payable_amount'] == (800 if days == 1095 else 0)


def test_group_waives_related_ped_and_initial_wait_from_inception():
    cover = Cover(ADMISSION, ADMISSION, ADMISSION + timedelta(days=364), 37, declared_ped=('E11',))
    c = claim(row('P', 'professional', 'Medical admission fee', 1000), cover=cover,
              diagnosis_code='E11.9', procedure_code='DM', procedure_diagnoses=('E11.9',), related_ped=('E11.9',))
    r = judge('GROUP', c)
    assert r['eligibility']['continuous_days'] == 0
    assert r['expected_lane'] == 'GREEN'
    assert r['payable_amount'] == 1000


@pytest.mark.parametrize(('rx_date', 'warning'), [
    (date(2021, 7, 31), False), (date(2021, 8, 1), True), (date(2024, 8, 1), False),
])
def test_undeclared_clue_requires_evidence_in_the_lookback(rx_date, warning):
    first = date(2024, 8, 1)
    c = claim(row('P', 'professional', 'Fee', 1000),
              cover=Cover(first, date(2026, 8, 1), date(2027, 7, 31), 52),
              ped_clues=(PEDClue('I10', rx_date, 'Prior physician prescription.'),))
    r = judge('PRIME', c)
    assert bool(r['warnings']) == warning
    assert r['payable_amount'] == 1000


@pytest.mark.parametrize(('admit', 'complete'), [(date(2025, 2, 27), False), (date(2025, 2, 28), True)])
def test_moratorium_is_calendar_months_and_does_not_turn_clue_into_deduction(admit, complete):
    c = claim(row('L', 'pharmacy', 'Vial', 1000), admission=admit,
              cover=Cover(date(2020, 2, 29), date(2024, 3, 1), date(2025, 2, 28), 45),
              ped_clues=(PEDClue('I10', date(2020, 1, 1), 'Prior Rx: Telma.'),))
    r = judge('PRIME', c)
    assert r['eligibility']['moratorium_complete'] is complete
    assert r['warnings'][0]['code'] == 'UNDECLARED_PED_CLUE'
    assert r['expected_lane'] == 'RED'
    assert r['payable_amount'] == 1000
    assert not r['deductions']


@pytest.mark.parametrize(('changes', 'reason'), [
    ({'stated_total': money(1001)}, 'TOTALS_MISMATCH'),
    ({'identity_mismatches': ('wrong policy number',)}, 'IDENTITY_MISMATCH'),
    ({'document_types': frozenset({'final_bill'})}, 'MISSING_MANDATORY_DOCUMENT'),
])
def test_cannot_price_materially_unverified_bill(changes, reason):
    c = claim(row('P', 'professional', 'Fee', 1000), **changes)
    r = judge('PRIME', c)
    assert reason in r['routing_reasons']
    assert r['pricing_status'] == 'HELD'
    assert r['payable_amount'] is None


def test_conflicting_line_extension_holds_even_when_stated_total_matches():
    line = replace(row('P', 'professional', 'Fee', 1000), billed_amount=money(980))
    r = judge('PRIME', claim(line))
    assert r['totals']['bad_extensions'] == ['P']
    assert r['pricing_status'] == 'HELD'


def test_duplicate_requires_review_but_is_not_an_automatic_cut():
    a = row('A', 'investigations', 'CBC', 520)
    b = replace(a, id='B')
    r = judge('PRIME', claim(a, b))
    assert r['warnings'][0]['bill_lines'] == ['A', 'B']
    assert not r['deductions']
    assert r['expected_lane'] == 'RED'
    assert r['payable_amount'] == 1040


def test_non_network_needs_review_even_if_otherwise_eligible():
    r = judge('GROUP', claim(row('P', 'professional', 'Fee', 1000), hospital_id='H05'))
    assert r['network'] is False
    assert r['routing_reasons'] == ['NON_NETWORK']
    assert r['payable_amount'] == 1000


def test_clocks_use_initial_receipt_even_across_midnight():
    t = datetime(2026, 9, 1, 23, 50, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    assert deadline('PRE_AUTH', t).isoformat() == '2026-09-02T00:50:00+05:30'
    assert deadline('DISCHARGE', t).isoformat() == '2026-09-02T02:50:00+05:30'
