"""
Paso 4 – Gráficas (PNG) del panorama de tratamiento por industria.

  g01_codigos_color            Código de color usado en todo el informe
  g02_pasteles_sector          Tipo y nivel de tratamiento por sector (2 dígitos)
  g03_pasteles_tipo_subsector  Tipo de tratamiento por subsector (3 dígitos)
  g04_pasteles_nivel_subsector Nivel de tratamiento por subsector
  g05_pasteles_tipo_rama       Tipo de tratamiento por rama (4 dígitos) con 2+ PTAR
  g06_pasteles_tipo_clase      Tipo de tratamiento por clase (6 dígitos) con 2+ PTAR
  g07_heatmap_tipo_subsector / g07b_heatmap_nivel_subsector
  g08_heatmap_tipo_rama        g09_heatmap_tipo_clase (todas las clases)
  g10_heatmap_tipo_nivel       g11_heatmap_subsector_municipio
  g12_pct_industria            % de los establecimientos de la cuenca que tienen PTAR
  g13_distancia_subsector      Distancia PTAR–establecimiento por subsector y método
  g14_capacidad                Gasto instalado vs operación y calidad del dato de uso
  g15_gasto_tipo_subsector     Gasto instalado (l/s) por subsector y tipo de tratamiento
  g16–g22 (barras del resumen) tipo y nivel; tipo y nivel por subsector (conteo y %); gasto y
                               PTAR por subsector; uso de capacidad; distancia por rangos;
                               concentración por clase

Entradas: data/02_analisis_pares/base_pares_ptar_denue.csv, outputs/02_analisis_pares/tablas/
Salida  : outputs/02_analisis_pares/figuras/g*.png
"""

#%%
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from comun import (COLOR_METODO, COLOR_NIVEL, COLOR_SECTOR, COLOR_TRAT, GRIS_OTROS, METODOS,
                   NIVELES_TRAT, RAMA, REJILLA, SECTOR, SECUENCIAL, SUBSECTOR, SUPERFICIE,
                   TABLAS, TINTA, TINTA_2, TIPOS_TRAT, cargar_base, guardar)

b = cargar_base()
cod_color = pd.read_csv(TABLAS / "codigo_color_subsector.csv", encoding="utf-8-sig",
                        dtype={"subsector": str, "sector": str})
COLOR_SUB = dict(zip(cod_color.subsector, cod_color.color))
FORMA = {"31": "o", "32": "s", "33": "^"}
TRAT_CORTO = {"Combinado (biológico + otro)": "Combinado"}
corto = lambda t: TRAT_CORTO.get(t, t)  # noqa: E731


def recorta(t, n=34):
    return t if len(t) <= n else t[: n - 1] + "…"


#%% g01 códigos de color
fig, axs = plt.subplots(1, 4, figsize=(12, 4.2))
bloques = [
    ("Tipo de tratamiento", [(t, COLOR_TRAT[t], "s") for t in TIPOS_TRAT]),
    ("Nivel de tratamiento", [(t, COLOR_NIVEL[t], "s") for t in NIVELES_TRAT]),
    ("Método de asignación", [(m, COLOR_METODO[m], "s") for m in METODOS]
     + [("Sector 31 (forma)", TINTA_2, "o"), ("Sector 32 (forma)", TINTA_2, "s"),
        ("Sector 33 (forma)", TINTA_2, "^")]),
    ("Subsector (forma = sector)", [(f"{r.subsector} {r.nombre}", r.color, FORMA[r.sector])
                                    for r in cod_color.itertuples()]),
]
for ax, (titulo, items) in zip(axs, bloques):
    ax.axis("off")
    ax.set_title(titulo, fontsize=9, loc="left", fontweight="bold")
    for i, (txt, c, mk) in enumerate(items):
        y = 1 - (i + 0.5) / max(len(items), 8)
        ax.scatter([0.04], [y], marker=mk, s=110, c=c, edgecolors="white", transform=ax.transAxes)
        ax.text(0.12, y, txt, va="center", fontsize=7.5, transform=ax.transAxes)
fig.suptitle("Códigos de color y forma usados en mapas y gráficas", fontsize=10)
guardar(fig, "g01_codigos_color")


#%% pasteles
def pastel(ax, serie, orden, colores, titulo):
    vc = serie.value_counts().reindex(orden).dropna()
    vc = vc[vc > 0]
    ax.pie(vc.values, colors=[colores[k] for k in vc.index], startangle=90, counterclock=False,
           wedgeprops=dict(edgecolor=SUPERFICIE, linewidth=1.5),
           autopct=lambda p: f"{round(p * vc.sum() / 100):d}" if p >= 8 else "",
           pctdistance=0.72, textprops=dict(fontsize=6.5, color="white", fontweight="bold"))
    ax.set_title(titulo, fontsize=6.8)


def rejilla_pasteles(grupos, col, col_cat, orden, colores, titulo, nombre, nombres, ancho=5,
                     tam=2.1, leyenda="Tipo de tratamiento"):
    filas = math.ceil(len(grupos) / ancho)
    fig, axs = plt.subplots(filas, ancho, figsize=(ancho * tam, filas * tam * 1.05 + 0.6))
    axs = np.atleast_1d(axs).ravel()
    for ax, k in zip(axs, grupos):
        d = b[b[col] == k]
        pastel(ax, d[col_cat], orden, colores,
               f"{k} {recorta(nombres.get(k, ''), 30)}\n(n = {len(d)})")
    for ax in axs[len(grupos):]:
        ax.axis("off")
    hs = [Patch(color=colores[k], label=corto(k)) for k in orden if (b[col_cat] == k).any()]
    fig.legend(handles=hs, loc="lower center", ncol=len(hs), fontsize=7.5, title=leyenda,
               title_fontsize=8, bbox_to_anchor=(0.5, -0.02))
    fig.suptitle(titulo + "  (número = PTAR)", fontsize=9.5)
    fig.tight_layout(rect=(0, 0.05, 1, 0.97))
    guardar(fig, nombre)


fig, axs = plt.subplots(2, 3, figsize=(9, 6.4))
for j, sec in enumerate(sorted(SECTOR)):
    d = b[b.scian2 == sec]
    pastel(axs[0, j], d.tipo_tratamiento, TIPOS_TRAT, COLOR_TRAT,
           f"Sector {sec}: tipo de tratamiento\n(n = {len(d)})")
    pastel(axs[1, j], d.nivel_tratamiento, NIVELES_TRAT, COLOR_NIVEL,
           f"Sector {sec}: nivel de tratamiento\n(n = {len(d)})")
fig.legend(handles=[Patch(color=COLOR_TRAT[t], label=corto(t)) for t in TIPOS_TRAT]
           + [Patch(color=COLOR_NIVEL[t], label=f"Nivel {t.lower()}") for t in NIVELES_TRAT[:3]],
           loc="lower center", ncol=5, fontsize=7, bbox_to_anchor=(0.5, -0.03))
fig.suptitle("Tratamiento por sector SCIAN (número = PTAR)", fontsize=10)
fig.tight_layout(rect=(0, 0.07, 1, 0.97))
guardar(fig, "g02_pasteles_sector")

orden_sub = b.scian3.value_counts().index.tolist()
rejilla_pasteles(orden_sub, "scian3", "tipo_tratamiento", TIPOS_TRAT, COLOR_TRAT,
                 "Tipo de tratamiento por subsector SCIAN", "g03_pasteles_tipo_subsector", SUBSECTOR)
rejilla_pasteles(orden_sub, "scian3", "nivel_tratamiento", NIVELES_TRAT, COLOR_NIVEL,
                 "Nivel de tratamiento por subsector SCIAN", "g04_pasteles_nivel_subsector",
                 SUBSECTOR, leyenda="Nivel de tratamiento")
vr = b.scian4.value_counts()
rejilla_pasteles(vr[vr >= 2].index.tolist(), "scian4", "tipo_tratamiento", TIPOS_TRAT, COLOR_TRAT,
                 f"Tipo de tratamiento por rama SCIAN (4 dígitos) con 2+ PTAR; "
                 f"{(vr == 1).sum()} ramas con 1 PTAR en las tablas", "g05_pasteles_tipo_rama", RAMA,
                 ancho=6, tam=1.8)
vc6 = b.scian6.value_counts()
nombres6 = b.drop_duplicates("scian6").set_index("scian6")["scian6_nombre"].to_dict()
rejilla_pasteles(vc6[vc6 >= 2].index.tolist(), "scian6", "tipo_tratamiento", TIPOS_TRAT,
                 COLOR_TRAT, f"Tipo de tratamiento por clase SCIAN (6 dígitos) con 2+ PTAR; "
                 f"{(vc6 == 1).sum()} clases con 1 PTAR en las fichas", "g06_pasteles_tipo_clase",
                 nombres6, ancho=6, tam=1.8)


#%% heatmaps
def heatmap(ct, titulo, nombre, ancho=None, alto=None, xrot=30, total=True):
    if total:
        ct = ct.assign(**{"Total": ct.sum(axis=1)})
    datos = ct.drop(columns="Total") if total else ct
    alto = alto or 0.8 + 0.28 * len(ct)
    ancho = ancho or 2.5 + 0.9 * ct.shape[1]
    fig, ax = plt.subplots(figsize=(ancho, alto))
    vmax = datos.to_numpy().max()
    m = np.ma.masked_equal(ct.to_numpy(dtype=float), 0)
    if total:
        m[:, -1] = np.ma.masked
    ax.imshow(m, cmap=SECUENCIAL, vmin=0, vmax=vmax, aspect="auto")
    for i in range(ct.shape[0]):
        for j in range(ct.shape[1]):
            v = ct.iat[i, j]
            if v:
                oscuro = j < datos.shape[1] and v > 0.55 * vmax
                ax.text(j, i, f"{v:g}", ha="center", va="center", fontsize=6.8,
                        color="white" if oscuro else TINTA,
                        fontweight="bold" if total and j == ct.shape[1] - 1 else "normal")
    ax.set_xticks(range(ct.shape[1]), [corto(c) for c in ct.columns], rotation=xrot,
                  ha="right" if xrot else "center", fontsize=7.2)
    ax.set_yticks(range(ct.shape[0]), [recorta(str(i), 60) for i in ct.index], fontsize=6.8)
    ax.set_xticks(np.arange(-.5, ct.shape[1]), minor=True)
    ax.set_yticks(np.arange(-.5, ct.shape[0]), minor=True)
    ax.grid(which="minor", color=SUPERFICIE, lw=1.5)
    ax.tick_params(which="minor", length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(titulo, fontsize=9, loc="left")
    guardar(fig, nombre)


def cruce(n, col, orden):
    et = b[f"scian{n}"] + " " + b[f"scian{n}_nombre"]
    ct = pd.crosstab(et, b[col]).reindex(columns=orden, fill_value=0)
    ct = ct.loc[:, ct.sum() > 0]
    return ct.loc[ct.sum(axis=1).sort_values(ascending=False).index]


heatmap(cruce(3, "tipo_tratamiento", TIPOS_TRAT),
        "PTAR por subsector SCIAN y tipo de tratamiento", "g07_heatmap_tipo_subsector")
heatmap(cruce(3, "nivel_tratamiento", NIVELES_TRAT),
        "PTAR por subsector SCIAN y nivel de tratamiento", "g07b_heatmap_nivel_subsector")
heatmap(cruce(4, "tipo_tratamiento", TIPOS_TRAT),
        "PTAR por rama SCIAN (4 dígitos) y tipo de tratamiento", "g08_heatmap_tipo_rama")
c6 = cruce(6, "tipo_tratamiento", TIPOS_TRAT)
c6.index = [i[:6] + " " + recorta(i[7:], 52) for i in c6.index]
heatmap(c6, "PTAR por clase SCIAN (6 dígitos) y tipo de tratamiento", "g09_heatmap_tipo_clase",
        ancho=9)
heatmap(pd.crosstab(b.tipo_tratamiento, b.nivel_tratamiento)
        .reindex(index=TIPOS_TRAT, columns=NIVELES_TRAT, fill_value=0),
        "PTAR por tipo y nivel de tratamiento", "g10_heatmap_tipo_nivel", ancho=6, alto=3,
        xrot=0)
top_mun = b.municipio_ptar.value_counts()
top_mun = top_mun[top_mun >= 2].index
cm = pd.crosstab(b.scian3 + " " + b.scian3_nombre,
                 b.municipio_ptar.where(b.municipio_ptar.isin(top_mun), "Otros municipios"))
cm = cm[[*top_mun, "Otros municipios"]] if "Otros municipios" in cm else cm[list(top_mun)]
cm = cm.loc[cm.sum(axis=1).sort_values(ascending=False).index]
heatmap(cm, "PTAR por subsector SCIAN y municipio (municipios con 2+ PTAR)",
        "g11_heatmap_subsector_municipio", ancho=3 + 0.55 * cm.shape[1], xrot=45)

#%% g12 % de la industria
t3 = pd.read_csv(TABLAS / "resumen_scian3.csv", encoding="utf-8-sig", dtype={"codigo": str})
t3 = t3.sort_values("pct_industria_51mas")
fig, axs = plt.subplots(1, 2, figsize=(10, 5), sharey=True)
y = np.arange(len(t3))
cols = [COLOR_SUB[c] for c in t3.codigo]
for ax, col, num, den, tit in [
        (axs[0], "pct_industria", "n_establecimientos", "n_denue_cuenca",
         "Contra todos los establecimientos DENUE del subsector"),
        (axs[1], "pct_industria_51mas", "n_establecimientos_51mas", "n_denue_cuenca_51mas",
         "Contra los establecimientos de 51+ personas")]:
    ax.barh(y, t3[col], color=cols, height=0.7)
    for yi, (v, n_, d_) in enumerate(zip(t3[col], t3[num], t3[den])):
        ax.text(v, yi, f" {v:.1f} % ({n_:g}/{d_:g})", va="center", fontsize=6.8, color=TINTA)
    ax.set_title(tit, fontsize=8.5, loc="left")
    ax.set_xlabel("% de establecimientos con PTAR en la base")
    ax.set_xlim(0, t3[col].max() * 1.45)
    ax.grid(axis="x", color=REJILLA, lw=0.6)
axs[0].set_yticks(y, [f"{c} {n}" for c, n in zip(t3.codigo, t3.nombre)], fontsize=7.2)
fig.suptitle("¿Qué parte de cada industria de la cuenca representan los usuarios con PTAR?",
             fontsize=10)
fig.tight_layout()
guardar(fig, "g12_pct_industria")

#%% g13 distancia
fig, ax = plt.subplots(figsize=(9, 5.2))
orden = b.groupby("scian3").dist_ptar_denue_km.median().sort_values().index.tolist()
rng = np.random.default_rng(1)
for i, s in enumerate(orden):
    d = b[b.scian3 == s]
    ax.scatter(np.maximum(d.dist_ptar_denue_km, 0.003), i + rng.uniform(-0.22, 0.22, len(d)),
               c=[COLOR_METODO[m] for m in d.metodo_asignacion], s=22, edgecolors="white",
               linewidths=0.5, zorder=3)
    med = d.dist_ptar_denue_km.median()
    ax.plot([max(med, 0.003)] * 2, [i - 0.35, i + 0.35], color=TINTA, lw=1.5, zorder=4)
ax.set_xscale("log")
ax.axvline(1, color=TINTA_2, ls="--", lw=0.8)
ax.text(1.05, len(orden) - 0.4, "1 km", fontsize=7, color=TINTA_2)
ax.set_yticks(range(len(orden)), [f"{s} {SUBSECTOR.get(s, '')}" for s in orden], fontsize=7.2)
ax.set_xlabel("Distancia PTAR – establecimiento DENUE (km, escala log; 0 se dibuja en 0.003)")
ax.grid(axis="x", color=REJILLA, lw=0.6)
ax.legend(handles=[Line2D([], [], marker="o", ls="", color=COLOR_METODO[m], label=m)
                   for m in METODOS] + [Line2D([], [], color=TINTA, lw=1.5, label="Mediana")],
          fontsize=7, loc="lower right")
ax.set_title("¿Qué tan lejos está cada PTAR del establecimiento que potencialmente trata?",
             fontsize=9.5, loc="left")
guardar(fig, "g13_distancia_subsector")

#%% g14 capacidad
fig, axs = plt.subplots(1, 2, figsize=(11, 4.8), gridspec_kw=dict(width_ratios=[1, 1.15]))
ax = axs[0]
for t in TIPOS_TRAT:
    d = b[b.tipo_tratamiento == t]
    ax.scatter(d.q_instalado_ls, d.q_operacion_ls, c=COLOR_TRAT[t], s=24, label=corto(t),
               edgecolors="white", linewidths=0.5, zorder=3)
lim = [b[["q_instalado_ls", "q_operacion_ls"]].min().min() * 0.7,
       b[["q_instalado_ls", "q_operacion_ls"]].max().max() * 1.4]
ax.plot(lim, lim, color=TINTA_2, lw=0.8, ls="--")
ax.text(lim[1] * 0.5, lim[1] * 0.75, "operación = instalado", fontsize=7, color=TINTA_2,
        rotation=38, ha="right")
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlabel("Gasto instalado (l/s)"); ax.set_ylabel("Gasto de operación (l/s)")
ax.legend(fontsize=6.8, title="Tipo", title_fontsize=7)
ax.set_title(f"{(b.bandera_capacidad == 'OPERACION_IGUAL_A_INSTALADO').sum()} de {len(b)} PTAR "
             "caen sobre la diagonal", fontsize=8.5, loc="left")
ax = axs[1]
BAN = {"OK": ("Dato distinto (uso real calculable)", "#2a78d6"),
       "OPERACION_IGUAL_A_INSTALADO": ("Operación = instalado (probable copia)", GRIS_OTROS),
       "OPERACION_MAYOR_A_INSTALADO": ("Operación > instalado (error)", "#e34948")}
ct = pd.crosstab(b.scian3 + " " + b.scian3_nombre, b.bandera_capacidad).reindex(
    columns=list(BAN), fill_value=0)
ct = ct.loc[ct.sum(axis=1).sort_values().index]
izq = np.zeros(len(ct))
for k, (lab, c) in BAN.items():
    ax.barh(range(len(ct)), ct[k], left=izq, color=c, label=lab, height=0.7,
            edgecolor=SUPERFICIE, linewidth=1)
    izq += ct[k].to_numpy()
uso = b[b.bandera_capacidad == "OK"].groupby(b.scian3 + " " + b.scian3_nombre).uso_capacidad_pct.median()
for i, idx in enumerate(ct.index):
    if idx in uso:
        ax.text(izq[i] + 0.2, i, f"uso mediano real {uso[idx]:.0f} %", va="center", fontsize=6.3)
ax.set_yticks(range(len(ct)), ct.index, fontsize=7)
ax.set_xlabel("PTAR")
ax.set_xlim(0, izq.max() * 1.6)
ax.legend(fontsize=6.8, loc="lower right")
ax.set_title("Calidad del dato de uso de capacidad por subsector", fontsize=8.5, loc="left")
fig.tight_layout()
guardar(fig, "g14_capacidad")

#%% g15 gasto instalado por subsector y tipo
gt = b.pivot_table(index=b.scian3 + " " + b.scian3_nombre, columns="tipo_tratamiento",
                   values="q_instalado_ls", aggfunc="sum", fill_value=0).reindex(
    columns=[t for t in TIPOS_TRAT if t in b.tipo_tratamiento.unique()], fill_value=0)
gt = gt.loc[gt.sum(axis=1).sort_values().index]
fig, ax = plt.subplots(figsize=(9, 5))
izq = np.zeros(len(gt))
for t in gt.columns:
    ax.barh(range(len(gt)), gt[t], left=izq, color=COLOR_TRAT[t], label=corto(t), height=0.7,
            edgecolor=SUPERFICIE, linewidth=1)
    izq += gt[t].to_numpy()
for i, v in enumerate(izq):
    ax.text(v, i, f" {v:.1f} l/s", va="center", fontsize=6.8)
ax.set_yticks(range(len(gt)), gt.index, fontsize=7.2)
ax.set_xlabel("Gasto instalado total (l/s)")
ax.set_xlim(0, izq.max() * 1.15)
ax.grid(axis="x", color=REJILLA, lw=0.6)
ax.legend(fontsize=7, title="Tipo de tratamiento", title_fontsize=7.5, loc="lower right")
ax.set_title("¿Cuánta agua tratan? Gasto instalado por subsector y tipo de tratamiento",
             fontsize=9.5, loc="left")
guardar(fig, "g15_gasto_tipo_subsector")
_ = COLOR_SECTOR  # (sector se codifica por forma; color de sector disponible en comun.py)


#%% ================= Barras del resumen (g16–g22) =================
def barras_h(ax, etiquetas, valores, colores, total, fmt_n="{:g}"):
    y = np.arange(len(valores))
    ax.barh(y, valores, color=colores, height=0.65, edgecolor=SUPERFICIE, linewidth=1)
    for yi, v in zip(y, valores):
        ax.text(v, yi, f"  {fmt_n.format(v)} ({100 * v / total:.0f} %)", va="center",
                fontsize=7.5, color=TINTA)
    ax.set_yticks(y, etiquetas, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, max(valores) * 1.3)
    ax.grid(axis="x", color=REJILLA, lw=0.6)
    ax.set_axisbelow(True)


# g16 tipo y nivel de tratamiento (dos paneles, cada uno con su eje)
fig, axs = plt.subplots(1, 2, figsize=(10, 3.2), gridspec_kw=dict(width_ratios=[1.3, 1]))
vt = b.tipo_tratamiento.value_counts().reindex(TIPOS_TRAT).dropna()
barras_h(axs[0], [corto(t) for t in vt.index], vt.values, [COLOR_TRAT[t] for t in vt.index], len(b))
axs[0].set_title("Tipo de tratamiento", fontsize=9, loc="left")
axs[0].set_xlabel("PTAR")
vn = b.nivel_tratamiento.value_counts().reindex(NIVELES_TRAT).dropna()
vn = vn[vn > 0]
barras_h(axs[1], vn.index, vn.values, [COLOR_NIVEL[t] for t in vn.index], len(b))
axs[1].set_title("Nivel de tratamiento", fontsize=9, loc="left")
axs[1].set_xlabel("PTAR")
fig.suptitle(f"Cómo tratan las {len(b)} PTAR con usuario DENUE", fontsize=10, x=0.01, ha="left")
fig.tight_layout()
guardar(fig, "g16_barras_tipo_nivel")


# g17 / g18 tipo y nivel por subsector (barras apiladas, conteo y proporción)
def apiladas(col, orden, colores, titulo, nombre):
    ct = pd.crosstab(b.scian3 + " " + b.scian3_nombre, b[col]).reindex(columns=orden, fill_value=0)
    ct = ct.loc[:, ct.sum() > 0]
    ct = ct.loc[ct.sum(axis=1).sort_values().index]
    fig, axs = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
    for ax, datos, xlab in [(axs[0], ct, "PTAR"),
                            (axs[1], 100 * ct.div(ct.sum(axis=1), axis=0), "% de las PTAR del subsector")]:
        izq = np.zeros(len(datos))
        for c in datos.columns:
            ax.barh(range(len(datos)), datos[c], left=izq, color=colores[c], height=0.7,
                    label=corto(c), edgecolor=SUPERFICIE, linewidth=1)
            izq += datos[c].to_numpy()
        ax.set_xlabel(xlab)
        ax.grid(axis="x", color=REJILLA, lw=0.6)
        ax.set_axisbelow(True)
    for i, v in enumerate(ct.sum(axis=1)):
        axs[0].text(v, i, f" {v}", va="center", fontsize=7.2)
    axs[1].set_xlim(0, 100)
    axs[0].set_yticks(range(len(ct)), ct.index, fontsize=7.5)
    h, l = axs[1].get_legend_handles_labels()
    fig.legend(h, l, fontsize=7.5, loc="lower center", ncol=len(ct.columns),
               bbox_to_anchor=(0.5, -0.01))
    fig.suptitle(titulo, fontsize=10, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    guardar(fig, nombre)


apiladas("tipo_tratamiento", TIPOS_TRAT, COLOR_TRAT,
         "Qué tratamiento domina en cada industria (subsector SCIAN)", "g17_barras_tipo_subsector")
apiladas("nivel_tratamiento", NIVELES_TRAT, COLOR_NIVEL,
         "Nivel de tratamiento en cada industria (subsector SCIAN)", "g18_barras_nivel_subsector")

# g19 gasto instalado y PTAR por subsector (dos paneles, misma escala de subsectores)
gs = b.groupby(b.scian3 + " " + b.scian3_nombre).agg(q=("q_instalado_ls", "sum"),
                                                     n=("CONSECUTIVO", "count"))
gs = gs.sort_values("q", ascending=False)
fig, axs = plt.subplots(1, 2, figsize=(10, 4.8))
cols_s = [COLOR_SUB[i[:3]] for i in gs.index]
barras_h(axs[0], gs.index, gs.q.values, cols_s, gs.q.sum(), fmt_n="{:.1f} l/s")
axs[0].set_title("Gasto instalado (l/s)", fontsize=9, loc="left")
barras_h(axs[1], [""] * len(gs), gs.n.values, cols_s, gs.n.sum())
axs[1].set_title("Número de PTAR", fontsize=9, loc="left")
fig.suptitle("Cuánta agua tratan las PTAR de cada industria (color = subsector)", fontsize=10,
             x=0.01, ha="left")
fig.tight_layout()
guardar(fig, "g19_barras_gasto_subsector")

# g20 uso de capacidad
CAT_USO = [("< 50 %", "#9ecae1"), ("50–90 %", "#4292c6"), ("90–< 100 %", "#08519c"),
           ("Operación = instalado\n(dato probablemente copiado)", GRIS_OTROS),
           ("> 100 % (error)", "#e34948")]
u = b.uso_capacidad_pct
cat = np.select([b.bandera_capacidad == "OPERACION_IGUAL_A_INSTALADO", u > 100, u < 50, u < 90],
                [CAT_USO[3][0], CAT_USO[4][0], CAT_USO[0][0], CAT_USO[1][0]], CAT_USO[2][0])
vc_u = pd.Series(cat).value_counts().reindex([c for c, _ in CAT_USO], fill_value=0)
fig, ax = plt.subplots(figsize=(8, 3.2))
barras_h(ax, vc_u.index, vc_u.values, [c for _, c in CAT_USO], len(b))
ax.set_xlabel("PTAR")
ax.set_title("Uso de capacidad (gasto de operación / instalado)", fontsize=9.5, loc="left")
guardar(fig, "g20_barras_uso_capacidad")

# g21 distancia por rangos y método
RANGOS = [(0, 0.1, "≤ 100 m"), (0.1, 0.5, "100–500 m"), (0.5, 1, "0.5–1 km"),
          (1, 5, "1–5 km"), (5, 10, "5–10 km"), (10, 1e9, "> 10 km")]
b["rango_dist"] = pd.cut(b.dist_ptar_denue_km, [r[0] for r in RANGOS] + [1e9],
                         labels=[r[2] for r in RANGOS], include_lowest=True, right=True)
cd = pd.crosstab(b.rango_dist, b.metodo_asignacion).reindex(
    index=[r[2] for r in RANGOS], columns=METODOS, fill_value=0)
fig, ax = plt.subplots(figsize=(8, 3.4))
izq = np.zeros(len(cd))
for m in METODOS:
    ax.barh(range(len(cd)), cd[m], left=izq, color=COLOR_METODO[m], label=m, height=0.65,
            edgecolor=SUPERFICIE, linewidth=1)
    izq += cd[m].to_numpy()
for i, v in enumerate(izq):
    ax.text(v, i, f"  {v:g} ({100 * v / len(b):.0f} %)", va="center", fontsize=7.5)
ax.set_yticks(range(len(cd)), cd.index, fontsize=8)
ax.invert_yaxis()
ax.set_xlim(0, izq.max() * 1.3)
ax.set_xlabel("PTAR")
ax.grid(axis="x", color=REJILLA, lw=0.6)
ax.set_axisbelow(True)
ax.legend(fontsize=7, title="Método de asignación", title_fontsize=7.5, loc="lower right")
ax.set_title("Distancia entre la PTAR y el establecimiento que potencialmente trata",
             fontsize=9.5, loc="left")
guardar(fig, "g21_barras_distancia")

# g22 concentración por clase
conc = pd.read_csv(TABLAS / "concentracion_clase6.csv", encoding="utf-8-sig", dtype={"codigo": str})
conc = conc.sort_values("razon_vs_industria")
fig, ax = plt.subplots(figsize=(9, 4.3))
y = np.arange(len(conc))
ax.barh(y, conc.razon_vs_industria, color=[COLOR_SUB[c[:3]] for c in conc.codigo], height=0.65,
        edgecolor=SUPERFICIE, linewidth=1)
for yi, (v, n_) in enumerate(zip(conc.razon_vs_industria, conc.n_ptar)):
    ax.text(v, yi, f"  {v:.2f}  ({n_} PTAR)", va="center", fontsize=7.2)
for xv, txt in [(0.5, "concentrada ←"), (1, "→ más dispersa")]:
    ax.axvline(xv, color=TINTA_2, ls="--", lw=0.8)
    ax.text(xv, len(conc) - 0.3, f" {txt}", fontsize=7, color=TINTA_2,
            ha="right" if xv == 0.5 else "left")
ax.set_yticks(y, [f"{c} {recorta(n, 50)}" for c, n in zip(conc.codigo, conc.nombre)], fontsize=7.3)
ax.invert_yaxis()
ax.set_xlim(0, conc.razon_vs_industria.max() * 1.35)
ax.set_xlabel("Distancia estándar de sus PTAR / distancia estándar de su industria en la cuenca")
ax.grid(axis="x", color=REJILLA, lw=0.6)
ax.set_axisbelow(True)
ax.set_title("¿Se concentran en alguna zona de la cuenca? Clases SCIAN con 3+ PTAR",
             fontsize=9.5, loc="left")
guardar(fig, "g22_barras_concentracion")
