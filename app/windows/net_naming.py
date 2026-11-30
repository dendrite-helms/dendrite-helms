# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Dendrite HELMS — naming a net by hand (Wire Properties, typing into a net
label). Same name = same net, on any sheet, but joining is never silent: a
name another net already has asks first (design log §126).
"""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget

from app.database import net_queries as nq


def rename_net_asking(parent: QWidget | None, net_id: int, name: str, title: str) -> bool:
    """
    Rename the net on every sheet (rename_net). When another net already has
    the name, ask "GND already exists (sheets 2 and 5) — connect this wire to
    GND?": Yes joins them into one net, No changes nothing. Returns whether
    the net was renamed (or joined).
    """
    try:
        nq.rename_net(net_id, name)
    except nq.NetNameTaken as taken:
        answer = QMessageBox.question(
            parent, title, f"{taken.name} already exists ({taken.where}) — "
                           f"connect this wire to {taken.name}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return False
        nq.rename_net(net_id, name, join=True)
    except ValueError as exc:
        QMessageBox.warning(parent, title, str(exc))
        return False
    return True
