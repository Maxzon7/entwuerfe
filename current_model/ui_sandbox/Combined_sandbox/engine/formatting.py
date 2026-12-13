"""
Backward-compatibility shim for `engine/formatting.py` -> `domain/formatting.py`.

# [ROLLBACK NOTE]
# To revert numeric and currency displays back to Anglo-American formatting,
# set `USE_EU_NUMBER_FORMAT: bool = False` in `domain/formatting.py`.
"""

import sys as _sys
from ..domain import formatting as _domain_formatting  # noqa: F401

_sys.modules[__name__] = _domain_formatting
