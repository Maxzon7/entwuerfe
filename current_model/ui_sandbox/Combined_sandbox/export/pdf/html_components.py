"""
HTML components, DRACBV brand asset loaders, and CSS loader for A4 PDF reports
(`ui_sandbox/Combined_sandbox/export/pdf/html_components.py`).
"""

import base64
from functools import lru_cache
import html
import os
from typing import Dict, Optional, Sequence


_HERE = os.path.dirname(os.path.abspath(__file__))
_ASSETS_DIR = os.path.abspath(os.path.join(_HERE, "..", "..", "assets"))
_CSS_PATH = os.path.join(_HERE, "print_styles.css")

DRACBV_GREEN = "#7a9f48"
DRACBV_GREEN_DARK = "#5d7c34"
DRACBV_GREEN_SOFT = "#f2f7ec"


def esc(value: object) -> str:
    """Safely HTML-escapes any arbitrary value for WeasyPrint rendering."""
    return html.escape("" if value is None else str(value), quote=True)


@lru_cache(maxsize=4)
def _load_asset_data_uri(filename: str, mime: str) -> str:
    """Reads a static brand asset from `assets/` and returns a base64 data URI."""
    path = os.path.join(_ASSETS_DIR, filename)
    if not os.path.isfile(path):
        return ""
    with open(path, "rb") as fh:
        b64 = base64.b64encode(fh.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def get_dracbv_brand_assets() -> Dict[str, str]:
    """Returns cached base64 data URIs for DRACBV letterhead assets."""
    return {
        "letterhead_bg": _load_asset_data_uri("dracbv_letterhead_bg.png", "image/png"),
        "watermark": _load_asset_data_uri("dracbv_watermark.png", "image/png"),
        "map_accent": _load_asset_data_uri("dracbv_map_accent.jpg", "image/jpeg"),
    }


def build_print_stylesheet() -> str:
    """Constructs the A4 Print CSS incorporating the DRACBV stationery design."""
    assets = get_dracbv_brand_assets()
    bg_uri = assets["letterhead_bg"]
    bg_rule = f'background-image: url("{bg_uri}");' if bg_uri else ""
    terms_line_1 = (
        "Op alle rechtsverhoudingen tussen DRACBV en haar cli\\00ebnten zijn uitsluitend "
        "de algemene voorwaarden van DRACBV van toepassing."
    )
    terms_line_2 = (
        "Deze algemene voorwaarden zijn te downloaden via onze website: "
        "www.dracbv.nl. Op verzoek worden deze kosteloos toegezonden."
    )

    with open(_CSS_PATH, "r", encoding="utf-8") as fh:
        css_template = fh.read()

    return (
        css_template
        .replace("__BG_RULE__", bg_rule)
        .replace("__TERMS_LINE_1__", terms_line_1)
        .replace("__TERMS_LINE_2__", terms_line_2)
        .replace("__DRACBV_GREEN_DARK__", DRACBV_GREEN_DARK)
        .replace("__DRACBV_GREEN_SOFT__", DRACBV_GREEN_SOFT)
        .replace("__DRACBV_GREEN__", DRACBV_GREEN)
    )


def render_kpi_grid(cards: Sequence[Dict[str, str]]) -> str:
    """Renders a horizontal flex row of KPI cards."""
    parts = ['<div class="kpi-grid">']
    for c in cards:
        tone = esc(c.get("tone", "default"))
        parts.append(
            f'<div class="kpi-card {tone}">'
            f'<div class="kpi-label">{esc(c.get("title", ""))}</div>'
            f'<div class="kpi-value">{esc(c.get("value", ""))}</div>'
            f'<div class="kpi-sub">{esc(c.get("subtext", ""))}</div>'
            f"</div>"
        )
    parts.append("</div>")
    return "".join(parts)


def render_data_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    numeric_cols: Optional[Sequence[int]] = None,
    summary_last_row: bool = False,
) -> str:
    """Renders a clean WeasyPrint table with repeating thead headers."""
    num_set = set(numeric_cols or ())
    parts = ['<table class="data-table"><thead><tr>']
    for idx, h in enumerate(headers):
        cls = ' class="num"' if idx in num_set else ""
        parts.append(f"<th{cls}>{esc(h)}</th>")
    parts.append("</tr></thead><tbody>")
    last_idx = len(rows) - 1
    for r_idx, row in enumerate(rows):
        row_cls = ' class="summary-row"' if (summary_last_row and r_idx == last_idx) else ""
        parts.append(f"<tr{row_cls}>")
        for c_idx, val in enumerate(row):
            cls = ' class="num"' if c_idx in num_set else ""
            parts.append(f"<td{cls}>{esc(val)}</td>")
        parts.append("</tr>")
    parts.append("</tbody></table>")
    return "".join(parts)


def wrap_html_document(title: str, body_html: str) -> str:
    """Wraps HTML sections in a complete A4 HTML document with DRACBV watermarks."""
    assets = get_dracbv_brand_assets()
    wm_html = (
        f'<img class="watermark-layer" src="{assets["watermark"]}" alt="DRACBV Watermark">'
        if assets["watermark"]
        else ""
    )
    map_html = (
        f'<img class="map-accent-layer" src="{assets["map_accent"]}" alt="Background Accent">'
        if assets["map_accent"]
        else ""
    )
    return (
        "<!DOCTYPE html>"
        '<html lang="en">'
        "<head>"
        '<meta charset="utf-8">'
        f"<title>{esc(title)}</title>"
        f"<style>{build_print_stylesheet()}</style>"
        "</head>"
        "<body>"
        f"{wm_html}"
        f"{map_html}"
        f"{body_html}"
        "</body>"
        "</html>"
    )
