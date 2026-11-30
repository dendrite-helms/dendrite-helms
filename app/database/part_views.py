# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — a part's views and 3D model, and the views shown on harness
sheets (Phase 11e, design log §163). No Qt here.

Library:
    views(component_id)                  its views (top, pin side …), in ORDER
    view(component_id, name)             one, or None
    model(component_id)                  its 3D display model, or None
    import_step(component_id, result, choices)
                                         store what the STEP worker made, as the user
                                         named, turned and mirrored the six pictures —
                                         replacing the part's views and model
    rename_view / delete_view / copy_views
    required(component_type)             the views a part must have from an import

Harness sheets:
    view_items(sheet_id)                 the connectors' other views shown there
    place_view_item / move_view_item / set_view_item_scale / delete_view_item
    set_flip(node_id, flip)              a top view seen from the other face
"""

from __future__ import annotations

import json
import zlib
from array import array
from dataclasses import dataclass

from app.cad import view_geometry as vg
from app.database.connection import db


class ViewError(Exception):
    """Refused; the message says why."""


@dataclass
class StoredView:
    component_id: int
    name: str                      # vg.TOP …
    lines: vg.Lines
    w: float
    h: float
    look: vg.Vec3 | None = None
    up: vg.Vec3 | None = None
    attach: tuple[float, float, float, float] | None = None
    source: str = ""

    @property
    def label(self) -> str:
        return vg.NAMES.get(self.name, self.name)


@dataclass
class StoredModel:
    component_id: int
    vertices: array                # float32 x, y, z …
    triangles: array               # uint32, three per triangle
    size: tuple[float, float, float] | None = None
    source: str = ""

    @property
    def triangle_count(self) -> int:
        return len(self.triangles) // 3


@dataclass
class ViewItemData:
    """A connector's other view on its harness sheet (the pin side view …)."""
    id: int
    sheet_id: int
    node_id: int
    view: str
    x: float
    y: float
    scale: float = 1.0


SCALE_MIN, SCALE_MAX = 0.25, 20.0
SHOWN_ON_SHEET = (vg.PIN_SIDE, vg.CABLE_SIDE)     # the views a connector can show beside its node


def required(component_type: str) -> tuple[str, ...]:
    """A connector needs its top and pin side views (§163 point 3); a device its top view."""
    return (vg.TOP, vg.PIN_SIDE) if component_type == "connector" else (vg.TOP,)


def _vec(text) -> vg.Vec3 | None:
    if not text:
        return None
    v = json.loads(text)
    return (float(v[0]), float(v[1]), float(v[2]))


def _stored(r) -> StoredView:
    attach = json.loads(r["attach_json"]) if r["attach_json"] else None
    return StoredView(r["component_id"], r["view"], vg.decode(r["lines"]), r["width_mm"], r["height_mm"],
                      _vec(r["look_json"]), _vec(r["up_json"]), tuple(attach) if attach else None,
                      r["source"] or "")


def views(component_id: int | None) -> list[StoredView]:
    if not component_id:
        return []
    rows = db.fetchall("SELECT * FROM component_views WHERE component_id = ?", (component_id,))
    found = [_stored(r) for r in rows]
    rank = {n: i for i, n in enumerate(vg.ORDER)}
    return sorted(found, key=lambda v: rank.get(v.name, 99))


def view(component_id: int | None, name: str) -> StoredView | None:
    if not component_id:
        return None
    r = db.fetchone("SELECT * FROM component_views WHERE component_id = ? AND view = ?", (component_id, name))
    return _stored(r) if r else None


def view_names(component_id: int | None) -> list[str]:
    return [v.name for v in views(component_id)]


def has_views(component_id: int | None) -> bool:
    return bool(component_id) and db.fetchone(
        "SELECT 1 FROM component_views WHERE component_id = ? LIMIT 1", (component_id,)) is not None


def model(component_id: int | None) -> StoredModel | None:
    if not component_id:
        return None
    r = db.fetchone("SELECT * FROM component_models WHERE component_id = ?", (component_id,))
    if r is None:
        return None
    verts, tris = array("f"), array("I")
    verts.frombytes(zlib.decompress(r["vertices"]))
    tris.frombytes(zlib.decompress(r["triangles"]))
    size = _vec(r["size_json"])
    return StoredModel(component_id, verts, tris, size, r["source"] or "")


def has_model(component_id: int | None) -> bool:
    return bool(component_id) and db.fetchone(
        "SELECT 1 FROM component_models WHERE component_id = ?", (component_id,)) is not None


# ── Storing ─────────────────────────────────────────────────────────────────

def _insert_view(component_id: int, pic: vg.Picture) -> None:
    db.execute(
        "INSERT INTO component_views (component_id, view, lines, width_mm, height_mm, look_json, up_json, "
        "attach_json, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (component_id, pic.name, vg.encode(pic.lines), pic.w, pic.h, json.dumps(list(pic.look)),
         json.dumps(list(pic.up)), json.dumps(list(pic.attach)) if pic.attach else None, pic.source))


def _store_model(component_id: int, verts: array, tris: array, size, source: str) -> None:
    db.execute("DELETE FROM component_models WHERE component_id = ?", (component_id,))
    db.execute("INSERT INTO component_models (component_id, vertices, triangles, size_json, source) "
               "VALUES (?, ?, ?, ?, ?)",
               (component_id, zlib.compress(verts.tobytes()), zlib.compress(tris.tobytes()),
                json.dumps(list(size)) if size else None, source))


def raw_views(result: dict) -> dict[str, vg.RawView]:
    """The six pictures of a STEP worker result, by direction key."""
    out = {}
    for key in vg.DIRECTION_KEYS:
        v = (result.get("views") or {}).get(key)
        if v is not None:
            out[key] = vg.RawView(key, v["lines"], tuple(v["look"]), tuple(v["up"]))   # type: ignore[arg-type]
    return out


def mesh_arrays(result: dict) -> tuple[array, array] | None:
    import base64
    m = result.get("mesh")
    if not m:
        return None
    verts, tris = array("f"), array("I")
    verts.frombytes(base64.b64decode(m["vertices"]))
    tris.frombytes(base64.b64decode(m["triangles"]))
    return verts, tris


def check_choices(component_type: str, choices: dict[str, tuple[str, int, bool]]) -> None:
    """choices: direction key → (view name, turn, mirror); names "" = not needed. Raises ViewError."""
    named = [c[0] for c in choices.values() if c[0]]
    for name in named:
        if name not in vg.NAMES:
            raise ViewError(f"No view called {name!r} (one of {', '.join(vg.NAMES)}).")
    twice = sorted({n for n in named if named.count(n) > 1})
    if twice:
        raise ViewError("Each name once: " + ", ".join(vg.NAMES[n] for n in twice) + " is given twice.")
    missing = [vg.NAMES[n] for n in required(component_type) if n not in named]
    if missing:
        raise ViewError("Name the " + " and ".join(missing) + " view" + ("s" if len(missing) > 1 else "")
                        + (" — a connector needs both." if component_type == "connector" else "."))


def pictures(result: dict, choices: dict[str, tuple[str, int, bool]]) -> list[vg.Picture]:
    """The named pictures, turned and mirrored; the top view with its attach point."""
    raws = raw_views(result)
    source = str(result.get("file") or "")
    by_name = {c[0]: key for key, c in choices.items() if c[0]}
    cable_dir: vg.Vec3 | None = None
    if vg.CABLE_SIDE in by_name and by_name[vg.CABLE_SIDE] in raws:
        cable_dir = raws[by_name[vg.CABLE_SIDE]].look
    elif vg.PIN_SIDE in by_name and by_name[vg.PIN_SIDE] in raws:
        cable_dir = vg.neg(raws[by_name[vg.PIN_SIDE]].look)
    out = []
    for key, (name, turn, mirror) in choices.items():
        if not name or key not in raws:
            continue
        raw = raws[key]
        pic = vg.picture(raw, name, turn, mirror, source)
        if name == vg.TOP:
            pic.attach = vg.attach_point(pic, cable_dir, turn, mirror, raw)
        out.append(pic)
    return out


def import_step(component_id: int, result: dict, choices: dict[str, tuple[str, int, bool]]) -> list[str]:
    """
    Store a STEP worker result on a part, as named: its views and its 3D model
    replace what it had. Returns the stored view names. Raises ViewError.
    """
    if result.get("error"):
        raise ViewError(str(result["error"]))
    row = db.fetchone("SELECT component_type FROM components WHERE id = ?", (component_id,))
    if row is None:
        raise ViewError("No such component.")
    check_choices(row["component_type"], choices)
    pics = pictures(result, choices)
    db.execute("DELETE FROM component_views WHERE component_id = ?", (component_id,))
    for pic in pics:
        _insert_view(component_id, pic)
    mesh = mesh_arrays(result)
    if mesh is not None:
        size = result.get("size")
        _store_model(component_id, mesh[0], mesh[1], tuple(size) if size else None, str(result.get("file") or ""))
    else:
        db.execute("DELETE FROM component_models WHERE component_id = ?", (component_id,))
    db.commit()
    return [p.name for p in pics]


_WAY = {(1.0, 0.0): "right", (-1.0, 0.0): "left", (0.0, 1.0): "down", (0.0, -1.0): "up"}
_VECTOR = {v: k for k, v in _WAY.items()}
SEGMENT_PIN = "segment"


def view_as_drawing(stored: StoredView) -> dict:
    """A view for the editor (§163 part 2b): its lines as polylines; a top view's attach point as the pin "segment"."""
    shapes = [({"t": "line", "p": line} if len(line) == 4 else {"t": "polyline", "p": line})
              for line in stored.lines if len(line) >= 4]
    pins = []
    if stored.name == vg.TOP:
        x, y, dx, dy = stored.attach or (stored.w, stored.h / 2, 1.0, 0.0)
        pins.append({"name": SEGMENT_PIN, "x": x, "y": y, "dir": _WAY.get((float(dx), float(dy)), "right"),
                     "show": True})
    return {"shapes": shapes, "pins": pins, "spots": []}


def save_view_drawing(component_id: int, name: str, lines: vg.Lines,
                      segment: tuple[float, float, str] | None = None) -> None:
    """
    Store a view corrected in the editor: its lines (moved so the picture
    starts at (0, 0) again), its new size, and a top view's attach point
    (x, y, the way the segment leaves). Raises ViewError.
    """
    stored = view(component_id, name)
    if stored is None:
        raise ViewError("That view is no longer in the library.")
    lines = vg.cleaned(lines, 0.0)
    if not lines:
        raise ViewError("A view needs at least one line.")
    left, top, right, bottom = vg.bounds(lines)
    lines = vg.shifted(lines, -left, -top)
    attach = stored.attach
    if segment is not None:
        dx, dy = _VECTOR.get(segment[2], (1.0, 0.0))
        attach = (round(segment[0] - left, 3), round(segment[1] - top, 3), dx, dy)
    elif attach is not None:
        attach = (round(attach[0] - left, 3), round(attach[1] - top, 3), attach[2], attach[3])
    db.execute("UPDATE component_views SET lines = ?, width_mm = ?, height_mm = ?, attach_json = ? "
               "WHERE component_id = ? AND view = ?",
               (vg.encode(lines), round(right - left, 3), round(bottom - top, 3),
                json.dumps(list(attach)) if attach else None, component_id, name))
    db.commit()


def rename_view(component_id: int, old: str, new: str) -> None:
    if new not in vg.NAMES:
        raise ViewError(f"No view called {new!r}.")
    if old == new:
        return
    if view(component_id, new) is not None:
        raise ViewError(f"The part has a {vg.NAMES[new]} view already — delete or rename that first.")
    db.execute("UPDATE component_views SET view = ? WHERE component_id = ? AND view = ?", (new, component_id, old))
    db.commit()


def delete_view(component_id: int, name: str) -> None:
    db.execute("DELETE FROM component_views WHERE component_id = ? AND view = ?", (component_id, name))
    db.commit()


def delete_all(component_id: int) -> None:
    db.execute("DELETE FROM component_views WHERE component_id = ?", (component_id,))
    db.execute("DELETE FROM component_models WHERE component_id = ?", (component_id,))
    db.commit()


def copy_views(from_id: int, to_id: int) -> list[str]:
    """Another part's views and 3D model (the same housing under another part number), replacing these."""
    if from_id == to_id:
        raise ViewError("A part cannot copy its own views.")
    found = views(from_id)
    if not found:
        raise ViewError("That part has no views to copy.")
    db.execute("DELETE FROM component_views WHERE component_id = ?", (to_id,))
    db.execute("""
        INSERT INTO component_views (component_id, view, lines, width_mm, height_mm, look_json, up_json,
                                     attach_json, source)
        SELECT ?, view, lines, width_mm, height_mm, look_json, up_json, attach_json, source
        FROM component_views WHERE component_id = ?""", (to_id, from_id))
    db.execute("DELETE FROM component_models WHERE component_id = ?", (to_id,))
    db.execute("INSERT INTO component_models (component_id, vertices, triangles, size_json, source) "
               "SELECT ?, vertices, triangles, size_json, source FROM component_models WHERE component_id = ?",
               (to_id, from_id))
    db.commit()
    return [v.name for v in found]


# ── Portable form (Library → Export / Import Library) ───────────────────────

def to_portable(component_id: int) -> dict:
    """The part's views and model for a library file ({} when it has none)."""
    import base64
    out: dict = {}
    rows = db.fetchall("SELECT * FROM component_views WHERE component_id = ?", (component_id,))
    if rows:
        out["views"] = [{"view": r["view"], "lines": base64.b64encode(r["lines"]).decode(),
                         "width_mm": r["width_mm"], "height_mm": r["height_mm"], "look": _vec(r["look_json"]),
                         "up": _vec(r["up_json"]),
                         "attach": json.loads(r["attach_json"]) if r["attach_json"] else None,
                         "source": r["source"] or ""} for r in rows]
    m = db.fetchone("SELECT * FROM component_models WHERE component_id = ?", (component_id,))
    if m is not None:
        out["model"] = {"vertices": base64.b64encode(m["vertices"]).decode(),
                        "triangles": base64.b64encode(m["triangles"]).decode(),
                        "size": _vec(m["size_json"]), "source": m["source"] or ""}
    return out


def from_portable(component_id: int, entry: dict) -> None:
    """Store a library file's views and model on a part (replacing what it had, if the file has any)."""
    import base64
    if entry.get("views"):
        db.execute("DELETE FROM component_views WHERE component_id = ?", (component_id,))
        for v in entry["views"]:
            if v.get("view") not in vg.NAMES:
                continue
            db.execute(
                "INSERT INTO component_views (component_id, view, lines, width_mm, height_mm, look_json, up_json, "
                "attach_json, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (component_id, v["view"], base64.b64decode(v["lines"]), float(v["width_mm"]),
                 float(v["height_mm"]), json.dumps(v.get("look")) if v.get("look") else None,
                 json.dumps(v.get("up")) if v.get("up") else None,
                 json.dumps(v.get("attach")) if v.get("attach") else None, v.get("source") or ""))
    m = entry.get("model")
    if m:
        db.execute("DELETE FROM component_models WHERE component_id = ?", (component_id,))
        db.execute("INSERT INTO component_models (component_id, vertices, triangles, size_json, source) "
                   "VALUES (?, ?, ?, ?, ?)",
                   (component_id, base64.b64decode(m["vertices"]), base64.b64decode(m["triangles"]),
                    json.dumps(m.get("size")) if m.get("size") else None, m.get("source") or ""))


# ── Harness sheets ──────────────────────────────────────────────────────────

def node_component(node_id: int) -> int | None:
    r = db.fetchone("SELECT ci.component_id FROM harness_nodes n JOIN component_instances ci "
                    "ON ci.id = n.instance_id WHERE n.id = ?", (node_id,))
    return r["component_id"] if r else None


def flip(node_id: int) -> bool:
    r = db.fetchone("SELECT view_flip FROM harness_nodes WHERE id = ?", (node_id,))
    return bool(r and r["view_flip"])


def set_flip(node_id: int, value: bool) -> None:
    db.execute("UPDATE harness_nodes SET view_flip = ? WHERE id = ?", (1 if value else 0, node_id))
    db.commit()


def _item(r) -> ViewItemData:
    return ViewItemData(r["id"], r["sheet_id"], r["node_id"], r["view"], r["x_mm"], r["y_mm"], r["scale"])


def view_items(sheet_id: int) -> list[ViewItemData]:
    return [_item(r) for r in db.fetchall("SELECT * FROM harness_view_items WHERE sheet_id = ? ORDER BY id",
                                          (sheet_id,))]


def view_item(item_id: int) -> ViewItemData | None:
    r = db.fetchone("SELECT * FROM harness_view_items WHERE id = ?", (item_id,))
    return _item(r) if r else None


def view_item_for(node_id: int, name: str) -> ViewItemData | None:
    r = db.fetchone("SELECT * FROM harness_view_items WHERE node_id = ? AND view = ?", (node_id, name))
    return _item(r) if r else None


def place_view_item(node_id: int, name: str, x: float, y: float) -> ViewItemData:
    """Show a connector's pin side (or cable side) view beside its node — once per view. Raises ViewError."""
    node = db.fetchone("SELECT sheet_id, node_type, instance_id FROM harness_nodes WHERE id = ?", (node_id,))
    if node is None or node["node_type"] != "connector":
        raise ViewError("Only a connector shows its other views on a harness sheet.")
    if name not in SHOWN_ON_SHEET:
        raise ViewError("A connector shows its pin side or cable side view beside it.")
    comp = node_component(node_id)
    if view(comp, name) is None:
        raise ViewError(f"The connector has no {vg.NAMES[name]} view — import its STEP model in the library.")
    if view_item_for(node_id, name) is not None:
        raise ViewError(f"Its {vg.NAMES[name].lower()} view is shown already.")
    new_id = db.lastrowid("INSERT INTO harness_view_items (sheet_id, node_id, view, x_mm, y_mm, scale) "
                          "VALUES (?, ?, ?, ?, ?, 1.0)", (node["sheet_id"], node_id, name, x, y))
    found = view_item(new_id)
    assert found is not None
    return found


def move_view_item(item_id: int, x: float, y: float) -> None:
    db.execute("UPDATE harness_view_items SET x_mm = ?, y_mm = ? WHERE id = ?", (x, y, item_id))
    db.commit()


def set_view_item_scale(item_id: int, scale: float) -> None:
    if not SCALE_MIN <= scale <= SCALE_MAX:
        raise ViewError(f"A view is shown at {SCALE_MIN * 100:g} – {SCALE_MAX * 100:g} %.")
    db.execute("UPDATE harness_view_items SET scale = ? WHERE id = ?", (scale, item_id))
    db.commit()


def delete_view_item(item_id: int) -> None:
    db.execute("DELETE FROM harness_view_items WHERE id = ?", (item_id,))
    db.commit()


def view_items_of_instance(instance_id: int) -> list[tuple[ViewItemData, str]]:
    """The views an item shows on harness sheets, each with its harness's name (Device Tree rows)."""
    rows = db.fetchall("""
        SELECT v.*, h.name AS harness FROM harness_view_items v
        JOIN harness_nodes n ON n.id = v.node_id
        JOIN harnesses h ON h.id = n.harness_id
        WHERE n.instance_id = ? ORDER BY v.id""", (instance_id,))
    return [(_item(r), r["harness"] or "") for r in rows]
