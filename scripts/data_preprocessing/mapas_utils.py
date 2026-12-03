"""
Utilidades de mapas (Plotly, coordenadas proyectadas en metros) compartidas por:
  scripts/data_preprocessing/01_filtro_gepgrafico_scian.py
  scripts/denue/04_mapas_tablas_cruce.py
"""

import math
from pathlib import Path

import geopandas as gpd
import plotly.graph_objects as go
from shapely.geometry import box

CRS_MAPA = "EPSG:6372"   # México ITRF2008 / LCC, en metros (escala correcta)


def geom_a_xy(geoms) -> tuple[list, list]:
    """Coordenadas de polígonos/líneas como listas x, y separadas por None (para Plotly)."""
    xs, ys = [], []

    def agregar(coords):
        x, y = zip(*[(c[0], c[1]) for c in coords])
        xs.extend([*x, None])
        ys.extend([*y, None])

    for g in geoms:
        if g is None or g.is_empty:
            continue
        partes = getattr(g, "geoms", [g])
        for p in partes:
            if p.geom_type == "Polygon":
                agregar(p.exterior.coords)
                for anillo in p.interiors:
                    agregar(anillo.coords)
            elif p.geom_type in ("LineString", "LinearRing"):
                agregar(p.coords)
    return xs, ys


def longitud_escala(ancho_m: float) -> float:
    """Longitud 'redonda' (1, 2, 5 × 10^n m) cercana a 1/5 del ancho del mapa."""
    objetivo = ancho_m / 5
    base = 10 ** math.floor(math.log10(objetivo))
    for m in (5, 2, 1):
        if m * base <= objetivo:
            return m * base
    return base


def agregar_base(fig: go.Figure, cuenca_mapa, municipios_mapa, extension) -> None:
    """Límites municipales (fondo) y cuenca. extension = (xmin, ymin, xmax, ymax)."""
    xmin, ymin, xmax, ymax = extension
    if municipios_mapa is not None:
        mun = gpd.clip(municipios_mapa, box(xmin, ymin, xmax, ymax))
        mx, my = geom_a_xy(mun.geometry.simplify(150).boundary)
        fig.add_trace(go.Scattergl(
            x=mx, y=my, mode="lines", line=dict(color="#c8c8c8", width=0.6),
            name="Límite municipal", hoverinfo="skip"))
    cx, cy = geom_a_xy(cuenca_mapa)
    fig.add_trace(go.Scatter(
        x=cx, y=cy, mode="lines", fill="toself", fillcolor="rgba(31,95,191,0.07)",
        line=dict(color="#0b2e59", width=2.2), name="Cuenca Alto Atoyac",
        hoverinfo="skip"))


def agregar_escala_norte(fig: go.Figure, extension) -> None:
    """Barra de escala (abajo a la izquierda) y flecha de norte (arriba a la derecha)."""
    xmin, ymin, xmax, ymax = extension
    largo = longitud_escala(xmax - xmin)
    x0, y0 = xmin + 0.04 * (xmax - xmin), ymin + 0.05 * (ymax - ymin)
    alto = 0.008 * (ymax - ymin)
    for i in range(4):
        fig.add_shape(type="rect", x0=x0 + i * largo / 4, x1=x0 + (i + 1) * largo / 4,
                      y0=y0, y1=y0 + alto, line=dict(color="black", width=1),
                      fillcolor="black" if i % 2 == 0 else "white")
    for frac, texto in [(0, "0"), (0.5, f"{largo / 2000:g}"), (1, f"{largo / 1000:g} km")]:
        fig.add_annotation(x=x0 + frac * largo, y=y0 + alto, text=texto, showarrow=False,
                           yanchor="bottom", yshift=2, font=dict(size=11))
    fig.add_annotation(xref="paper", yref="paper", x=0.97, y=0.93, ax=0, ay=45,
                       showarrow=True, arrowhead=2, arrowsize=1.6, arrowwidth=2.5,
                       arrowcolor="black", text="")
    fig.add_annotation(xref="paper", yref="paper", x=0.97, y=0.935, text="<b>N</b>",
                       showarrow=False, yanchor="bottom", font=dict(size=16))


def extension_con_margen(*bounds, margen=0.06) -> tuple[float, float, float, float]:
    """Une varias cajas (xmin, ymin, xmax, ymax) y agrega un margen relativo."""
    xmin = min(b[0] for b in bounds); ymin = min(b[1] for b in bounds)
    xmax = max(b[2] for b in bounds); ymax = max(b[3] for b in bounds)
    m = margen * max(xmax - xmin, ymax - ymin)
    return xmin - m, ymin - m, xmax + m, ymax + m


def guardar_figura(fig: go.Figure, carpeta: Path, nombre: str, root: Path) -> None:
    """HTML interactivo siempre; PNG si kaleido está disponible."""
    html = carpeta / f"{nombre}.html"
    fig.write_html(html, include_plotlyjs="cdn")
    try:
        fig.write_image(carpeta / f"{nombre}.png", scale=2)
        print(f"    mapa -> {html.relative_to(root)} (+ .png)")
    except Exception as e:  # kaleido no instalado / sin Chrome
        print(f"    mapa -> {html.relative_to(root)} (PNG no generado: {type(e).__name__})")
