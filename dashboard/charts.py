"""Graphiques Altair du tableau de bord : une couleur d'accent pour la valeur mise en avant,
un gris neutre pour le reste, axes discrets, info-bulle sur chaque marque."""
from __future__ import annotations
import altair as alt
import pandas as pd

ACCENT = "#0E6E8C"       # mise en avant (notre méthode, valeur sélectionnée)
NEUTRAL = "#b9c3cc"      # autres valeurs
TEXT = "#172b3a"
MUTE = "#687986"
GRID = "#eef2f5"
SERIES = ["#257de0", "#f47230"]          # 2 séries comparées (palette validée, ordre fixe)


def _style(chart: alt.Chart, height: int) -> alt.Chart:
    return (chart.properties(height=height, background="transparent")
            .configure_view(strokeWidth=0)
            .configure_axis(labelColor=MUTE, titleColor=MUTE, gridColor=GRID,
                            domainColor=GRID, tickColor=GRID, labelFontSize=12,
                            titleFontSize=12, titleFontWeight="normal")
            .configure_legend(labelColor=TEXT, titleColor=MUTE, orient="top")
            .configure_text(color=TEXT))


def ranked_bars(df: pd.DataFrame, label: str, value: str, highlight: set[str] = frozenset(),
                value_title: str = "", fmt: str = ".0%", height: int | None = None,
                tooltip_extra: list | None = None) -> alt.Chart:
    """Barres horizontales triées ; les catégories `highlight` en couleur d'accent."""
    df = df.copy()
    df["_hl"] = df[label].isin(highlight)
    n = len(df)
    base = alt.Chart(df).encode(
        y=alt.Y(f"{label}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
        x=alt.X(f"{value}:Q", title=value_title, axis=alt.Axis(format=fmt, tickCount=5)),
        tooltip=[alt.Tooltip(f"{label}:N"), alt.Tooltip(f"{value}:Q", format=fmt)]
                + (tooltip_extra or []),
    )
    bars = base.mark_bar(cornerRadiusEnd=4, height={"band": 0.62}).encode(
        color=alt.condition("datum._hl", alt.value(ACCENT), alt.value(NEUTRAL)))
    text = base.mark_text(align="left", dx=6, fontSize=12).encode(
        text=alt.Text(f"{value}:Q", format=fmt))
    return _style(bars + text, height or max(90, 34 * n))


def step_bars(df: pd.DataFrame, x: str, y: str, x_title: str, y_title: str,
              highlight_last: bool = True, fmt: str = ".0%", height: int = 230,
              tooltip_extra: list | None = None) -> alt.Chart:
    """Barres verticales sur un axe ordonné (étapes, k) ; la dernière mise en avant."""
    df = df.copy()
    df["_hl"] = [highlight_last and i == len(df) - 1 for i in range(len(df))]
    base = alt.Chart(df).encode(
        x=alt.X(f"{x}:O", title=x_title, axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{y}:Q", title=y_title, axis=alt.Axis(format=fmt, tickCount=5),
                scale=alt.Scale(domain=[0, max(0.05, float(df[y].max()) * 1.18)])),
        tooltip=[alt.Tooltip(f"{x}:O", title=x_title), alt.Tooltip(f"{y}:Q", format=fmt,
                                                                    title=y_title)]
                + (tooltip_extra or []),
    )
    bars = base.mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=38).encode(
        color=alt.condition("datum._hl", alt.value(ACCENT), alt.value(NEUTRAL)))
    text = base.mark_text(dy=-8, fontSize=12).encode(text=alt.Text(f"{y}:Q", format=fmt))
    return _style(bars + text, height)


def two_lines(df: pd.DataFrame, x: str, value: str, series: str, x_title: str,
              y_title: str, fmt: str = ".0%", height: int = 240) -> alt.Chart:
    """Deux séries de même unité sur un même axe (légende + marqueurs)."""
    names = list(dict.fromkeys(df[series]))
    color = alt.Color(f"{series}:N", title=None,
                      scale=alt.Scale(domain=names, range=SERIES[:len(names)]))
    base = alt.Chart(df).encode(
        x=alt.X(f"{x}:O", title=x_title, axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{value}:Q", title=y_title, axis=alt.Axis(format=fmt, tickCount=5)),
        color=color,
        tooltip=[alt.Tooltip(f"{series}:N", title="série"), alt.Tooltip(f"{x}:O", title=x_title),
                 alt.Tooltip(f"{value}:Q", format=fmt, title=y_title)],
    )
    return _style(base.mark_line(strokeWidth=2) + base.mark_point(size=70, filled=True), height)
