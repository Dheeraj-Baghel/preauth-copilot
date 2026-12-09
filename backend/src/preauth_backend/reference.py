"""Reference data the checks need: policies, hospitals, tariffs, code lists.

Read from data/reference. In a real deployment these come from the insurer's systems.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import engine


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Reference:
    policies: dict[str, dict]
    hospitals: dict[str, dict]
    room_order: tuple[str, ...]
    packages: dict[str, dict[str, int]]
    procedures: dict[str, dict]
    room_linked: dict[str, tuple[str, ...]]
    bill_sections: dict[str, str]  # normalised heading -> category
    non_payables: dict[str, tuple[str, int]]
    medicines: tuple[dict, ...]

    @classmethod
    def load(cls, directory: Path) -> "Reference":
        hospitals = _read(directory / "hospitals.json")
        procedures = _read(directory / "procedures.json")
        return cls(
            policies={
                p.name.split(".")[0]: _read(p)
                for p in sorted((directory / "policies").glob("*.rules.json"))
            },
            hospitals={h["hospital_id"]: h for h in hospitals["hospitals"]},
            room_order=tuple(hospitals["room_order"]),
            packages={
                card["hospital_id"]: card["package_inr"]
                for card in _read(directory / "tariffs.json")["network_tariffs"]
            },
            procedures=procedures["procedures"],
            room_linked={k: tuple(v) for k, v in procedures["room_linked_services"].items()},
            bill_sections={
                engine.normalise(label): category
                for category, label in procedures["bill_sections"].items()
            },
            non_payables=engine.item_index(_read(directory / "non_payables.json")["items"]),
            medicines=tuple(_read(directory / "drug_conditions.json")["medicines"]),
        )

    def package_inr(self, hospital_id: str, procedure_code: str) -> int | None:
        return self.packages.get(hospital_id, {}).get(procedure_code)


@lru_cache
def get_reference(directory: Path) -> Reference:
    return Reference.load(directory)
