# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — what devices, cable assemblies and device assemblies are made
of, in the library (Phase 8c-3, design log §139, §141).

Stored in the component's attributes (component ids inside; library export /
import writes names instead, to_portable / from_portable):

- a **device**: its built-in connectors ("builtin_connectors": slot X1 → a
  connector component) and its attached cables ("attached_cables": slot W1,
  a library cable, a fixed length, an end connector with its slot or flying
  leads, and per conductor the device pin and the end connector's pin);
- a **cable assembly** (component type cable_assembly): a library cable, a
  fixed length, End A / End B (a connector or flying leads) and per
  conductor its End A and End B pins;
- a **device assembly** (component type device_assembly): a device and the
  connectors fitted to its open-end attached cables — per fitted connector
  its cable, its slot and per conductor the cavity it goes into. The leads
  of one cable may go into several connectors (§145): one entry each. A lead
  lengthened to reach its connector has an **extension** (wire type, length).

A configuration number (Appendix B) follows from what a device has.
"""

from __future__ import annotations

from dataclasses import dataclass, field

CTYPE_DEVICE_ASSEMBLY = "device_assembly"

# The slots of a cable assembly's two ends (its designation is W5-X1 / W5-X2).
END_A_SLOT, END_B_SLOT = "X1", "X2"

# What a child item is to its parent (component_instances.part_slot is its slot).
ROLE_BUILTIN = "builtin"        # a device's built-in connector
ROLE_CABLE_END = "cable_end"    # the connector at the end of a device's attached cable
ROLE_FITTED = "fitted"          # a device assembly's connector fitted to an open-end cable
ROLE_ASSEMBLY_END = "assembly_end"   # a cable assembly's End A / End B
ROLE_JOINT = "joint"            # a splice joining a flying lead to its extension (§145)


@dataclass
class Lead:
    """One conductor of an attached cable / cable assembly: where its two ends go."""
    no: int
    start_pin: str = ""     # device pin (attached cable) / End A pin (cable assembly)
    end_pin: str = ""       # end connector pin / End B pin; "" = a loose end


@dataclass
class BuiltinConnector:
    slot: str
    connector_id: int | None


@dataclass
class AttachedCable:
    slot: str
    cable_id: int | None
    length_mm: float = 0.0
    end_connector_id: int | None = None       # None: flying leads
    end_slot: str = ""                        # the end connector's slot (X2)
    leads: list[Lead] = field(default_factory=list)

    @property
    def open_end(self) -> bool:
        return self.end_connector_id is None


@dataclass
class DeviceParts:
    builtin: list[BuiltinConnector] = field(default_factory=list)
    cables: list[AttachedCable] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not self.builtin and not self.cables


@dataclass
class CableAssembly:
    cable_id: int | None = None
    length_mm: float = 0.0
    end_a_id: int | None = None               # None: flying leads
    end_b_id: int | None = None
    leads: list[Lead] = field(default_factory=list)   # start_pin: End A, end_pin: End B


@dataclass
class Extension:
    """The wire that lengthens a flying lead to its fitted connector (§145)."""
    wire_type_id: int | None = None
    length_mm: float | None = None            # None: not typed yet ("Default — verify")


@dataclass
class Fitted:
    cable_slot: str                           # the device's open-end cable (W2)
    connector_id: int | None
    slot: str = ""                            # the fitted connector's slot (X3)
    cavities: dict[int, str] = field(default_factory=dict)   # conductor no → cavity
    extensions: dict[int, Extension] = field(default_factory=dict)   # conductor no → its extension

    def structure(self) -> tuple:
        """
        What makes two fitted connectors the same: which connector, on which
        cable, which lead into which cavity, which leads extended. Not its
        slot (the drawing's A11-X70 is the library's X3) nor the extensions'
        wire type and length.
        """
        return (self.cable_slot, self.connector_id, tuple(sorted(self.cavities.items())),
                tuple(sorted(self.extensions)))


@dataclass
class DeviceAssembly:
    device_id: int | None = None
    fitted: list[Fitted] = field(default_factory=list)


# ── Reading and writing the attributes ───────────────────────────────────────

def _int(v) -> int | None:
    try:
        return int(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _float(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _leads(rows) -> list[Lead]:
    out = []
    for d in rows or []:
        if isinstance(d, dict) and _int(d.get("no")) is not None:
            out.append(Lead(int(d["no"]), str(d.get("start_pin") or ""), str(d.get("end_pin") or "")))
    return out


def device_parts(attrs: dict) -> DeviceParts:
    parts = DeviceParts()
    for d in attrs.get("builtin_connectors") or []:
        if isinstance(d, dict):
            parts.builtin.append(BuiltinConnector(str(d.get("slot") or ""), _int(d.get("connector_id"))))
    for d in attrs.get("attached_cables") or []:
        if isinstance(d, dict):
            parts.cables.append(AttachedCable(
                slot=str(d.get("slot") or ""), cable_id=_int(d.get("cable_id")),
                length_mm=_float(d.get("length_mm")), end_connector_id=_int(d.get("end_connector_id")),
                end_slot=str(d.get("end_slot") or ""), leads=_leads(d.get("leads"))))
    return parts


def device_parts_attrs(parts: DeviceParts) -> dict:
    return {
        "builtin_connectors": [{"slot": b.slot, "connector_id": b.connector_id} for b in parts.builtin],
        "attached_cables": [{
            "slot": c.slot, "cable_id": c.cable_id, "length_mm": c.length_mm,
            "end_connector_id": c.end_connector_id, "end_slot": c.end_slot if c.end_connector_id else "",
            "leads": [{"no": ld.no, "start_pin": ld.start_pin, "end_pin": ld.end_pin} for ld in c.leads],
        } for c in parts.cables],
    }


def cable_assembly(attrs: dict) -> CableAssembly:
    return CableAssembly(cable_id=_int(attrs.get("cable_id")), length_mm=_float(attrs.get("length_mm")),
                         end_a_id=_int(attrs.get("end_a_id")), end_b_id=_int(attrs.get("end_b_id")),
                         leads=_leads(attrs.get("leads")))


def cable_assembly_attrs(ca: CableAssembly) -> dict:
    return {"cable_id": ca.cable_id, "length_mm": ca.length_mm, "end_a_id": ca.end_a_id, "end_b_id": ca.end_b_id,
            "leads": [{"no": ld.no, "start_pin": ld.start_pin, "end_pin": ld.end_pin} for ld in ca.leads]}


def device_assembly(attrs: dict) -> DeviceAssembly:
    da = DeviceAssembly(device_id=_int(attrs.get("device_id")))
    for d in attrs.get("fitted") or []:
        if isinstance(d, dict):
            cav = {}
            for k, v in (d.get("cavities") or {}).items():
                if _int(k) is not None and v not in (None, ""):
                    cav[int(k)] = str(v)
            ext = {}
            for k, v in (d.get("extensions") or {}).items():
                if _int(k) is not None and isinstance(v, dict):
                    length = v.get("length_mm")
                    ext[int(k)] = Extension(_int(v.get("wire_type_id")),
                                            _float(length) if length not in (None, "") else None)
            da.fitted.append(Fitted(str(d.get("cable_slot") or ""), _int(d.get("connector_id")),
                                    str(d.get("slot") or ""), cav, ext))
    return da


def _extensions_attrs(f: Fitted) -> dict:
    return {str(k): {"wire_type_id": e.wire_type_id, "length_mm": e.length_mm}
            for k, e in sorted(f.extensions.items())}


def device_assembly_attrs(da: DeviceAssembly) -> dict:
    return {"device_id": da.device_id,
            "fitted": [{"cable_slot": f.cable_slot, "connector_id": f.connector_id, "slot": f.slot,
                        "cavities": {str(k): v for k, v in sorted(f.cavities.items())},
                        **({"extensions": _extensions_attrs(f)} if f.extensions else {})} for f in da.fitted]}


# ── Configuration (Appendix B) ───────────────────────────────────────────────

def configuration(parts: DeviceParts) -> str:
    """
    Appendix B's configuration from what the device has: 1 built-in
    connectors; 2 an attached cable ending in a connector; 3 one ending in
    flying leads; 4 / 5 built-in connectors as well. Several cables of both
    kinds: both numbers ("4 and 5"). '' for a device with neither.
    """
    if parts.empty:
        return ""
    ends = {c.open_end for c in parts.cables}
    if not parts.cables:
        return "1"
    nums = sorted({(4 if parts.builtin else 2) + (1 if leads else 0) for leads in ends})
    return " and ".join(str(n) for n in nums)


def configuration_text(parts: DeviceParts) -> str:
    n = configuration(parts)
    if not n:
        return "its own pins only"
    what = []
    if parts.builtin:
        what.append(f"{len(parts.builtin)} built-in connector{'s' if len(parts.builtin) != 1 else ''}")
    with_conn = sum(1 for c in parts.cables if not c.open_end)
    leads = sum(1 for c in parts.cables if c.open_end)
    if with_conn:
        what.append(f"{with_conn} attached cable{'s' if with_conn != 1 else ''} with a connector")
    if leads:
        what.append(f"{leads} attached cable{'s' if leads != 1 else ''} with flying leads")
    return f"{n} — " + ", ".join(what)


# ── Library export / import: ids ↔ names ─────────────────────────────────────

def to_portable(component_type: str, attrs: dict, name_of: dict[int, str]) -> dict:
    """The attributes with component names in place of ids (for a library file)."""
    def n(cid) -> str | None:
        return name_of.get(cid) if cid is not None else None
    out = dict(attrs)
    if component_type == "device" and ("builtin_connectors" in attrs or "attached_cables" in attrs):
        p = device_parts(attrs)
        out["builtin_connectors"] = [{"slot": b.slot, "connector": n(b.connector_id)} for b in p.builtin]
        out["attached_cables"] = [{
            "slot": c.slot, "cable": n(c.cable_id), "length_mm": c.length_mm,
            "end_connector": n(c.end_connector_id), "end_slot": c.end_slot,
            "leads": [{"no": ld.no, "start_pin": ld.start_pin, "end_pin": ld.end_pin} for ld in c.leads],
        } for c in p.cables]
    elif component_type == "cable_assembly":
        ca = cable_assembly(attrs)
        out.update({"cable": n(ca.cable_id), "end_a": n(ca.end_a_id), "end_b": n(ca.end_b_id)})
        for k in ("cable_id", "end_a_id", "end_b_id"):
            out.pop(k, None)
    elif component_type == CTYPE_DEVICE_ASSEMBLY:
        da = device_assembly(attrs)
        out["device"] = n(da.device_id)
        out.pop("device_id", None)
        out["fitted"] = [{"cable_slot": f.cable_slot, "connector": n(f.connector_id), "slot": f.slot,
                          "cavities": {str(k): v for k, v in f.cavities.items()},
                          **({"extensions": {str(k): {"wire_type": n(e.wire_type_id), "length_mm": e.length_mm}
                                             for k, e in sorted(f.extensions.items())}} if f.extensions else {})}
                         for f in da.fitted]
    return out


def from_portable(component_type: str, attrs: dict, id_of: dict[str, int]) -> dict:
    """The attributes from a library file, names resolved to this project's ids (unknown: None)."""
    def i(name) -> int | None:
        return id_of.get(str(name)) if name else None
    out = dict(attrs)
    if component_type == "device" and ("builtin_connectors" in attrs or "attached_cables" in attrs):
        out["builtin_connectors"] = [{"slot": d.get("slot", ""), "connector_id": i(d.get("connector"))}
                                     for d in attrs.get("builtin_connectors") or [] if isinstance(d, dict)]
        out["attached_cables"] = [{
            "slot": d.get("slot", ""), "cable_id": i(d.get("cable")), "length_mm": d.get("length_mm", 0),
            "end_connector_id": i(d.get("end_connector")), "end_slot": d.get("end_slot", ""),
            "leads": d.get("leads") or []} for d in attrs.get("attached_cables") or [] if isinstance(d, dict)]
    elif component_type == "cable_assembly":
        out.update({"cable_id": i(attrs.get("cable")), "end_a_id": i(attrs.get("end_a")),
                    "end_b_id": i(attrs.get("end_b"))})
        for k in ("cable", "end_a", "end_b"):
            out.pop(k, None)
    elif component_type == CTYPE_DEVICE_ASSEMBLY:
        out["device_id"] = i(attrs.get("device"))
        out.pop("device", None)
        out["fitted"] = [{"cable_slot": d.get("cable_slot", ""), "connector_id": i(d.get("connector")),
                          "slot": d.get("slot", ""), "cavities": d.get("cavities") or {},
                          **({"extensions": {k: {"wire_type_id": i(v.get("wire_type")),
                                                 "length_mm": v.get("length_mm")}
                                             for k, v in d["extensions"].items() if isinstance(v, dict)}}
                             if isinstance(d.get("extensions"), dict) and d["extensions"] else {})}
                         for d in attrs.get("fitted") or [] if isinstance(d, dict)]
    return out


def referenced_ids(component_type: str, attrs: dict) -> set[int]:
    """The library components this one refers to (it cannot be deleted while they are used)."""
    out: set[int] = set()
    if component_type == "device":
        p = device_parts(attrs)
        out |= {b.connector_id for b in p.builtin if b.connector_id}
        for c in p.cables:
            out |= {x for x in (c.cable_id, c.end_connector_id) if x}
    elif component_type == "cable_assembly":
        ca = cable_assembly(attrs)
        out |= {x for x in (ca.cable_id, ca.end_a_id, ca.end_b_id) if x}
    elif component_type == CTYPE_DEVICE_ASSEMBLY:
        da = device_assembly(attrs)
        out |= {x for x in [da.device_id] + [f.connector_id for f in da.fitted] if x}
        out |= {e.wire_type_id for f in da.fitted for e in f.extensions.values() if e.wire_type_id}
    return out
