# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — what every edit operation shares (design log §152, §155):
the refusal, a change's line for the Changes panel, and what a change set
may do to the library. Kept apart so operations.py and library_operations.py
can import it in either order.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class OperationRefused(Exception):
    """The change is not made; the message says why (and how to say yes, where it asks)."""


@dataclass
class Change:
    kind: str           # "add" | "change" | "remove"
    text: str
    show: list[str] = field(default_factory=list)   # what double-clicking its line shows (§153)
    # A picture beside its line in the Changes panel (§163): ("symbol", its name) or
    # ("views", the part's name) — drawn from the library when the panel shows it.
    picture: tuple[str, str] | None = None


@dataclass
class LibraryPolicy:
    """
    What a change set may do to the library (§155; Tools → Connect Claude
    Code…): add new components, change existing ones — and what it created
    itself, which counts as added for the rest of the set. The window sets
    it for each change set; outside one everything is allowed.
    """
    add: bool = True
    change: bool = True
    created_components: set[int] = field(default_factory=set)
    created_groups: set[int] = field(default_factory=set)

    def start(self, add: bool, change: bool) -> None:
        self.add, self.change = add, change
        self.created_components, self.created_groups = set(), set()

    def end(self) -> None:
        self.start(True, True)


LIBRARY = LibraryPolicy()
