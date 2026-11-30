# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — component values (design log §175).

A device part has a Value ("2.2 kΩ", "2N3904", "10 A") and a Rating
("1/4 W", "32 V"), kept as typed in its attributes "value" / "rating". Every
item made from it shows them, unless the item has its own
(component_instances.value / rating; NULL = the part's). An item's
show_value 0 keeps the value off the sheet; it still counts in the BOM.

Only devices have values. Qt-free.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from app.database.connection import db

KEEP = object()          # set_item: leave this one as it is


class NotADevice(ValueError):
    """Only devices have a value (§175 point 3)."""


@dataclass
class ItemValue:
    part_value: str = ""            # the library part's
    part_rating: str = ""
    own_value: str | None = None    # the item's own; None = the part's
    own_rating: str | None = None
    show: bool = True

    @property
    def value(self) -> str:
        return self.part_value if self.own_value is None else self.own_value

    @property
    def rating(self) -> str:
        return self.part_rating if self.own_rating is None else self.own_rating

    @property
    def shown(self) -> str:
        """The value drawn on the sheet: "" when there is none or the item hides it."""
        return self.value if self.show else ""


def _text(v) -> str:
    return str(v).strip() if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""


def part_values(attrs: dict | str | None) -> tuple[str, str]:
    """A part's (value, rating) from its attributes (a dict, or their JSON)."""
    if isinstance(attrs, str) or attrs is None:
        try:
            attrs = json.loads(attrs or "{}")
        except (TypeError, ValueError):
            attrs = {}
    if not isinstance(attrs, dict):
        return "", ""
    return _text(attrs.get("value")), _text(attrs.get("rating"))


def resolve(component_type: str | None, attrs, own_value, own_rating, show) -> ItemValue | None:
    """An item's values from its part's attributes and its own columns; None for anything but a device."""
    if component_type != "device":
        return None
    pv, pr = part_values(attrs)
    return ItemValue(pv, pr, None if own_value is None else str(own_value),
                     None if own_rating is None else str(own_rating), show is None or bool(show))


def of_item(instance_id: int) -> ItemValue | None:
    """The values of one item (None: not a device, or no such item)."""
    r = db.fetchone("SELECT c.component_type, c.attributes_json, ci.value, ci.rating, ci.show_value "
                    "FROM component_instances ci JOIN components c ON c.id = ci.component_id WHERE ci.id = ?",
                    (instance_id,))
    if r is None:
        return None
    return resolve(r["component_type"], r["attributes_json"], r["value"], r["rating"], r["show_value"])


def by_item() -> dict[int, ItemValue]:
    """Every device item's values, by item id (for the BOM, the Device Tree)."""
    return {r["id"]: v for r in db.fetchall(
        "SELECT ci.id, c.component_type, c.attributes_json, ci.value, ci.rating, ci.show_value "
        "FROM component_instances ci JOIN components c ON c.id = ci.component_id "
        "WHERE c.component_type = 'device'")
        if (v := resolve(r["component_type"], r["attributes_json"], r["value"], r["rating"],
                         r["show_value"])) is not None}


def _own(text) -> str | None:
    """What is stored for a typed override: empty = the part's (NULL)."""
    if text is None:
        return None
    text = str(text).strip()
    return text or None


def set_item(instance_id: int, value=KEEP, rating=KEEP, show=KEEP) -> ItemValue:
    """
    Give an item its own value / rating (None or "" = the part's again) or
    its show tick. Refused (NotADevice) for anything but a device.
    """
    r = db.fetchone("SELECT ci.designation, c.component_type FROM component_instances ci "
                    "JOIN components c ON c.id = ci.component_id WHERE ci.id = ?", (instance_id,))
    if r is None:
        raise NotADevice("No such item.")
    if r["component_type"] != "device":
        kind = str(r["component_type"] or "item").replace("_", " ")
        raise NotADevice(f"{r['designation'] or 'The item'} is a {kind}: only devices have a value.")
    sets, args = [], []
    if value is not KEEP:
        sets.append("value = ?")
        args.append(_own(value))
    if rating is not KEEP:
        sets.append("rating = ?")
        args.append(_own(rating))
    if show is not KEEP:
        sets.append("show_value = ?")
        args.append(1 if show else 0)
    if sets:
        db.execute(f"UPDATE component_instances SET {', '.join(sets)} WHERE id = ?", (*args, instance_id))
        db.commit()
    out = of_item(instance_id)
    assert out is not None
    return out
