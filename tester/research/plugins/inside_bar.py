"""Ukážkový plugin: vlastný operátor `inside_bar` bez zmeny jadra výskumu.

- Operátor vráti 1, keď high a low baru ležia vnútri predošlého baru, inak 0.
- Prvý bar nemá predošlý bar, preto vráti NaN.
- Použitie v hypotéze: `{"op": "custom", "name": "inside_bar", "params": {}}`.
"""

import numpy as np

from tester.research.hypothesis import custom


@custom("inside_bar")
def inside_bar(fr, history=1):
    b = fr.bars
    ph, pl = b["high"].shift(1), b["low"].shift(1)
    out = ((b["high"] <= ph) & (b["low"] >= pl)).astype(float)
    return np.where(ph.isna(), np.nan, out)
