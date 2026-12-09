"""Write the reference files the backend reads: procedures and insurer member records.

Run after generating cases:  uv run --locked python -m preauth_datagen.export_reference
"""

from .clinical import EPISODES
from .reference import CATEGORIES, REFERENCE, ROOT, read_json, write_json

SCHEDULE = 'pre_auth/member_schedule.pdf'
MEMBER_FIELDS = ('member_id', 'policy_id', 'policy_number', 'patient_name', 'birth_date', 'valid_from',
                 'valid_through', 'continuous_since', 'age_at_enrolment', 'used_inr', 'declared_ped')
# Charges a hospital prices by room category, per its rate card (consultation_by_room,
# ot_per_hour_by_room). The engine needs this for policies that limit proportionate
# deduction to differential billing.
ROOM_LINKED = {
    'consultation_by_room': ['Admission assessment', 'Ward consultant round', 'Operating surgeon fees',
                             'Anaesthesia professional fees'],
    'ot_per_hour_by_room': ['Theatre usage (hour)'],
}


def main() -> None:
    write_json(REFERENCE / 'procedures.json', {
        'note': 'Synthetic procedure catalogue. Diagnosis compatibility is only the expected pair in '
                'this benchmark, not a clinical knowledge base.',
        'procedures': {
            code: {'treatment': e.treatment, 'diagnoses': [e.dx],
                   'exclusion_codes': ['INVESTIGATION_ONLY'] if code == 'EVAL' else []}
            for code, e in EPISODES.items()
        },
        'room_linked_services': ROOM_LINKED,
        'bill_sections': CATEGORIES,
    })
    members = []
    for path in sorted((ROOT / 'data' / 'truth').glob('*.json')):
        fields = read_json(path)['documents'][SCHEDULE]['fields']
        members.append({name: fields[name]['value'] for name in MEMBER_FIELDS})
    write_json(REFERENCE / 'members.json', {
        'note': 'Synthetic insurer member records, as the insurer would hold them. Derived from the '
                'member schedule of each generated case.',
        'members': members,
    })
    print(f'wrote {len(EPISODES)} procedures and {len(members)} members')


if __name__ == '__main__':
    main()
