"""
Minimalist 300-DPI PNG diagram generator for the DRACBV internship report
(`docs/report_graphics/`).

Generates clean technical architecture and data-structure diagrams styled
for implementation plans and academic/technical documentation.
"""

from __future__ import annotations

import os
from typing import Iterable, List, Optional, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUTPUT_DIR = os.path.join(REPO_ROOT, "docs", "report_graphics")

# Minimalist palette (white canvas, slate neutrals, subtle DRACBV green accent)
BG_COLOR = "#FFFFFF"
TEXT_PRIMARY = "#0F172A"
TEXT_SECONDARY = "#334155"
TEXT_MUTED = "#64748B"
BORDER_NEUTRAL = "#CBD5E1"
BORDER_STRONG = "#64748B"
BORDER_ACCENT = "#7A9F48"
FILL_NEUTRAL = "#F8FAFC"
FILL_SUBTLE = "#F1F5F9"
FILL_ACCENT = "#F2F7EB"
ARROW_COLOR = "#64748B"


def _configure_matplotlib() -> None:
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = ["Segoe UI", "DejaVu Sans", "Arial"]
    plt.rcParams["axes.unicode_minus"] = False


def _draw_box(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    lines: Optional[Iterable[str]] = None,
    *,
    fill: str = FILL_NEUTRAL,
    border: str = BORDER_NEUTRAL,
    lw: float = 1.2,
    radius: float = 0.012,
    title_size: float = 10.0,
    body_size: float = 8.4,
    title_color: str = TEXT_PRIMARY,
    body_color: str = TEXT_SECONDARY,
    align: str = "left",
    badge: Optional[str] = None,
) -> Tuple[float, float, float, float]:
    """Draws a rounded minimalist card and returns `(x, y, w, h)`."""
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.0,rounding_size={radius}",
        facecolor=fill,
        edgecolor=border,
        linewidth=lw,
        zorder=2,
    )
    ax.add_patch(patch)

    text_lines = list(lines or [])
    pad_x = 0.016
    if align == "center":
        tx = x + w / 2.0
        ha = "center"
    else:
        tx = x + pad_x
        ha = "left"

    if not text_lines:
        ax.text(
            tx,
            y + h / 2.0,
            title,
            ha=ha,
            va="center",
            fontsize=title_size,
            fontweight="bold",
            color=title_color,
            zorder=3,
        )
    else:
        top_y = y + h - 0.022
        ax.text(
            tx,
            top_y,
            title,
            ha=ha,
            va="top",
            fontsize=title_size,
            fontweight="bold",
            color=title_color,
            zorder=3,
        )
        body_text = "\n".join(text_lines)
        ax.text(
            tx,
            top_y - 0.030,
            body_text,
            ha=ha,
            va="top",
            fontsize=body_size,
            color=body_color,
            linespacing=1.35,
            zorder=3,
        )

    if badge:
        ax.text(
            x + w - 0.014,
            y + h - 0.018,
            badge,
            ha="right",
            va="top",
            fontsize=7.4,
            fontweight="bold",
            color=BORDER_ACCENT if border == BORDER_ACCENT else TEXT_MUTED,
            zorder=3,
        )

    return (x, y, w, h)


def _draw_arrow(
    ax: plt.Axes,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    label: Optional[str] = None,
    label_offset: Tuple[float, float] = (0.0, 0.0),
    color: str = ARROW_COLOR,
    ls: str = "-",
    lw: float = 1.2,
    rad: float = 0.0,
) -> None:
    """Draws a crisp connector arrow with an optional centered label."""
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops={
            "arrowstyle": "-|>",
            "color": color,
            "linewidth": lw,
            "linestyle": ls,
            "mutation_scale": 11,
            "shrinkA": 0,
            "shrinkB": 0,
            "connectionstyle": f"arc3,rad={rad}",
        },
        zorder=4,
    )
    if label:
        mx = (x1 + x2) / 2.0 + label_offset[0]
        my = (y1 + y2) / 2.0 + label_offset[1]
        ax.text(
            mx,
            my,
            label,
            ha="center",
            va="center",
            fontsize=7.6,
            color=TEXT_MUTED,
            bbox={
                "boxstyle": "round,pad=0.18",
                "facecolor": BG_COLOR,
                "edgecolor": "none",
            },
            zorder=5,
        )


def _new_canvas(
    width: float,
    height: float,
    title: str,
    subtitle: str,
) -> Tuple[plt.Figure, plt.Axes]:
    fig, ax = plt.subplots(figsize=(width, height), dpi=300)
    fig.patch.set_facecolor(BG_COLOR)
    ax.set_facecolor(BG_COLOR)
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.axis("off")

    ax.text(
        0.03,
        0.962,
        title,
        ha="left",
        va="top",
        fontsize=14.0,
        fontweight="bold",
        color=TEXT_PRIMARY,
    )
    ax.text(
        0.03,
        0.928,
        subtitle,
        ha="left",
        va="top",
        fontsize=9.3,
        color=TEXT_MUTED,
    )
    ax.plot([0.03, 0.97], [0.903, 0.903], color=BORDER_NEUTRAL, linewidth=0.9)
    return fig, ax


def generate_chapter2_architecture_diagram(output_path: str) -> str:
    """Generates simplified minimalist `kapitel_2_2_systemarchitektur.png`."""
    fig, ax = _new_canvas(
        12.5,
        7.4,
        "Systemarchitektur (Combined Sandbox)",
        "Klare Trennung von Oberfläche, Szenario-Speicherung, Rechenlogik und Datenmodellen",
    )

    # Left column: 5 clean layers
    _draw_box(
        ax,
        0.16,
        0.79,
        0.38,
        0.08,
        "app.py  (Einstiegspunkt)",
        ["Start-Konfiguration und 3-Level-Steuerung"],
        fill=FILL_SUBTLE,
        border=BORDER_STRONG,
        align="center",
        lw=1.3,
        title_size=10.5,
        body_size=8.8,
    )

    _draw_box(
        ax,
        0.03,
        0.59,
        0.20,
        0.13,
        "ui/",
        ["3-Level-Oberfläche", "& 7 Sub-Tabs"],
        fill=FILL_NEUTRAL,
        border=BORDER_NEUTRAL,
        title_size=10.5,
        body_size=8.8,
    )
    _draw_box(
        ax,
        0.255,
        0.59,
        0.18,
        0.13,
        "state/",
        ["Session-Status", "& Caching"],
        fill=FILL_NEUTRAL,
        border=BORDER_NEUTRAL,
        title_size=10.5,
        body_size=8.8,
    )
    _draw_box(
        ax,
        0.46,
        0.59,
        0.20,
        0.13,
        "charts/ & export/",
        ["Plotly-Diagramme,", "Excel & PDF-Bericht"],
        fill=FILL_NEUTRAL,
        border=BORDER_NEUTRAL,
        title_size=10.5,
        body_size=8.8,
    )

    _draw_box(
        ax,
        0.03,
        0.415,
        0.63,
        0.11,
        "scenarios/  (Speicherung & Vergleich)",
        [".dracscen-Dateien (Laden/Speichern) und Szenarienvergleich (A vs. B)"],
        fill=FILL_NEUTRAL,
        border=BORDER_NEUTRAL,
        badge="ohne UI",
        title_size=10.5,
        body_size=8.8,
    )

    _draw_box(
        ax,
        0.03,
        0.23,
        0.63,
        0.125,
        "simulation/  (Rechenkern)",
        [
            "Lastprofil-Repair, PV-Ertrag, BESS- & Generator-Sizing,",
            "15-Minuten-Dispatch (Regeln 1-3) und 4-Säulen-Finanzrechnung",
        ],
        fill=FILL_ACCENT,
        border=BORDER_ACCENT,
        lw=1.4,
        badge="ohne Streamlit",
        title_size=10.5,
        body_size=8.8,
    )

    _draw_box(
        ax,
        0.03,
        0.055,
        0.63,
        0.11,
        "domain/  (Datenmodelle & Presets)",
        ["Konstanten, Netzbetreiber-/Technik-Presets und zentrale Datenklassen"],
        fill=FILL_ACCENT,
        border=BORDER_ACCENT,
        lw=1.4,
        badge="Reine Domäne",
        title_size=10.5,
        body_size=8.8,
    )

    # Crisp orthogonal arrows
    _draw_arrow(ax, 0.24, 0.79, 0.13, 0.72)
    _draw_arrow(ax, 0.345, 0.79, 0.345, 0.72)
    _draw_arrow(ax, 0.45, 0.79, 0.56, 0.72)

    _draw_arrow(ax, 0.23, 0.655, 0.255, 0.655)
    _draw_arrow(ax, 0.13, 0.59, 0.13, 0.525)
    _draw_arrow(ax, 0.56, 0.59, 0.56, 0.525)

    _draw_arrow(ax, 0.345, 0.415, 0.345, 0.355)
    _draw_arrow(ax, 0.345, 0.23, 0.345, 0.165)

    # Right column: 3-Level UI & Key Principles
    _draw_box(
        ax,
        0.70,
        0.415,
        0.27,
        0.455,
        "3-Level-Bedienkonzept",
        [
            "Level 1: Übersicht & Schalter",
            "  Grid Limit (kW) & Modul-Toggles",
            "",
            "Level 2: 7 Sub-Tabs",
            "  1. Consumption  |  2. Solar",
            "  3. Battery      |  4. Generator",
            "  5. System Mix   |  6. Financials",
            "  7. Scenario Comparison",
            "",
            "Level 3: Master Output",
            "  Dispatch-Chart, Regeln & Export",
        ],
        fill=FILL_SUBTLE,
        border=BORDER_NEUTRAL,
        title_size=10.5,
        body_size=8.7,
    )

    _draw_box(
        ax,
        0.70,
        0.055,
        0.27,
        0.30,
        "Architekturprinzipien",
        [
            "• Einweg-Abhängigkeit:",
            "  UI -> Szenarien -> Simulation -> Domain",
            "",
            "• Rechenkern komplett ohne UI:",
            "  automatisch per Test geprüft",
            "",
            "• Kompakte Module:",
            "  überschaubare Einzeldateien",
        ],
        fill=FILL_NEUTRAL,
        border=BORDER_ACCENT,
        lw=1.3,
        title_size=10.5,
        body_size=8.7,
    )

    _draw_arrow(ax, 0.66, 0.655, 0.70, 0.655, ls="--", lw=1.0)

    fig.savefig(output_path, dpi=300, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return output_path


def generate_chapter2_data_structure_diagram(output_path: str) -> str:
    """Generates simplified minimalist `kapitel_2_2_datenstruktur.png`."""
    fig, ax = _new_canvas(
        12.5,
        7.4,
        "Datenstruktur der Simulation",
        "Vom 15-Minuten-Lastprofil über Konfigurationsmodelle zum Simulationsergebnis und Export",
    )

    # Row 1: 3 concise input boxes
    _draw_box(
        ax,
        0.03,
        0.60,
        0.28,
        0.25,
        "Lastprofil  (LoadSeries2025)",
        [
            "• 15-Minuten-Zeitreihe (35.040 Werte)",
            "• Leistung in kW",
            "• Lücken- & Herkunftsmarkierung",
            "  (gemessen vs. repariert/erweitert)",
        ],
        fill=FILL_NEUTRAL,
        border=BORDER_STRONG,
        lw=1.3,
        title_size=10.5,
        body_size=8.8,
    )

    _draw_box(
        ax,
        0.345,
        0.585,
        0.31,
        0.265,
        "SystemConfig",
        [
            "• .grid: Netzanschluss & Grid Limit",
            "• .solar: kWp, Standort & Wetter",
            "• .battery: kWh, kW, Wirkungsgrad, SoC",
            "• .generator: Leistung & Kraftstoff",
            "+ Interaktionsregeln (Regeln 1-3)",
        ],
        fill=FILL_ACCENT,
        border=BORDER_ACCENT,
        lw=1.4,
        badge="4 Sub-Modelle",
        title_size=10.5,
        body_size=8.8,
    )

    _draw_box(
        ax,
        0.69,
        0.585,
        0.28,
        0.265,
        "FinancialConfig",
        [
            "• .market: 4-Säulen- / Einzel-Tarif",
            "• .tariffs: DSO, Lieferant, Messung, Steuer",
            "• .hardware: CAPEX & OPEX",
            "• .lifecycle: 5-30 Jahre, Repowering,",
            "  Inflation & Diskontsatz",
        ],
        fill=FILL_ACCENT,
        border=BORDER_ACCENT,
        lw=1.4,
        badge="4 Sub-Modelle",
        title_size=10.5,
        body_size=8.8,
    )

    # Row 2: Processing bar
    _draw_box(
        ax,
        0.26,
        0.39,
        0.48,
        0.095,
        "Simulations- & Finanzpipeline  (simulation/)",
        ["15-Minuten-Energiefluss  ->  4-Säulen-Stromrechnung & Investitionsrechnung"],
        fill=FILL_SUBTLE,
        border=BORDER_STRONG,
        align="center",
        lw=1.3,
        title_size=10.5,
        body_size=8.8,
    )

    # Row 3: Output & Persistence
    _draw_box(
        ax,
        0.03,
        0.065,
        0.50,
        0.245,
        "SimulationResult",
        [
            "• .timeseries: 15-Minuten-Leistungsflüsse & SoC-Verlauf",
            "• Technische KPIs: Spitzenlast, Überlast, Autarkie",
            "• .financials: 4-Säulen-Kosten, Cashflow (5-30 Jahre),",
            "  TCO, NPV, IRR und Amortisationszeit (Payback)",
        ],
        fill=FILL_NEUTRAL,
        border=BORDER_ACCENT,
        lw=1.4,
        badge="2 Sub-Modelle",
        title_size=10.5,
        body_size=8.8,
    )

    _draw_box(
        ax,
        0.60,
        0.065,
        0.37,
        0.245,
        "Speicherung & Vergleich  (scenarios/)",
        [
            "• Szenario A / B Snapshots (Parallelvergleich)",
            "• .dracscen-Paket (komprimiertes ZIP-Archiv):",
            "  Konfigurationen (v1/v2), Zeitreihen & Charts",
            "• Export: Excel-Prüfdatei & DRACBV-PDF-Bericht",
        ],
        fill=FILL_NEUTRAL,
        border=BORDER_STRONG,
        lw=1.3,
        title_size=10.5,
        body_size=8.8,
    )

    # Crisp arrows
    _draw_arrow(ax, 0.17, 0.60, 0.26, 0.44, label="Lastgang")
    _draw_arrow(ax, 0.50, 0.585, 0.50, 0.485, label="Physik & Regeln")
    _draw_arrow(ax, 0.83, 0.585, 0.74, 0.44, label="Tarife & Kosten")

    _draw_arrow(ax, 0.43, 0.39, 0.28, 0.31)
    _draw_arrow(ax, 0.53, 0.19, 0.60, 0.19, label="Snapshot", label_offset=(0.0, 0.025))

    fig.savefig(output_path, dpi=300, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return output_path


def main() -> None:
    _configure_matplotlib()
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    p1 = generate_chapter2_architecture_diagram(
        os.path.join(OUTPUT_DIR, "kapitel_2_2_systemarchitektur.png")
    )
    p2 = generate_chapter2_data_structure_diagram(
        os.path.join(OUTPUT_DIR, "kapitel_2_2_datenstruktur.png")
    )
    print("Generated:", p1)
    print("Generated:", p2)


if __name__ == "__main__":
    main()
