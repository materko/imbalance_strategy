"""Druhy kresieb Naked POC & MSS — zóna POC, štítok vstupu a čiara MSS."""

from __future__ import annotations

from tradebot.core.drawing import DrawKind

NP_POC = DrawKind.register("np_poc", "NP_POC")
NP_ENTRY = DrawKind.register("np_entry", "NP_ENTRY")
NP_MSS = DrawKind.register("np_mss", "NP_MSS")
