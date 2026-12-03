"""
Paso 3 – Mapas estáticos (PNG) del análisis de pares PTAR–usuario DENUE, sobre la silueta de
la cuenca Alto Atoyac (CONAGUA), municipios y ríos de orden ≥ 4.

Código de color de industria (fijo en todos los mapas y gráficas):
  forma  = sector SCIAN (● 31, ■ 32, ▲ 33)
  color  = subsector dentro de su sector (orden fijo por código; máx. 7 por sector)

Mapas:
  m01_pares_cuenca              PTAR ↔ establecimiento DENUE en toda la cuenca (página completa)
  m01b_pares_zoom / m01c_pares_zoom_nucleo   Acercamientos (9 y 2.5 km) a la zona con más PTAR
  m02_subsector                 PTAR por subsector (forma = sector, color = subsector)
  m02b_sector_<31|32|33>        Un mapa por sector, color = subsector, etiqueta = clase SCIAN
  m03_tratamiento               PTAR por tipo de tratamiento
  m04_tratamiento_por_sector    Tipo de tratamiento, un panel por sector
  m05_tratamiento_por_subsector Tipo de tratamiento, un panel por subsector
  m06_nivel / m06b_nivel_por_sector   Nivel de tratamiento
  m07_capacidad                 Tamaño = gasto instalado; color = uso de capacidad
  m08_distancia                 Distancia PTAR–establecimiento y método de asignación
  m09_concentracion_clase6      Clases de 6 dígitos con 3+ PTAR: su industria en la cuenca,
                                centro medio y distancia estándar

Entradas: data/02_analisis_pares/base_pares_ptar_denue.csv,
          outputs/02_analisis_pares/tablas/concentracion_clase6.csv,
          data/01_porcessed/denue_maestro_cuenca.csv, capas de data/00_raw/cuenca_atoyac/
Salida  : outputs/02_analisis_pares/figuras/m*.png
"""

#%%
import math

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from comun import (CATEGORICA, COLOR_METODO, COLOR_NIVEL, COLOR_TRAT, CRS_MAPA, GRIS_OTROS,
                   MAESTRO_CSV, METODOS, NIVELES_TRAT, SECTOR, SUBSECTOR, TABLAS, TINTA,
                   TINTA_2, TIPOS_TRAT, cargar_base, dibujar_base, escala_norte, etiquetar, guardar,
                   puntos)

b = cargar_base()
g = puntos(b)                                   # PTAR
gd = puntos(b, "denue_lat", "denue_lon")        # establecimientos DENUE
g["x"], g["y"] = g.geometry.x, g.geometry.y
g["dx"], g["dy"] = gd.geometry.x.values, gd.geometry.y.values

FORMA = {"31": "o", "32": "s", "33": "^"}
subs = sorted(b["scian3"].unique())
COLOR_SUB = {}
for sec in sorted(FORMA):
    for i, s in enumerate([s for s in subs if s.startswith(sec)]):
        COLOR_SUB[s] = CATEGORICA[i]
g["color_sub"] = g["scian3"].map(COLOR_SUB)
g["forma"] = g["scian2"].map(FORMA)


def leyenda_subsector(ax, loc="lower right", subsectores=None, fs=7):
    hs = []
    for s in subsectores or subs:
        hs.append(Line2D([], [], marker=FORMA[s[:2]], ls="", markersize=7,
                         markerfacecolor=COLOR_SUB[s], markeredgecolor="white",
                         label=f"{s} {SUBSECTOR.get(s, '')}"))
    ax.legend(handles=hs, loc=loc, fontsize=fs, frameon=True, framealpha=0.9,
              title="Subsector SCIAN", title_fontsize=fs + 0.5)


def leyenda_cat(ax, colores: dict, titulo, loc="lower right", fs=7, marker="o"):
    hs = [Line2D([], [], marker=marker, ls="", markersize=7, markerfacecolor=c,
                 markeredgecolor="white", label=k) for k, c in colores.items()]
    ax.legend(handles=hs, loc=loc, fontsize=fs, title=titulo, title_fontsize=fs + 0.5,
              framealpha=0.9)


def puntos_por_forma(ax, d, color_col=None, color=None, s=38, z=6, **kw):
    for sec, forma in FORMA.items():
        q = d[d["scian2"] == sec]
        if q.empty:
            continue
        ax.scatter(q.x, q.y, marker=forma, s=s, zorder=z, linewidths=0.7, edgecolors="white",
                   c=q[color_col] if color_col else color, **kw)


def extension_puntos(d, margen=0.12):
    xmin, xmax, ymin, ymax = d.x.min(), d.x.max(), d.y.min(), d.y.max()
    m = margen * max(xmax - xmin, ymax - ymin, 3000)
    return xmin - m, ymin - m, xmax + m, ymax + m


def rejilla(n, ancho=3):
    filas = math.ceil(n / ancho)
    return filas, ancho


#%% m01 pares en toda la cuenca (página completa)
fig, ax = plt.subplots(figsize=(8.5, 10.5))
ext = dibujar_base(ax)
for r in g.itertuples():
    ax.plot([r.x, r.dx], [r.y, r.dy], color=TINTA_2, lw=0.8, zorder=4, alpha=0.8)
ax.scatter(g.dx, g.dy, marker="D", s=14, c=TINTA, zorder=5, linewidths=0)
puntos_por_forma(ax, g, "color_sub", s=46)
lejos = g[g["dist_ptar_denue_km"] > 1]
etiquetar(ax, lejos.x, lejos.y, [f"{r.CONSECUTIVO} ({r.dist_ptar_denue_km:.1f} km)"
                                 for r in lejos.itertuples()])
leyenda_subsector(ax, loc="lower left", fs=6.5)
ax.add_artist(ax.get_legend())
ax.legend(handles=[Line2D([], [], marker="D", ls="", color=TINTA, markersize=4,
                          label="Establecimiento DENUE (usuario)"),
                   Line2D([], [], color=TINTA_2, lw=1, label="Par PTAR – usuario"),
                   Line2D([], [], color="#8fb8e6", lw=1.2, label="Ríos (orden ≥ 4)")],
          loc="upper left", fontsize=6.5, framealpha=0.9)
escala_norte(ax, ext)
ax.set_title(f"{len(g)} PTAR y su usuario DENUE en la cuenca del Alto Atoyac\n"
             "Etiqueta: CONSECUTIVO (distancia) de los pares a más de 1 km", fontsize=10)
guardar(fig, "m01_pares_cuenca")

#%% m01b zoom a la zona más densa (centro = PTAR con más vecinos a ≤ 5 km)
xy = g[["x", "y"]].to_numpy()
dd_xy = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
for nombre, radio, fs, rad_etq, vecindad in [("m01b_pares_zoom", 9000, 6, 500, 3000),
                                             ("m01c_pares_zoom_nucleo", 2000, 6.5, 120, 1000)]:
    cx, cy = xy[(dd_xy < vecindad).sum(1).argmax()]   # PTAR con más vecinas
    cerca = g[np.hypot(g.x - cx, g.y - cy) < radio]
    pts = pd.concat([cerca[["x", "y"]],
                     cerca[np.hypot(cerca.dx - cx, cerca.dy - cy) < radio][["dx", "dy"]]
                     .set_axis(["x", "y"], axis=1)])
    fig, ax = plt.subplots(figsize=(10, 8.5))
    ext = dibujar_base(ax, extension_puntos(pts, 0.06))
    for r in cerca.itertuples():
        ax.plot([r.x, r.dx], [r.y, r.dy], color=TINTA_2, lw=0.9, zorder=4)
    ax.scatter(cerca.dx, cerca.dy, marker="D", s=16, c=TINTA, zorder=5, linewidths=0)
    puntos_por_forma(ax, cerca, "color_sub", s=60)
    etiquetar(ax, cerca.x, cerca.y, cerca.CONSECUTIVO.astype(str), radio_m=rad_etq, fs=fs)
    leyenda_subsector(ax, subsectores=sorted(cerca.scian3.unique()), fs=7)
    ax.get_legend().set_bbox_to_anchor((1.01, 0.5)); ax.get_legend()._loc = 6
    escala_norte(ax, ext)
    ax.set_title(f"Acercamiento a la zona más densa: {len(cerca)} PTAR a ≤ {radio / 1000:g} km\n"
                 "(etiqueta = CONSECUTIVO; rombo negro = usuario DENUE; las líneas que salen "
                 "del cuadro van a usuarios lejanos)", fontsize=9)
    guardar(fig, nombre)

#%% m02 subsector
fig, ax = plt.subplots(figsize=(8.5, 10))
ext = dibujar_base(ax)
puntos_por_forma(ax, g, "color_sub", s=48)
leyenda_subsector(ax, loc="lower left", fs=6.5)
escala_norte(ax, ext)
ax.set_title("PTAR por subsector SCIAN de su usuario\nforma = sector (● 31, ■ 32, ▲ 33); "
             "color = subsector dentro del sector", fontsize=10)
guardar(fig, "m02_subsector")

#%% m02b un mapa por sector, etiquetas de clase de 6 dígitos
for sec in sorted(FORMA):
    d = g[g["scian2"] == sec]
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    ext = dibujar_base(ax)
    ax.scatter(g.x, g.y, s=8, c=GRIS_OTROS, zorder=4, linewidths=0)
    puntos_por_forma(ax, d, "color_sub", s=60)
    etiquetar(ax, d.x, d.y, d.scian6, radio_m=2500)
    leyenda_subsector(ax, loc="lower left", subsectores=sorted(d.scian3.unique()))
    escala_norte(ax, ext)
    ax.set_title(f"Sector {sec} – {SECTOR[sec]}\n{len(d)} PTAR; etiqueta = clase SCIAN "
                 "(6 dígitos); gris = PTAR de otros sectores", fontsize=9.5)
    guardar(fig, f"m02b_sector_{sec}")

#%% m03 tipo de tratamiento
g["color_trat"] = g["tipo_tratamiento"].map(COLOR_TRAT)
fig, ax = plt.subplots(figsize=(8.5, 10))
ext = dibujar_base(ax)
puntos_por_forma(ax, g, "color_trat", s=48)
leyenda_cat(ax, {f"{t} ({(g.tipo_tratamiento == t).sum()})": COLOR_TRAT[t]
                 for t in TIPOS_TRAT if (g.tipo_tratamiento == t).any()},
            "Tipo de tratamiento", loc="lower left")
escala_norte(ax, ext)
ax.set_title("PTAR por tipo de tratamiento (forma = sector ● 31, ■ 32, ▲ 33)", fontsize=10)
guardar(fig, "m03_tratamiento")


#%% paneles por grupo
def paneles(grupos, col_grupo, col_color, colores, titulo, nombre, nombres, ancho=3,
            leyenda_titulo="", tam=3.3):
    filas, cols = rejilla(len(grupos), ancho)
    fig, axs = plt.subplots(filas, cols, figsize=(cols * tam, filas * tam * 1.15))
    axs = np.atleast_1d(axs).ravel()
    for ax, k in zip(axs, grupos):
        d = g[g[col_grupo] == k]
        dibujar_base(ax, municipios=False)
        ax.scatter(g.x, g.y, s=3, c=GRIS_OTROS, zorder=4, linewidths=0)
        puntos_por_forma(ax, d, col_color, s=26)
        ax.set_title(f"{k} {nombres.get(k, '')}\n(n = {len(d)})", fontsize=7)
    for ax in axs[len(grupos):]:
        ax.axis("off")
    hs = [Line2D([], [], marker="o", ls="", markersize=7, markerfacecolor=c,
                 markeredgecolor="white", label=k) for k, c in colores.items()]
    fig.legend(handles=hs, loc="lower center", ncol=min(len(hs), 6), fontsize=7.5,
               title=leyenda_titulo, title_fontsize=8, bbox_to_anchor=(0.5, -0.01))
    fig.suptitle(titulo, fontsize=10)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    guardar(fig, nombre)


trat_presentes = {t: COLOR_TRAT[t] for t in TIPOS_TRAT if (g.tipo_tratamiento == t).any()}
paneles(sorted(FORMA), "scian2", "color_trat", trat_presentes,
        "Tipo de tratamiento por sector SCIAN (gris = PTAR de otros sectores)",
        "m04_tratamiento_por_sector", SECTOR | {k: f"({v.split(':')[0]})" for k, v in SECTOR.items()},
        ancho=3, leyenda_titulo="Tipo de tratamiento", tam=3.6)
orden_sub = b["scian3"].value_counts().index.tolist()
paneles(orden_sub, "scian3", "color_trat", trat_presentes,
        "Tipo de tratamiento por subsector SCIAN (gris = PTAR de otros subsectores)",
        "m05_tratamiento_por_subsector", SUBSECTOR, ancho=4,
        leyenda_titulo="Tipo de tratamiento", tam=2.6)

#%% m06 nivel
g["color_nivel"] = g["nivel_tratamiento"].map(COLOR_NIVEL)
niv_presentes = {t: COLOR_NIVEL[t] for t in NIVELES_TRAT if (g.nivel_tratamiento == t).any()}
fig, ax = plt.subplots(figsize=(8.5, 10))
ext = dibujar_base(ax)
puntos_por_forma(ax, g, "color_nivel", s=48)
leyenda_cat(ax, {f"{k} ({(g.nivel_tratamiento == k).sum()})": c for k, c in niv_presentes.items()},
            "Nivel de tratamiento", loc="lower left")
escala_norte(ax, ext)
ax.set_title("PTAR por nivel de tratamiento (forma = sector ● 31, ■ 32, ▲ 33)", fontsize=10)
guardar(fig, "m06_nivel")
paneles(sorted(FORMA), "scian2", "color_nivel", niv_presentes,
        "Nivel de tratamiento por sector SCIAN", "m06b_nivel_por_sector",
        {k: f"({v.split(':')[0]})" for k, v in SECTOR.items()}, ancho=3,
        leyenda_titulo="Nivel de tratamiento", tam=3.6)

#%% m07 capacidad
CAT_USO = {"< 50 %": "#9ecae1", "50–90 %": "#4292c6", "90–< 100 %": "#08519c",
           "Operación = instalado (dato probablemente copiado)": GRIS_OTROS,
           "> 100 % (error de captura)": "#e34948"}
u = g["uso_capacidad_pct"]
g["cat_uso"] = np.select(
    [g["bandera_capacidad"] == "OPERACION_IGUAL_A_INSTALADO", u > 100, u < 50, u < 90],
    list(CAT_USO)[3:] + list(CAT_USO)[:2], list(CAT_USO)[2])
fig, ax = plt.subplots(figsize=(8.5, 10))
ext = dibujar_base(ax)
tam = 12 + 260 * np.sqrt(g["q_instalado_ls"].fillna(0) / g["q_instalado_ls"].max())
orden = g.assign(t=tam).sort_values("t", ascending=False)
ax.scatter(orden.x, orden.y, s=orden.t, c=orden.cat_uso.map(CAT_USO), zorder=6,
           edgecolors="white", linewidths=0.8, alpha=0.9)
h1 = [Line2D([], [], marker="o", ls="", markersize=7, markerfacecolor=c, markeredgecolor="white",
             label=f"{k} ({(g.cat_uso == k).sum()})") for k, c in CAT_USO.items()]
qmax = g["q_instalado_ls"].max()
h2 = [plt.scatter([], [], s=12 + 260 * math.sqrt(q / qmax), c="none", edgecolors=TINTA_2,
                  label=f"{q:g} l/s") for q in (1, 10, round(qmax))]
l1 = ax.legend(handles=h1, loc="lower left", fontsize=6.5, title="Uso de capacidad",
               title_fontsize=7, framealpha=0.9)
ax.add_artist(l1)
ax.legend(handles=h2, loc="upper left", fontsize=6.5, title="Gasto instalado",
          title_fontsize=7, framealpha=0.9, labelspacing=1.2)
escala_norte(ax, ext)
ax.set_title("Capacidad de las PTAR: tamaño = gasto instalado; color = gasto de operación / "
             "instalado", fontsize=9.5)
guardar(fig, "m07_capacidad")

#%% m08 distancia y método
fig, ax = plt.subplots(figsize=(8.5, 10))
ext = dibujar_base(ax)
for r in g.itertuples():
    ax.plot([r.x, r.dx], [r.y, r.dy], color=COLOR_METODO[r.metodo_asignacion],
            lw=0.6 + 1.6 * min(r.dist_ptar_denue_km, 10) / 10, zorder=4)
ax.scatter(g.x, g.y, s=14, c=[COLOR_METODO[m] for m in g.metodo_asignacion], zorder=5,
           edgecolors="white", linewidths=0.5)
ax.scatter(g.dx, g.dy, marker="D", s=10, c=TINTA, zorder=5)
etiquetar(ax, lejos.x, lejos.y, [f"{r.CONSECUTIVO}: {r.dist_ptar_denue_km:.1f} km"
                                 for r in lejos.itertuples()])
ax.legend(handles=[Line2D([], [], color=COLOR_METODO[m], lw=2,
                          label=f"{m} ({(g.metodo_asignacion == m).sum()})") for m in METODOS]
          + [Line2D([], [], marker="D", ls="", color=TINTA, markersize=4, label="Establecimiento DENUE")],
          loc="lower left", fontsize=7, title="Método de asignación", title_fontsize=7.5)
escala_norte(ax, ext)
ax.set_title(f"Distancia PTAR–usuario: mediana {g.dist_ptar_denue_km.median():.2f} km; "
             f"{len(lejos)} pares a más de 1 km (etiquetados)", fontsize=9.5)
guardar(fig, "m08_distancia")

#%% m09 concentración espacial por clase de 6 dígitos
conc = pd.read_csv(TABLAS / "concentracion_clase6.csv", encoding="utf-8-sig", dtype={"codigo": str})
COL_SCIAN = "Código de la clase de actividad SCIAN"
m = pd.read_csv(MAESTRO_CSV, encoding="utf-8-sig", dtype=str,
                usecols=[COL_SCIAN, "Latitud", "Longitud"]).dropna()
m = m[m[COL_SCIAN].isin(conc["codigo"])]
gm = gpd.GeoDataFrame(m, geometry=gpd.points_from_xy(m.Longitud.astype(float),
                                                     m.Latitud.astype(float)),
                      crs="EPSG:4326").to_crs(CRS_MAPA)
filas, cols = rejilla(len(conc), 4)
fig, axs = plt.subplots(filas, cols, figsize=(cols * 2.7, filas * 3.2))
axs = np.atleast_1d(axs).ravel()
for ax, r in zip(axs, conc.itertuples()):
    dibujar_base(ax, municipios=False)
    u_ = gm[gm[COL_SCIAN] == r.codigo]
    ax.scatter(u_.geometry.x, u_.geometry.y, s=4, c="#9a9991", zorder=4, linewidths=0)
    d = g[g["scian6"] == r.codigo]
    ax.scatter(d.x, d.y, s=28, c=COLOR_SUB[r.codigo[:3]], marker=FORMA[r.codigo[:2]],
               zorder=6, edgecolors="white", linewidths=0.6)
    cxp, cyp = d.x.mean(), d.y.mean()
    ax.add_patch(plt.Circle((cxp, cyp), r.dist_estandar_ptar_km * 1000, fill=False,
                            color=TINTA, lw=1, zorder=7))
    ux, uy = u_.geometry.x.mean(), u_.geometry.y.mean()
    ax.add_patch(plt.Circle((ux, uy), r.dist_estandar_industria_km * 1000, fill=False,
                            color=TINTA_2, lw=0.9, ls="--", zorder=7))
    ax.plot(cxp, cyp, "+", color=TINTA, ms=8, zorder=8)
    nombre = r.nombre if len(r.nombre) <= 38 else r.nombre[:36] + "…"
    ax.set_title(f"{r.codigo} {nombre}\n{r.n_ptar} PTAR / {r.n_denue_clase_cuenca} DENUE; "
                 f"razón {r.razon_vs_industria:.2f}", fontsize=6.3)
for ax in axs[len(conc):]:
    ax.axis("off")
fig.legend(handles=[Line2D([], [], marker="o", ls="", color="#9a9991", markersize=3,
                           label="Establecimientos DENUE de la clase en la cuenca"),
                    Line2D([], [], marker="o", ls="", color=CATEGORICA[0], markersize=6,
                           label="PTAR de la clase (color/forma = subsector/sector)"),
                    Line2D([], [], color=TINTA, lw=1, label="Distancia estándar de las PTAR (+ centro medio)"),
                    Line2D([], [], color=TINTA_2, lw=1, ls="--", label="Distancia estándar de la industria")],
           loc="lower center", ncol=2, fontsize=7, bbox_to_anchor=(0.5, -0.02))
fig.suptitle("Concentración espacial de las clases SCIAN con 3 o más PTAR "
             "(razón = dist. estándar PTAR / dist. estándar de su industria)", fontsize=9.5)
fig.tight_layout(rect=(0, 0.05, 1, 0.97))
guardar(fig, "m09_concentracion_clase6")

# Código de color de subsector para el informe
pd.DataFrame([{"subsector": s, "nombre": SUBSECTOR.get(s, ""), "sector": s[:2],
               "forma": {"o": "círculo", "s": "cuadrado", "^": "triángulo"}[FORMA[s[:2]]],
               "color": COLOR_SUB[s]} for s in subs]).to_csv(
    TABLAS / "codigo_color_subsector.csv", index=False, encoding="utf-8-sig")
