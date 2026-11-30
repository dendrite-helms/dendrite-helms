# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — revision numbering patterns (Phase 11b, design log §160).

A project's scheme is a list of **stages**, used in order; each stage makes
its revisions from a **pattern** — text with counters in it — or from a
list typed by hand:

    {L}        A, B, C …  without I O Q S X Z (ASME Y14.35), then AA, AB …
    {LL}       A, B, C … Z, then AA …
    {N}        1, 2, 3 …        {NN} 01, 02 …        {NNN} 001 …
    P{N}       P1, P2 …         Rev {NN}  →  Rev 01 …
    {L}.{N}    A.1, A.2 … — two counters: a minor change steps the last one,
               a major change steps the first and starts the last again

The default scheme is one stage, "{L}". A sheet's place in the scheme is
its stage and its counters, kept with each release. No database, no Qt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

LETTERS_SAFE = "ABCDEFGHJKLMNPRTUVWY"            # without I O Q S X Z
LETTERS_ALL = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_TOKEN = re.compile(r"\{(LL|L|N+)\}")
MAX_REVISION_LENGTH = 16


class SchemeError(ValueError):
    """A pattern or scheme that cannot be used; the message says why, in the UI's words."""


@dataclass
class Stage:
    name: str = "Revisions"
    pattern: str = "{L}"
    starts: list[int] = field(default_factory=list)     # each counter's first value (1 = A / 1); missing = 1
    values: list[str] = field(default_factory=list)     # a list typed by hand, used instead of the pattern

    @property
    def is_list(self) -> bool:
        return bool(self.values)

    def counters(self) -> list[str]:
        """The pattern's counters, in order: "L", "LL", "N", "NN" …"""
        return [] if self.is_list else _TOKEN.findall(self.pattern)

    def start(self, i: int) -> int:
        return self.starts[i] if i < len(self.starts) else 1


@dataclass
class Scheme:
    stages: list[Stage] = field(default_factory=lambda: [Stage()])

    def to_dict(self) -> dict:
        return {"stages": [{"name": s.name, "pattern": s.pattern, "starts": list(s.starts),
                            "values": list(s.values)} for s in self.stages]}

    @staticmethod
    def from_dict(data) -> "Scheme":
        try:
            stages = [Stage(str(s.get("name") or "Revisions"), str(s.get("pattern") or ""),
                            [int(v) for v in (s.get("starts") or [])], [str(v) for v in (s.get("values") or [])])
                      for s in data["stages"]]
        except (KeyError, TypeError, ValueError, AttributeError):
            return Scheme()
        scheme = Scheme(stages or [Stage()])
        try:
            check(scheme)
        except SchemeError:
            return Scheme()
        return scheme


DEFAULT = Scheme()


# ── One counter ─────────────────────────────────────────────────────────────

def _letters(value: int, alphabet: str) -> str:
    """1 → A … 20 → Y, 21 → AA (a count with no zero, like spreadsheet columns)."""
    out = ""
    n = len(alphabet)
    while value > 0:
        value, rem = divmod(value - 1, n)
        out = alphabet[rem] + out
    return out


def _letters_value(text: str, alphabet: str) -> int | None:
    value = 0
    for ch in text:
        if ch not in alphabet:
            return None
        value = value * len(alphabet) + alphabet.index(ch) + 1
    return value or None


def _show(kind: str, value: int) -> str:
    if kind == "L":
        return _letters(value, LETTERS_SAFE)
    if kind == "LL":
        return _letters(value, LETTERS_ALL)
    return str(value).zfill(len(kind))            # N, NN, NNN: at least that many digits


def _minimum(kind: str) -> int:
    return 0 if kind.startswith("N") else 1


# ── A stage ─────────────────────────────────────────────────────────────────

def check_stage(stage: Stage) -> None:
    if not stage.name.strip():
        raise SchemeError("A stage needs a name.")
    if stage.is_list:
        cleaned = [v.strip() for v in stage.values]
        if any(not v for v in cleaned):
            raise SchemeError(f"{stage.name}: the list has an empty entry.")
        if len(set(cleaned)) != len(cleaned):
            raise SchemeError(f"{stage.name}: the list has an entry twice.")
        if any(len(v) > MAX_REVISION_LENGTH for v in cleaned):
            raise SchemeError(f"{stage.name}: an entry can be at most {MAX_REVISION_LENGTH} characters long.")
        return
    kinds = stage.counters()
    if not kinds:
        raise SchemeError(f"{stage.name}: the pattern needs a counter — {{L}}, {{LL}}, {{N}}, {{NN}} or {{NNN}} — "
                          "e.g. P{N} or {L}.{N}.")
    if len(kinds) > 3:
        raise SchemeError(f"{stage.name}: at most three counters in a pattern.")
    rest = _TOKEN.sub("", stage.pattern)
    if "{" in rest or "}" in rest:
        raise SchemeError(f"{stage.name}: only {{L}}, {{LL}}, {{N}}, {{NN}} and {{NNN}} can stand in braces.")
    for i, kind in enumerate(kinds):
        if stage.start(i) < _minimum(kind):
            raise SchemeError(f"{stage.name}: counter {i + 1} cannot start below {_minimum(kind)}"
                              f"{'' if kind.startswith('N') else ' (A)'}.")
    if len(render(stage, first(stage))) > MAX_REVISION_LENGTH:
        raise SchemeError(f"{stage.name}: a revision can be at most {MAX_REVISION_LENGTH} characters long.")


def check(scheme: Scheme) -> None:
    if not scheme.stages:
        raise SchemeError("A numbering scheme needs at least one stage.")
    names = [s.name.strip().lower() for s in scheme.stages]
    if len(set(names)) != len(names):
        raise SchemeError("Two stages have the same name.")
    for stage in scheme.stages:
        check_stage(stage)


def first(stage: Stage) -> list[int]:
    """The counters of a stage's first revision."""
    if stage.is_list:
        return [1]
    return [stage.start(i) for i in range(len(stage.counters()))]


def render(stage: Stage, counters: list[int]) -> str:
    """The revision a stage makes from these counters."""
    if stage.is_list:
        index = counters[0] if counters else 1
        if not 1 <= index <= len(stage.values):
            raise SchemeError(f"The list of {stage.name} has run out after {stage.values[-1]} — "
                              "add to it in Revision Settings, or type the revision.")
        return stage.values[index - 1].strip()
    values = iter(list(counters) + first(stage)[len(counters):])
    return _TOKEN.sub(lambda m: _show(m.group(1), next(values)), stage.pattern)


def step(stage: Stage, counters: list[int], level: int | None = None) -> list[int]:
    """
    The counters after these: counter `level` goes up by one and the ones
    after it start again (level None: the last counter — a minor change;
    0: the first — a major change).
    """
    if stage.is_list:
        return [(counters[0] if counters else 0) + 1]
    n = len(stage.counters())
    now = (list(counters) + first(stage)[len(counters):])[:n]
    level = n - 1 if level is None else max(0, min(level, n - 1))
    return now[:level] + [now[level] + 1] + [stage.start(i) for i in range(level + 1, n)]


def levels(stage: Stage) -> list[str]:
    """What a release can step, by name: one counter → [""], two → ["Major change", "Minor change"]."""
    n = 1 if stage.is_list else len(stage.counters())
    return {1: [""], 2: ["Major change", "Minor change"],
            3: ["Major change", "Middle change", "Minor change"]}.get(n, [""])


def match(stage: Stage, text: str) -> list[int] | None:
    """The counters that make this revision in this stage — to carry on from a revision typed by hand."""
    text = text.strip()
    if stage.is_list:
        cleaned = [v.strip() for v in stage.values]
        return [cleaned.index(text) + 1] if text in cleaned else None
    kinds = stage.counters()
    parts = _TOKEN.split(stage.pattern)            # literal, kind, literal, kind … literal
    regex = ""
    for i, part in enumerate(parts):
        if i % 2 == 0:
            regex += re.escape(part)
        elif part == "L":
            regex += f"([{LETTERS_SAFE}]+)"
        elif part == "LL":
            regex += "([A-Z]+)"
        else:
            regex += r"(\d+)"
    found = re.fullmatch(regex, text)
    if found is None:
        return None
    out: list[int] = []
    for kind, raw in zip(kinds, found.groups()):
        if kind == "L":
            value = _letters_value(raw, LETTERS_SAFE)
        elif kind == "LL":
            value = _letters_value(raw, LETTERS_ALL)
        else:
            value = int(raw)
        if value is None:
            return None
        out.append(value)
    return out if render(stage, out) == text else None


def preview(stage: Stage, count: int = 25) -> list[str]:
    """The first revisions a stage makes (a minor change each time)."""
    out: list[str] = []
    counters = first(stage)
    for _ in range(count):
        try:
            out.append(render(stage, counters))
        except SchemeError:
            break
        counters = step(stage, counters)
    return out


def parse_list(text: str) -> list[str]:
    """A list typed with commas or on separate lines."""
    return [v.strip() for v in re.split(r"[,\n;]+", text) if v.strip()]
