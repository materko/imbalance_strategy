"""Druhy kresieb AOS 003/004 (EMA a VWAP Trend Pro) — spoločné, VWAP ich importuje odtiaľto."""

from __future__ import annotations

from tradebot.core.drawing import DrawKind

AOS_LINE = DrawKind.register("aos_line", "AOS_LINE")
AOS_ENTRY = DrawKind.register("aos_entry", "AOS_ENTRY")
