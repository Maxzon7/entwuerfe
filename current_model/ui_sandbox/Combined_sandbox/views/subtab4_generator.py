"""
Backward-compatibility shim for `views/subtab4_generator.py`.
Canonical generator tab UI now lives in `ui_sandbox/Combined_sandbox/ui/tabs/generator/`.
"""

from ..ui.tabs.generator import (
    GENERATOR_MODEL_PRESETS,
    _render_generator_reference_fragment,
    render_subtab4_generator,
)

__all__ = [
    "GENERATOR_MODEL_PRESETS",
    "_render_generator_reference_fragment",
    "render_subtab4_generator",
]
