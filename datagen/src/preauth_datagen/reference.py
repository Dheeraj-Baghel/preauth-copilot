"""Read fixture inputs and create the synthetic negotiated rate cards."""

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from .clinical import EPISODES

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / 'data'
REFERENCE = DATA / 'reference'
CATEGORIES = {
    'room': 'Room & nursing', 'icu': 'Intensive care', 'professional': 'Professional fees',
    'ot': 'Operation theatre', 'pharmacy': 'Pharmacy', 'consumables': 'Consumables',
    'implants_devices': 'Implants / devices', 'investigations': 'Investigations',
    'admin': 'Administrative / other',
}


def read_json(path: Path) -> dict:
    with path.open(encoding='utf-8') as file:
        return json.load(file)


def _json_value(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError(f'Not serialisable: {value!r}')


def write_json(path: Path, value, *, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, default=_json_value, ensure_ascii=False,
                               indent=None if compact else 2,
                               separators=(',', ':') if compact else None) + '\n', encoding='utf-8')


def load_policies() -> dict[str, dict]:
    return {p.name.split('.')[0]: read_json(p) for p in sorted((REFERENCE / 'policies').glob('*.rules.json'))}


def tariff_book(hospitals: list[dict]) -> dict:
    cards = []
    for provider in hospitals:
        if not provider['network']:
            continue
        # A small between-site variation, independent of the case random seed.
        factor = {'H01': 100, 'H02': 96, 'H03': 98, 'H04': 110, 'H05': 105, 'H06': 93}[provider['hospital_id']]
        cards.append({
            'hospital_id': provider['hospital_id'],
            'package_inr': {k: round(e.package_base * factor / 50000) * 500
                            for k, e in EPISODES.items() if e.package_base is not None},
            'rate_card': {'room_per_day_inr': provider['rooms'], 'icu_per_day_inr': provider['icu_per_day'],
                          'consultation_inr': provider['consultation_by_room'],
                          'ot_per_hour_inr': provider['ot_per_hour_by_room']},
        })
    return {'note': 'Synthetic agreed tariffs; not market quotes. Policy clause 6.3 defines package scope and tolerance.',
            'currency': 'INR', 'procedures': {k: e.treatment for k, e in EPISODES.items() if e.package_base},
            'network_tariffs': cards}
