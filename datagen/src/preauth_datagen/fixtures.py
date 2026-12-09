"""Construct invented episode facts, an estimate and a billing ledger from each row."""

from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from random import Random

from .adjudicate import BillLine, Claim, Cover, PEDClue, add_months, money
from .clinical import EPISODES, Episode
from .reference import CATEGORIES
from .scenarios import Scenario

IST = timezone(timedelta(hours=5, minutes=30), 'IST')
# Composed synthetic names; no patient/clinician roster, real addresses or contact data.
GIVEN = ('Anavi', 'Ritayan', 'Mihira', 'Ishven', 'Tavishi', 'Ranvay', 'Ojasvi', 'Nivaan',
         'Devika', 'Suhrit', 'Varnika', 'Ariv', 'Naitri', 'Keshvan', 'Yutika', 'Sovaan')
FAMILY = ('Velunath', 'Marvani', 'Thonavel', 'Peravik', 'Dharven', 'Rudravel', 'Korvani',
          'Nantheru', 'Bhavren', 'Soravalli', 'Vedhavir', 'Menorath')


@dataclass(frozen=True)
class Case:
    id: str
    scenario: Scenario
    policy: dict
    provider: dict
    room_order: tuple[str, ...]
    packages: dict[str, int]
    episode: Episode
    patient: str
    birth_date: date
    sex: str
    doctor: str
    member_id: str
    policy_number: str
    submitted_patient: str
    submitted_policy_number: str
    cover: Cover
    admission_at: datetime
    discharge_at: datetime
    pre_receipt: datetime
    discharge_receipt: datetime
    medications: str
    history_addendum: str
    clue: PEDClue | None
    extra_report: bool
    estimate: tuple[BillLine, ...]
    bill: tuple[BillLine, ...]

    @property
    def stay(self) -> int:
        return (self.discharge_at.date() - self.admission_at.date()).days

    @property
    def billed_inr(self) -> Decimal:
        return sum(line.amount for line in self.bill) + self.scenario.total_offset

    @property
    def estimate_inr(self) -> Decimal:
        return sum(line.amount for line in self.estimate)

    @property
    def pre_proc(self) -> str:
        return self.scenario.wrong_estimate_proc or self.scenario.episode

    @property
    def age(self) -> int:
        return _age(self.birth_date, self.admission_at.date())

    def claim(self, stage: str, document_types: frozenset[str]) -> Claim:
        pre = stage == 'PRE_AUTH'
        proc = self.pre_proc if pre else self.scenario.episode
        mismatches = []
        if self.patient != self.submitted_patient:
            mismatches.append('Request patient name differs from the member schedule.')
        if self.policy_number != self.submitted_policy_number:
            mismatches.append('Request policy number differs from the member schedule.')
        package = self.packages.get(proc)
        return Claim(
            stage, self.admission_at.date(), self.cover, self.provider['hospital_id'],
            self.provider['network'], self.scenario.room, self.provider['rooms'], self.room_order,
            self.episode.dx, proc, (EPISODES[proc].dx,), self.estimate if pre else self.bill,
            self.estimate_inr if pre else self.billed_inr, document_types, accident=self.episode.accident,
            exclusion_codes=('INVESTIGATION_ONLY',) if self.scenario.episode == 'EVAL' else (),
            related_ped=(self.episode.dx,) if self.scenario.related else (),
            ped_clues=(self.clue,) if self.clue else (), identity_mismatches=tuple(mismatches),
            eyes_treated=int(proc == 'CAT'), package_inr=money(package) if package is not None else None,
        )


def _age(dob: date, on: date) -> int:
    return on.year - dob.year - ((on.month, on.day) < (dob.month, dob.day))


def _cover(scenario: Scenario, policy: dict, admit: date, dob: date) -> Cover:
    start = admit - timedelta(days=scenario.continuous_days)
    valid_from = start
    year = 1
    while add_months(start, year * 12) <= admit:
        valid_from = add_months(start, year * 12)
        year += 1
    si = policy['coverage']['sum_insured_inr']
    used = si - scenario.si_left if scenario.si_left is not None else 0
    return Cover(start, valid_from, add_months(start, year * 12) - timedelta(days=1),
                 _age(dob, start), money(used), (scenario.declared,) if scenario.declared else ())


def _history(scenario: Scenario, cover: Cover) -> tuple[str, str, PEDClue | None]:
    if scenario.clue:
        before = add_months(cover.continuous_from, -2)
        # A dated refill within the actual statutory look-back is distinct from first diagnosis.
        chronic = {'I10': ('On Telma 40 for 5 years.', 'Hypertension'),
                   'E11': ('T2DM x 7 yrs; on metformin.', 'Type 2 diabetes')}[scenario.clue]
        text = f'{chronic[0]} Prior physician Rx dated {before:%d-%b-%Y} shown at admission.'
        return text, f'{chronic[1]} history recorded on intake.', PEDClue(scenario.clue, before, text)
    if scenario.declared == 'E11.9':
        return ('Metformin (recorded home medicine; see medication reconciliation).',
                'Type 2 diabetes on regular follow-up; member schedule records accepted declaration.', None)
    if scenario.declared == 'E03.9':
        return ('Levothyroxine (home medicine).',
                'Treated hypothyroidism declared on schedule; unrelated to the current surgical indication.', None)
    if scenario.episode == 'COPD':
        return ('Home ipratropium inhaler, start date not in notes.',
                'Past treatment dates not documented in this encounter.', None)
    return 'No regular medicines reported on this intake.', 'No other relevant past history reported.', None


def _lines(episode: Episode, scenario: Scenario, provider: dict, admit: date, rng: Random,
           extras_index: dict, *, include_extras: bool = True) -> list[BillLine]:
    lines = []
    room = scenario.room
    cons_by_room = provider['consultation_by_room']
    ot_by_room = provider['ot_per_hour_by_room']
    consult = cons_by_room[room]
    ot = ot_by_room[room]
    pro_sensitive = len(set(cons_by_room.values())) > 1
    ot_sensitive = len(set(ot_by_room.values())) > 1
    surg = bool(episode.operation_fee)
    op_day = admit if episode.nights <= 2 else admit + timedelta(days=1)
    last = admit + timedelta(days=episode.nights - 1)

    def add(category, name, quantity, rate, on=admit, sensitive=False):
        lines.append(BillLine('', on, category, name, quantity, money(rate), room_sensitive=sensitive))

    ward_days = episode.nights - scenario.icu_days
    if ward_days:
        add('room', f'{room.title()} ward bed and nursing', ward_days, provider['rooms'][room],
            admit + timedelta(days=scenario.icu_days))
    if scenario.icu_days:
        add('icu', 'ICU bed and critical nursing', scenario.icu_days, provider['icu_per_day'])
        add('professional', 'Critical care specialist review', 1, 1850)
    add('professional', 'Admission assessment', 1, consult, sensitive=not scenario.icu_days and pro_sensitive)
    if ward_days:
        add('professional', 'Ward consultant round', ward_days, consult, last, pro_sensitive)
    if surg:
        room_surcharge = (consult - cons_by_room['general']) * 2
        add('professional', 'Operating surgeon fees', 1, episode.operation_fee + room_surcharge, op_day, pro_sensitive)
        add('professional', 'Anaesthesia professional fees', 1,
            2600 if episode.dx == 'H25.9' else 4600 + room_surcharge, op_day, pro_sensitive)
        add('ot', 'Theatre usage (hour)', 2 if episode.dx == 'M17.1' else 1, ot, op_day, ot_sensitive)
        add('ot', 'Recovery bay monitoring', 1, 1350, op_day)  # fixed across room categories
        if episode.implant:
            name, rate = episode.implant
            add('implants_devices', name, 1, rate, op_day)
    if episode.drug_charge:
        add('pharmacy', episode.drug_charge, rng.randint(2, 4), 440 if surg else 360, op_day)
        if episode.dx not in {'H25.9', 'J45.9', 'J44.9'}:
            add('pharmacy', 'Sodium chloride IV bag', 2, 155, admit)
        if surg and episode.dx != 'H25.9':
            add('pharmacy', 'Post-op analgesic issue', 3, 160, last)
        add('consumables', 'Sterile extension tubing', 1, 180, op_day)
        if episode.dx != 'H25.9':
            add('consumables', 'Transparent IV site dressing', 2, 95, op_day)
    add('investigations', episode.investigation, 1, 2400 + rng.randrange(0, 7) * 100, admit)
    add('investigations', 'Complete blood count', 1, 520, admit)
    if episode.nights >= 3:
        add('investigations', 'Complete blood count', 1, 520, last)
        add('investigations', 'Serum electrolytes', 1, 650, last)
    if surg and episode.dx != 'H25.9':
        add('investigations', 'Pre-operative renal profile', 1, 850, admit)
    if include_extras:
        for item_id in scenario.extras:
            row = extras_index[item_id]
            cat = {'I': 'consumables', 'II': 'room', 'III': 'ot', 'IV': 'admin'}[row['list']]
            add(cat, rng.choice(row['aliases']), 1, 140 + rng.randrange(7) * 40, op_day)
    return lines


def _sort_lines(lines: list[BillLine], prefix: str) -> tuple[BillLine, ...]:
    order = list(CATEGORIES)
    sorted_lines = sorted(lines, key=lambda line: (order.index(line.category), line.service_date))
    return tuple(replace(line, id=f'{prefix}{i:02}') for i, line in enumerate(sorted_lines, 1))


def _estimate(lines: list[BillLine], admit: date, extras: dict) -> tuple[BillLine, ...]:
    # Consolidate the quote, preserving daily rates, room-sensitive versus flat fees,
    # and quoted optional extras. Never include final-only bill defects in the quote.
    alias_set = {a for item in extras.values() for a in item['aliases']}
    estimates = []
    groups: dict[tuple[str, bool], Decimal] = {}
    for line in lines:
        if line.category in {'room', 'icu'} or line.particulars in alias_set:
            estimates.append(replace(line, service_date=admit))
        else:
            key = (line.category, line.room_sensitive)
            groups[key] = groups.get(key, money(0)) + line.amount
    for (category, sensitive), amount in groups.items():
        suffix = ' (room-linked)' if sensitive else ''
        estimates.append(BillLine('', admit, category, CATEGORIES[category] + suffix,
                                  1, money(amount * Decimal('0.99')), room_sensitive=sensitive))
    return _sort_lines(estimates, 'E')


def build_case(case_id: str, scenario: Scenario, policy: dict, provider: dict, room_order: tuple[str, ...],
               packages: dict[str, int], extras: dict, seed: int) -> Case:
    rng = Random(f'{seed}:{case_id}:case')
    index = int(case_id.split('-')[-1])
    episode = EPISODES[scenario.episode]
    day = date(2026, 2, 4) + timedelta(days=5 * index + rng.randrange(3))
    admission = datetime.combine(day, time(9 + rng.randrange(4), rng.choice((0, 15, 30, 45))), IST)
    discharge = datetime.combine(day + timedelta(days=episode.nights), time(11, 15 + rng.randrange(12)), IST)
    age_range = ((67, 79) if scenario.plan == 'SENIOR' else
                 (56, 72) if scenario.episode in {'CAT', 'TKR'} else (32, 58))
    dob = date(day.year - rng.randint(*age_range), rng.randrange(1, 13), rng.randrange(1, 29))
    first = (index + rng.randrange(len(GIVEN))) % len(GIVEN)
    # Use an extra invented family-name component keyed to the encounter, not a real roster.
    patient = f'{GIVEN[first]} {FAMILY[rng.randrange(len(FAMILY))]}{("a", "i", "en", "al")[index % 4]}'
    doctor = f'Dr. {GIVEN[(first + 5) % len(GIVEN)]} {FAMILY[(int(scenario.provider[-2:]) + 1) % len(FAMILY)]}'
    policy_number = f'FXP-{scenario.plan}-{index:04d}-Q'
    member_id = f'FXM-{index:04d}-{rng.choice("KVX")}'
    cover = _cover(scenario, policy, day, dob)
    meds, history, clue = _history(scenario, cover)
    raw_bill = _lines(episode, scenario, provider, day, rng, extras)
    # For the wrong-estimate variant the chart and actual treatment still match each other.
    base_estimate = raw_bill if not scenario.wrong_estimate_proc else _lines(
        EPISODES[scenario.wrong_estimate_proc], scenario, provider, day, rng, extras, include_extras=False)
    estimate = _estimate(base_estimate, day, extras)
    if scenario.duplicate:
        raw_bill.append(next(line for line in raw_bill if line.particulars == 'Complete blood count'))
    if scenario.tariff_mode:
        cap = packages[scenario.episode]
        target = money(Decimal(cap) * (1 + (Decimal(policy['tariff']['tolerance_percent'])
                      + (11 if scenario.tariff_mode == 'high' else 0)) / 100))
        i = next(i for i, line in enumerate(raw_bill) if line.particulars == 'Operating surgeon fees')
        package_total = sum(line.amount for line in raw_bill if line.category in policy['tariff']['package_categories'])
        raw_bill[i] = replace(raw_bill[i], rate_inr=raw_bill[i].rate_inr + target - package_total)
    return Case(case_id, scenario, policy, provider, room_order, packages, episode, patient, dob,
                'F' if first % 2 == 0 else 'M', doctor, member_id, policy_number,
                f'{GIVEN[(first + 1) % len(GIVEN)]} {patient.split()[1]}' if scenario.mismatch == 'patient_name' else patient,
                policy_number[:-1] + 'Z' if scenario.mismatch == 'policy_number' else policy_number,
                cover, admission, discharge, admission + timedelta(minutes=36), discharge - timedelta(minutes=12),
                meds, history, clue, index % 3 != 2 and scenario.episode != 'EVAL',
                estimate, _sort_lines(raw_bill, 'L'))
