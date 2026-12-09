"""Typeset eight-page specimen wordings directly from clause-linked JSON."""

from .clinical import EPISODES
from .documents import INSURER_STYLE
from .pdf_base import CONTENT, MARGIN, MUTED, Page, W, indian_amount
from .reference import CATEGORIES, REFERENCE


def _inr(value) -> str:
    return 'INR ' + indian_amount(value)


def _cap(rule) -> str:
    match rule['type']:
        case 'none':
            return 'No daily accommodation cap is imposed by this clause.'
        case 'fixed_inr':
            return f'Accommodation is payable up to {_inr(rule["value"])} per billed day.'
        case 'percent_of_sum_insured':
            return (f'Accommodation is payable up to {rule["value"]}% of the annual sum insured '
                    'specified in clause 2.1 per billed day.')
        case 'max_category':
            return (f'The highest covered category is {rule["value"].title()}. If a higher category is chosen, '
                    'allow the tariff for the eligible category at that provider, up to the amount billed.')
        case other:
            raise ValueError(f'Unknown cap: {other}')


def _accident(rule) -> str:
    return 'Covered accidental injuries are not subject to this wait.' if rule['accident_exception'] else ''


def render_policy(policy: dict, hospitals: dict[str, dict], diagnoses: dict[str, str]):
    p, policy_id = policy, policy['policy_id']
    out = REFERENCE / 'policies' / f'{policy_id}.pdf'
    page = Page(out, INSURER_STYLE, f'{p["product"]} - specimen policy wording', p['insurer'])
    state = dict(y=162)

    def start(title, number):
        page.masthead(p['insurer'], f'{policy_id}  /  Health indemnity policy wording', f'{number:02}')
        page.title(title, f'{p["product"]}  /  SPECIMEN CONTRACT  /  SECTION {number:02} OF 08')
        state['y'] = 170

    def clause(number, heading, *paragraphs):
        y = state['y']
        page.section(y, f'{number}   {heading}')
        y += 28
        for para in paragraphs:
            y = page.para(MARGIN + 5, y, para, CONTENT - 10, size=11, leading=15.5) + 11
        if y > 766:
            raise ValueError(f'{policy_id} clause {number} crosses the bottom of the text area')
        state['y'] = y + 10

    def end(more=True):
        page.footer(policy_id, f'Page {page.number} of 8')
        if more:
            page.next_page()

    start('Policy contract and membership', 1)
    membership = p['membership']
    clause(membership['clause'], 'Insured person and term',
           f'This contract is issued for the benefit of a {membership["type"]} membership. The minimum age '
           f'at first enrolment is {membership["min_age"]} years. Only a member identified in an accepted '
           'schedule is insured. Identify the member by name, member identifier and policy reference.',
           'The current-term dates in the schedule govern the insured admission. The continuity date records '
           'uninterrupted enrolment or credited prior cover and is not the same as the current-term start.',
           'The policy wording, member schedule and any applicable accepted endorsement together constitute '
           'the contract. Report inconsistent identifiers to the insurer before authorisation.')
    clause('1.2', 'Reading this document',
           'Defined limits are monetary ceilings, not guaranteed cash payments. The benefit is payable only '
           'for eligible charges actually incurred. Cashless authorisation is not a waiver of any coverage condition.',
           'This specimen is not insurance. The issuer, membership, records, hospitals and tariff agreements used with '
           'it are fictional. No statutory registration or product approval is represented.')
    end()

    start('Insuring agreement', 2)
    clause(p['coverage']['clause'], 'Annual sum insured',
           f'The annual sum insured is {_inr(p["coverage"]["sum_insured_inr"])} per covered member, subject to '
           'the policy schedule. Prior utilisation in the same term reduces the available balance. The payable '
           'benefit for this event cannot exceed the non-negative available balance after prior utilisation.',
           'No automatic restoration, no-claim bonus or enhanced tier is included in this specimen. For the '
           'sequence of admissibility and settlement calculation see section 7.')
    clause('2.2', 'Inpatient treatment and day care',
           'Subject to the limits and exclusions set out herein, the insurer indemnifies covered medical '
           'expenses for necessary inpatient treatment at an eligible hospital. Covered short-stay surgical '
           'procedures can be considered where documented as day care. An outpatient consultation by itself '
           'does not constitute an inpatient admission.',
           'Inpatient medical expenses include admissible accommodation, professional services, operation theatre, '
           'drugs prescribed for the admission, supplies, medically indicated devices and related investigations.')
    clause('2.3', 'Accident and illness',
           'Accident means a sudden, unforeseen and involuntary event caused by external, visible and violent means. '
           'An accident exception to a waiting period does not waive the other terms of coverage.')
    end()

    start('Time-bound coverage conditions', 3)
    waits = p['waiting_periods']
    initial = waits['initial']
    clause(initial['clause'], 'Initial waiting period',
           f'Initial illness waiting period: {initial["days"]} calendar days from first continuous cover. '
           'No fresh wait is charged on continuous renewal. ' + _accident(initial))
    spec = waits['specific']
    entries = list(spec['days_by_icd10'].items())
    grouped = {}
    for code, days in entries:
        grouped.setdefault(days, []).append(f'{diagnoses[code]} ({code})')
    schedules = [f'{days} days: ' + '; '.join(names) + '.' for days, names in grouped.items()]
    clause(spec['clause'], 'Specified conditions and procedures',
           'The following waiting periods run from the continuous coverage date. '
           'Where a listed condition also attracts the PED wait the later expiry governs. ' + _accident(spec),
           *(schedules or ['No specified-condition wait applies.']))
    ped = waits['ped']
    clause(ped['clause'], 'Disclosed pre-existing disease (PED)',
           f'Waiting period for a related claim for a declared and accepted PED: {ped["days"]} continuous calendar days. '
           'A zero-day term covers such claims from inception, subject to the remaining terms.',
           f'PED means a condition diagnosed by a physician, or for which physician advice or treatment was '
           f'received or recommended, in the {ped["lookback_months"]} months preceding first commencement.')
    mor = p['moratorium']
    clause(mor['clause'], 'Moratorium',
           f'On completion of {mor["months"]} consecutive months of credited coverage, no contest for '
           'non-disclosure or misrepresentation applies except for established fraud. The existing exclusion '
           'and limit clauses are not removed. Where an increase is issued, the increased portion is measured '
           'from the enhancement date; this specimen has no enhancement ledger.')
    end()

    start('Accommodation and related charges', 4)
    clause(p['room_rent_cap']['clause'], 'Non-ICU room and nursing',
           _cap(p['room_rent_cap']),
           'The excess of the separate room charge over the eligible amount is not payable under the benefit. '
           'The selected room category and actual billed room rate are to be established from the hospital bill.')
    ratio = p['proportionate_deduction']
    associated = ', '.join(CATEGORIES[c] for c in ratio['associated_categories']) or 'none'
    excepted = ', '.join(CATEGORIES[c] for c in ratio['excluded_categories'])
    ratio_text = ('When the billed ward room rate exceeds eligibility, the admissible portion of each covered '
                  'associated expense is its eligible charge multiplied by eligible room rent divided by actual '
                  f'room rent, never above 100%. Associated charge heads: {associated}. '
                  'No proportionate reduction applies to non-differential charges.'
                  if ratio['enabled'] and ratio['requires_differential_billing'] else
                  'No proportionate reduction of related medical expenses is applied under this plan.' if not ratio['enabled'] else
                  f'Apply the eligible-to-actual ward room ratio to associated charge heads: {associated}.')
    clause(ratio['clause'], 'Proportionate deduction, if scheduled', ratio_text,
           f'Not subject to a room-linked proportionate deduction: {excepted}. '
           'This ratio does not make an otherwise excluded or separately bundled charge payable.')
    clause(p['icu_cap']['clause'], 'Intensive care accommodation', _cap(p['icu_cap']),
           'The ICU bed / critical nursing rate, if billed, has its own limit. It is not used in the ward '
           'room ratio. Independently billed treatment is considered under its own benefit or tariff scope.')
    end()

    start('Optional and bundled charges', 5)
    nonpay = p['non_payables']
    clause(nonpay['clause'], 'Schedule of separately billed items',
           f'This contract adopts the descriptions in historical Annexure I, Lists {", ".join(nonpay["lists"])}, '
           'as reproduced in the accompanying fixture schedule of items. It does so by contract; the '
           'historical lists are not treated here as a standalone current regulatory tariff.',
           'List I: optional charges, not covered except where included by endorsement. List II: costs '
           'included in room charges. List III: costs included in procedure charges. List IV: costs included '
           'in treatment or diagnostic costs.',
           'Under the network billing arrangement, bundled items are not to be charged separately to the '
           'member. Deducting a duplicated, separate line does not turn the included cost into a member '
           'liability; a reviewer may seek correction from the provider.')
    rider = nonpay['consumables_rider']
    rider_text = ('Included. Medically necessary optional items in List I, serial numbers '
                  + ', '.join(map(str, rider['covered_list_i_nums'])) + ', are eligible subject to the other terms.'
                  if rider['included'] else 'Not included. There is no additional optional consumables cover.')
    clause(rider['clause'], 'Consumables rider', rider_text,
           'This rider does not unbundle charges under Lists II-IV or extend cover to every item in List I.')
    end()

    start('Exclusions, provider and tariffs', 6)
    human = {'INVESTIGATION_ONLY': 'Admission primarily for investigation or evaluation alone',
             'NON_MEDICAL_COSMETIC': 'Non-medical cosmetic procedures without a covered reconstructive indication',
             'DENTAL_NON_ACCIDENTAL': 'Routine, non-accidental dental care'}
    clause(p['exclusions']['clause'], 'Excluded admissions and services',
           *(f'{human[code]} [{code}].' for code in p['exclusions']['codes']),
           'The diagnostic-only exclusion does not deny diagnostic work necessarily linked to a covered inpatient treatment.')
    providers = p['network']['hospital_ids']
    clause(p['network']['clause'], 'Cashless providers',
           'Cashless facility under this schedule is confined to these participating providers: '
           + '; '.join(f'{code} {hospitals[code]["name"]}' for code in providers) + '.',
           'A provider outside the list is referred for manual review or reimbursement processing; status '
           'alone does not determine the admissible indemnity amount.')
    tariff = p['tariff']
    scope = ', '.join(CATEGORIES[c] for c in tariff['package_categories'])
    clause(tariff['clause'], 'Agreed procedure packages',
           f'At a participating hospital with a priced procedure, compare the billed package-scope heads '
           f'({scope}) with the rate in the negotiated tariff card. Disregard separate items scheduled in clause '
           '5.1 from both sides of this comparison.',
           f'If the comparison is more than {tariff["tolerance_percent"]}% above the agreed rate, refer for '
           'review and provisionally limit the remaining package-scope charge to the agreed rate. Do not deduct '
           'again an amount already removed under another clause. Variance at or below the tolerance is allowed.')
    end()

    start('Benefit calculation and sub-limits', 7)
    sub = p['sub_limits']
    limits = [f'{EPISODES[k].treatment} [{k}]: {_inr(v["amount_inr"])} {v["basis"].replace("_", " ")}. '
              'Apply after line-level admissibility and any negotiated tariff adjustment.'
              for k, v in sub['procedures'].items()]
    clause(sub['clause'], 'Procedure sub-limits', *(limits or ['No procedure-specific monetary sub-limit is scheduled.']))
    copay = p['co_pay']
    clause(copay['clause'], 'Member co-payment',
           f'Co-payment: {copay["percent"]}% of the otherwise admissible amount after application of any procedure '
           'sub-limit. The insurer is liable for the balance, restricted to the available annual benefit.')
    clause('7.3', 'Sequence and precision',
           'Ascertain admissibility and remove separately billed non-covered or bundled lines. Apply room and '
           'ICU limits and the room ratio if applicable. Apply any package cap and procedure sub-limit, then '
           'co-pay and the unutilised annual limit, in that order.',
           'Amounts are computed in INR and rounded to the nearest paise with half-paise rounded up. A '
           'quote may be considered provisionally; it shall be reconciled to the discharge records.')
    end()

    start('Cashless requests and disputes', 8)
    req = p['required_documents']
    titles = {'pre_auth_form': 'Part C request and estimate', 'admission_note': 'admission note',
              'investigation': 'at least one relevant investigation report', 'id_card': 'identity attachment',
              'discharge_summary': 'discharge summary', 'final_bill': 'itemised final bill'}
    clause(req['clause'], 'Stage document checklist',
           'Pre-authorisation: ' + ', '.join(titles[k] for k in req['PRE_AUTH']) + '.',
           'Discharge authorisation: ' + ', '.join(titles[k] for k in req['DISCHARGE']) + '.',
           'Documents are obtained from the hospital for cashless processing. If there is a material mismatch, '
           'an unverified bill total or a missing mandatory document, refer for correction. A query is not '
           'a final decision or deemed approval.')
    clause('8.2', 'Decision and communication',
           'The insurer shall process within applicable cashless timelines. The hospital and member are to be '
           'informed of the decision. When restricting a benefit, give the applicable policy clause and the '
           'basis of restriction. Repudiation is subject to the applicable review and approval process.',
           'Clarification can be requested from the insurer claims desk using the policy and member references. '
           'No request for a payment, grievance or regulatory submission should use this specimen.')
    page.line(MARGIN + 5, state['y'] + 18, W - MARGIN - 5)
    page.text(MARGIN + 5, state['y'] + 38, 'END OF SPECIMEN WORDING', 8.2, bold=True, color=MUTED)
    end(False)
    page.save()
    return out
