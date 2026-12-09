"""Deliberate cases. Lanes here are independent assertions, never engine input."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    tag: str
    episode: str
    plan: str
    provider: str
    discharge_lane: str
    pre_auth_lane: str = ''
    room: str = 'general'
    continuous_days: int = 1430
    icu_days: int = 0
    extras: tuple[str, ...] = ()
    declared: str = ''
    related: bool = False
    clue: str = ''
    si_left: int | None = None
    tariff_mode: str = ''
    duplicate: bool = False
    total_offset: int = 0
    omit: str = ''
    mismatch: str = ''
    wrong_estimate_proc: str = ''

    @property
    def pre_lane(self) -> str:
        return self.pre_auth_lane or self.discharge_lane


# Extras are historical List IDs, matched from their printed alias by the adjudicator.
GLOVES = ('I-56',)
BUNDLED = ('II-36', 'III-4', 'IV-1')
SCENARIOS = {
    'PA-001': Scenario('clean', 'APP', 'PRIME', 'H01', 'GREEN'),
    'PA-002': Scenario('clean', 'CAP', 'PLUS', 'H02', 'GREEN', room='twin'),
    'PA-003': Scenario('clean', 'CHOL', 'PRIME', 'H03', 'GREEN', room='single'),
    'PA-004': Scenario('clean', 'URS', 'GROUP', 'H04', 'GREEN'),
    'PA-005': Scenario('clean', 'DEN', 'PRIME', 'H06', 'GREEN'),
    'PA-006': Scenario('clean', 'ORIF', 'PRIME', 'H05', 'GREEN'),
    'PA-007': Scenario('room_proportionate', 'HER', 'CORE', 'H01', 'AMBER', room='single',
                       extras=('I-56', 'II-22', 'III-8', 'IV-1')),
    'PA-008': Scenario('room_proportionate_category', 'URS', 'PLUS', 'H02', 'AMBER', room='single'),
    'PA-009': Scenario('room_no_differential_billing', 'CHOL', 'PLUS', 'H03', 'AMBER', room='single'),
    'PA-010': Scenario('consumables_no_rider', 'APP', 'PLUS', 'H04', 'AMBER', extras=GLOVES),
    'PA-011': Scenario('consumables_rider', 'APP', 'PRIME', 'H04', 'GREEN', extras=GLOVES),
    'PA-012': Scenario('bundled_list_ii_iii_iv', 'CAT', 'PRIME', 'H05', 'AMBER', extras=BUNDLED),
    'PA-013': Scenario('co_pay', 'HER', 'CORE', 'H06', 'AMBER', room='twin'),
    'PA-014': Scenario('initial_wait_illness', 'APP', 'PRIME', 'H02', 'RED', continuous_days=12),
    'PA-015': Scenario('initial_wait_accident_allowed', 'ORIF', 'PLUS', 'H04', 'GREEN', continuous_days=12),
    'PA-016': Scenario('specific_wait', 'CAT', 'PLUS', 'H05', 'RED', continuous_days=450),
    'PA-017': Scenario('declared_ped_inside_wait', 'DM', 'CORE', 'H01', 'RED', continuous_days=280,
                       declared='E11.9', related=True),
    'PA-018': Scenario('declared_ped_after_wait', 'DM', 'PLUS', 'H02', 'GREEN', continuous_days=901,
                       declared='E11.9', related=True),
    'PA-019': Scenario('group_ped_from_day_one', 'DM', 'GROUP', 'H03', 'GREEN', continuous_days=1,
                       declared='E11.9', related=True),
    'PA-020': Scenario('undeclared_ped_young', 'APP', 'PRIME', 'H04', 'RED', continuous_days=219,
                       clue='I10'),
    'PA-021': Scenario('undeclared_ped_after_moratorium', 'CAP', 'PLUS', 'H02', 'RED',
                       continuous_days=2251, clue='E11'),
    'PA-022': Scenario('non_network', 'APP', 'PRIME', 'H07', 'RED'),
    'PA-023': Scenario('tariff_above_15_pct', 'HER', 'PRIME', 'H03', 'RED', 'GREEN', tariff_mode='high'),
    'PA-024': Scenario('duplicate_line', 'URS', 'PRIME', 'H05', 'RED', 'GREEN', duplicate=True),
    'PA-025': Scenario('missing_pre_auth_investigation', 'CAP', 'PRIME', 'H01', 'GREEN', 'RED', omit='investigation'),
    'PA-026': Scenario('policy_number_mismatch', 'APP', 'PRIME', 'H02', 'RED', mismatch='policy_number'),
    'PA-027': Scenario('bill_totals_mismatch', 'CHOL', 'PRIME', 'H04', 'RED', 'GREEN', total_offset=2470),
    'PA-028': Scenario('diagnosis_estimate_mismatch', 'APP', 'PRIME', 'H05', 'GREEN', 'RED', wrong_estimate_proc='TKR'),
    'PA-029': Scenario('sum_insured_nearly_exhausted', 'TKR', 'PRIME', 'H04', 'RED', si_left=18000),
    'PA-030': Scenario('investigation_only', 'EVAL', 'GROUP', 'H06', 'RED', extras=('IV-2',)),
    'PA-031': Scenario('cataract_per_eye_cap', 'CAT', 'PLUS', 'H02', 'AMBER'),
    'PA-032': Scenario('icu_cap_only', 'CHF', 'PLUS', 'H04', 'AMBER', icu_days=1),
    'PA-033': Scenario('clean', 'PCNL', 'PRIME', 'H05', 'GREEN'),
    'PA-034': Scenario('clean', 'HAEM', 'GROUP', 'H02', 'GREEN'),
    'PA-035': Scenario('clean', 'AST', 'PLUS', 'H06', 'GREEN'),
    'PA-036': Scenario('clean', 'COPD', 'PRIME', 'H03', 'GREEN'),
    'PA-037': Scenario('specific_wait_boundary_allowed', 'HER', 'PLUS', 'H01', 'GREEN', continuous_days=730),
    'PA-038': Scenario('initial_wait_boundary_allowed', 'CAP', 'PLUS', 'H02', 'GREEN', continuous_days=30),
    'PA-039': Scenario('senior_sublimit_and_co_pay', 'CAT', 'SENIOR', 'H04', 'AMBER', room='twin'),
    'PA-040': Scenario('room_cap_no_ratio_clause', 'TKR', 'GROUP', 'H06', 'AMBER', room='deluxe'),
    'PA-041': Scenario('tariff_at_15_pct_allowed', 'APP', 'PRIME', 'H01', 'GREEN', tariff_mode='boundary'),
    'PA-042': Scenario('patient_name_mismatch', 'DEN', 'PLUS', 'H06', 'RED', mismatch='patient_name'),
    'PA-043': Scenario('missing_discharge_summary', 'CHF', 'PRIME', 'H05', 'RED', 'GREEN', omit='discharge_summary'),
    'PA-044': Scenario('outside_plan_network', 'HER', 'GROUP', 'H05', 'RED'),
    'PA-045': Scenario('rider_does_not_unbundle', 'CHOL', 'PRIME', 'H03', 'AMBER',
                       extras=(*GLOVES, 'II-36', 'III-8', 'IV-1')),
    'PA-046': Scenario('unrelated_declared_ped', 'HER', 'CORE', 'H06', 'AMBER', continuous_days=900,
                       declared='E03.9'),
    'PA-047': Scenario('sum_insured_exhausted', 'DEN', 'GROUP', 'H01', 'RED', si_left=0),
    'PA-048': Scenario('initial_wait_accident_allowed', 'ORIF', 'PLUS', 'H02', 'GREEN', continuous_days=29),
    'PA-049': Scenario('specific_wait_and_non_network', 'URS', 'CORE', 'H08', 'RED', continuous_days=60),
    'PA-050': Scenario('senior_fixed_room_cap', 'CHOL', 'SENIOR', 'H05', 'AMBER', room='single'),
}

SCRIPT_CASE_IDS = frozenset({'PA-005', 'PA-015', 'PA-024', 'PA-034', 'PA-042', 'PA-048'})
SAMPLE_CASE_IDS = ('PA-001', 'PA-007', 'PA-020', 'PA-027', 'PA-014', 'PA-005')
HEAVY_CASE_IDS = frozenset({'PA-005', 'PA-008', 'PA-012', 'PA-016', 'PA-020', 'PA-023', 'PA-024', 'PA-027',
                            'PA-030', 'PA-033', 'PA-035', 'PA-038', 'PA-042', 'PA-044', 'PA-047', 'PA-049'})
