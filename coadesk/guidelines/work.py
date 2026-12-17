"""A plain description of one piece of proposed work, saved or not."""

from __future__ import annotations

from dataclasses import dataclass

from .constants import ACTION_VERBS, ELEVATION_PHRASES, Action, Elevation
from .models import WorkType


def normalise_material(value: str) -> str:
    return " ".join((value or "").lower().replace("-", " ").split())


@dataclass
class ProposedWork:
    work_type: WorkType
    elevation: str
    action: str
    existing_material: str = ""
    proposed_material: str = ""
    in_kind: bool = False
    visible_from_street: bool = True
    description: str = ""

    @classmethod
    def from_item(cls, item) -> ProposedWork:
        return cls(
            work_type=item.work_type,
            elevation=item.elevation,
            action=item.action,
            existing_material=item.existing_material,
            proposed_material=item.proposed_material,
            in_kind=item.in_kind,
            visible_from_street=item.visible_from_street,
            description=item.description,
        )

    @property
    def label(self) -> str:
        verb = (
            ACTION_VERBS.get(Action(self.action), self.action.title())
            if self.action in Action.values
            else self.action
        )
        phrase = (
            ELEVATION_PHRASES.get(Elevation(self.elevation), "") if self.elevation in Elevation.values else ""
        )
        return f"{verb} {self.work_type.name.lower()} {phrase}".strip()

    @property
    def materials_differ(self) -> bool:
        existing = normalise_material(self.existing_material)
        proposed = normalise_material(self.proposed_material)
        return bool(existing and proposed and existing != proposed)

    @property
    def effectively_in_kind(self) -> bool:
        """In kind as claimed, unless the stated materials contradict it."""
        return self.in_kind and not self.materials_differ

    @property
    def search_text(self) -> str:
        return " ".join(
            filter(
                None,
                [
                    self.work_type.name,
                    " ".join(self.work_type.synonym_list[:4]),
                    Action(self.action).label if self.action in Action.values else self.action,
                    self.existing_material,
                    self.proposed_material,
                    self.description,
                ],
            )
        )
