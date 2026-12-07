"""Druhy kresieb EMA 8 / 21 CROSS 1.0."""

from __future__ import annotations

from tradebot.core.drawing import DrawKind

EMA821_LINE = DrawKind.register("ema821_line", "EMA821_LINE")
EMA821_ENTRY = DrawKind.register("ema821_entry", "EMA821_ENTRY")
