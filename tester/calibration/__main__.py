"""`python -m tester.calibration` — pozri `tester.calibration.cli` (pracovné funkcie sú tam, aby ich procesy
`multiprocessing` so `spawn` importovali z bežného modulu, nie z `__main__`)."""

from .cli import main

raise SystemExit(main())
