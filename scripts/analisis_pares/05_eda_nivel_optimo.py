"""
Paso 5 – EDA a fondo en el nivel SCIAN que mejor describe el tratamiento.

1) Elige el nivel (6, 5, 4, 3 o 2 dígitos) con dos criterios, para tres variables
   (tipo de tratamiento, nivel de tratamiento y cuerpo receptor):
   - U corregido: coeficiente de incertidumbre U(Y|SCIAN) = qué fracción de la entropía de Y
     explica el código, menos lo que explicaría un agrupamiento al azar con los mismos tamaños
     de grupo (media de 999 permutaciones), escalado a [.., 1]. Corrige la ventaja trivial de
     los niveles finos (muchos grupos de 1 PTAR "explican" todo).
   - Acierto dejando una fuera: se predice la Y de cada PTAR con la categoría más frecuente de
     las OTRAS PTAR de su grupo; si está sola, con el nivel inmediato superior.
   - Cobertura: % de PTAR que caen en grupos de 3+ PTAR (sin eso no hay qué describir).
   El nivel óptimo es el de mayor U corregido promedio entre los niveles con cobertura ≥ 80 %
   (desempate: mayor acierto). A 6 dígitos el U corregido suele ser el más alto, pero casi
   todos los grupos son de 1–2 PTAR.

2) En ese nivel explora variables nuevas: cuerpo receptor, tamaño del establecimiento
   (estrato), gasto instalado, distancia a ríos, y la asociación entre todas (V de Cramér con
   p por permutación). Hace un perfil de una página por grupo con 3+ PTAR.

Entradas: data/02_analisis_pares/base_pares_ptar_denue.csv, capas de la cuenca
Salidas : outputs/02_analisis_pares/tablas/eda_*.csv
          outputs/02_analisis_pares/figuras/e*.png
"""

#%%
import json
import math
import os

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from comun import (CAPAS, CATEGORICA, COLOR_NIVEL, COLOR_RECEPTOR, COLOR_TRAT, CRS_MAPA,
                   ESTRATOS, GRIS_OTROS, NIVELES, NIVELES_TRAT, NOMBRE_NIVEL, RECEPTORES,
                   REJILLA, SECUENCIAL, SUPERFICIE, TABLAS, TINTA, TINTA_2, TIPOS_TRAT,
                   cargar_base, dibujar_base, guardar, modo, puntos)

N_PERM = int(os.environ.get("N_PERM", 999))   # permutaciones (bajar solo para pruebas)
MIN_PERFIL = 3
MIN_COBERTURA = 80   # % de PTAR que deben quedar en grupos de 3+ para que el nivel sea describible
rng = np.random.default_rng(2026)
b = cargar_base()
RESPUESTAS = {"tipo_tratamiento": "Tipo de tratamiento", "nivel_tratamiento": "Nivel de tratamiento",
              "receptor_tipo": "Cuerpo receptor"}
corto = lambda t: str(t).replace("Combinado (biológico + otro)", "Combinado")  # noqa: E731


#%% 1) ¿Qué nivel describe mejor?
def tabla(x, y):
    """Tabla de contingencia rápida (numpy) para las permutaciones."""
    xc, xu = pd.factorize(np.asarray(x))
    yc, yu = pd.factorize(np.asarray(y))
    return np.bincount(xc * len(yu) + yc, minlength=len(xu) * len(yu)).reshape(len(xu), len(yu))


def _h(c):
    p = c[c > 0] / c.sum()
    return float(-(p * np.log(p)).sum())


def u_coef(x, y):
    """U(Y|X) = (H(Y) - H(Y|X)) / H(Y)."""
    ct = tabla(x, y)
    hy = _h(ct.sum(0))
    if hy == 0:
        return np.nan
    n = ct.sum()
    hyx = sum(f.sum() / n * _h(f) for f in ct)
    return (hy - hyx) / hy


def acierto_loo(d, n, col):
    ok = []
    for i, r in d.iterrows():
        for nn in [m for m in NIVELES if m <= n]:   # cae al nivel superior si está sola
            otros = d[(d[f"scian{nn}"] == r[f"scian{nn}"]) & (d.index != i)][col]
            if len(otros):
                ok.append(otros.value_counts().index[0] == r[col])
                break
        else:
            ok.append(d.drop(i)[col].value_counts().index[0] == r[col])
    return float(np.mean(ok))


filas = []
for col, nom in RESPUESTAS.items():
    d = b[b[col] != "No especificado"]
    for n in NIVELES:
        x, y = d[f"scian{n}"].to_numpy(), d[col].to_numpy()
        u = u_coef(x, y)
        perm = np.array([u_coef(x, rng.permutation(y)) for _ in range(N_PERM)])
        e_u = perm.mean()
        vc = pd.Series(x).value_counts()
        filas.append({
            "variable": nom, "nivel": n, "n_ptar": len(d), "n_grupos": len(vc),
            "pct_ptar_en_grupos_3mas": round(100 * vc[vc >= 3].sum() / len(d), 1),
            "U": round(u, 3), "U_azar": round(e_u, 3),
            "U_corregido": round((u - e_u) / (1 - e_u), 3),
            "p_permutacion": round((1 + (perm >= u).sum()) / (N_PERM + 1), 3),
            "acierto_loo": round(acierto_loo(d.reset_index(drop=True), n, col), 3),
            "acierto_base": round(d[col].value_counts(normalize=True).iloc[0], 3),
        })
niv = pd.DataFrame(filas)
niv.to_csv(TABLAS / "eda_nivel_optimo.csv", index=False, encoding="utf-8-sig")
prom = niv.groupby("nivel")[["U_corregido", "acierto_loo", "pct_ptar_en_grupos_3mas"]].mean()
describibles = prom[prom.pct_ptar_en_grupos_3mas >= MIN_COBERTURA]
N_OPT = int(describibles.sort_values(["U_corregido", "acierto_loo"], ascending=False).index[0])
prom.round(3).to_csv(TABLAS / "eda_nivel_optimo_promedios.csv", encoding="utf-8-sig")
print(niv.to_string())
print(f"\nNivel óptimo: {N_OPT} dígitos ({NOMBRE_NIVEL[N_OPT]})")
G, GN = f"scian{N_OPT}", f"scian{N_OPT}_nombre"
(TABLAS / "eda_nivel_optimo.json").write_text(json.dumps({"nivel": N_OPT}), encoding="utf-8")

fig, axs = plt.subplots(1, 3, figsize=(13, 3.9))
cob = prom.sort_index()
axs[2].bar(range(len(cob)), cob.pct_ptar_en_grupos_3mas, color=GRIS_OTROS, width=0.6)
for i, v in enumerate(cob.pct_ptar_en_grupos_3mas):
    axs[2].text(i, v, f"{v:.0f} %", ha="center", va="bottom", fontsize=7)
axs[2].axhline(MIN_COBERTURA, color=TINTA, ls="--", lw=0.8)
axs[2].text(-0.4, MIN_COBERTURA + 2, f"mínimo {MIN_COBERTURA} %", fontsize=7)
axs[2].set_ylim(0, 110)
for k, (col, nom) in enumerate(RESPUESTAS.items()):
    q = niv[niv.variable == nom].sort_values("nivel")
    x = np.arange(len(q)) + (k - 1) * 0.26
    c = CATEGORICA[k]
    axs[0].bar(x, q.U_corregido, width=0.24, color=c, label=nom)
    axs[1].bar(x, q.acierto_loo, width=0.24, color=c, label=nom)
    axs[1].scatter(x, q.acierto_base, marker="_", s=120, color=TINTA, zorder=4,
                   label="Acierto sin SCIAN (categoría más común)" if k == 0 else None)
for ax, tit in [(axs[0], "U corregido por azar (más alto = el SCIAN explica más)"),
                (axs[1], "Acierto al predecir cada PTAR por su grupo (dejando una fuera)"),
                (axs[2], "% de PTAR en grupos con 3+ PTAR (describibles)")]:
    ax.set_xticks(range(len(NIVELES)), [f"{n} díg." for n in sorted(NIVELES)])
    ax.axhline(0, color=TINTA_2, lw=0.6)
    ax.grid(axis="y", color=REJILLA, lw=0.6)
    ax.set_axisbelow(True)
    ax.set_title(tit, fontsize=8.5, loc="left")
    xo = sorted(NIVELES).index(N_OPT)
    ax.axvspan(xo - 0.45, xo + 0.45, color=CATEGORICA[0], alpha=0.07, zorder=0)
axs[1].legend(fontsize=6.8, loc="lower left")
fig.suptitle(f"¿En qué nivel SCIAN se describe mejor el tratamiento? Óptimo: {N_OPT} dígitos "
             f"(sombreado) = mayor U corregido con ≥ {MIN_COBERTURA} % de PTAR en grupos de 3+",
             fontsize=10, x=0.01, ha="left")
fig.tight_layout()
guardar(fig, "e01_nivel_optimo")

#%% 2) Variables nuevas: distancia a ríos y tamaño
cuenca = gpd.read_file(CAPAS / "caaresa_cuenca_alto_atoyac_21_reg_a.gpkg").to_crs(CRS_MAPA)
rios = gpd.read_file(CAPAS / "caaresa_red_hidro_digital_06_reg_l.gpkg").to_crs(CRS_MAPA)
rios = gpd.clip(rios, cuenca.buffer(5000))
atoyac = rios[rios["nombre"].astype(str).str.contains("Atoyac", case=False)].union_all()
mayores = rios[rios["orden"] >= 4].union_all()
g = puntos(b)
b["dist_rio_mayor_km"] = (g.geometry.distance(mayores) / 1000).round(2).values
b["dist_rio_atoyac_km"] = (g.geometry.distance(atoyac) / 1000).round(2).values
b["tamano"] = pd.cut(b.estrato.map({e: i for i, e in enumerate(ESTRATOS)}), [-1, 3, 5, 6],
                     labels=["≤ 50 personas", "51–250 personas", "251+ personas"]).astype(str)
b["q_terciles"] = pd.qcut(b.q_instalado_ls, 3, labels=["Gasto bajo", "Gasto medio", "Gasto alto"]).astype(str)
b["grupo"] = b[G] + " " + b[GN]
cortes_q = b.q_instalado_ls.quantile([1 / 3, 2 / 3]).round(2).tolist()
b[["CONSECUTIVO", G, GN, "tipo_tratamiento", "nivel_tratamiento", "receptor_tipo", "tamano",
   "q_instalado_ls", "q_terciles", "dist_rio_mayor_km", "dist_rio_atoyac_km"]].to_csv(
    TABLAS / "eda_variables_ptar.csv", index=False, encoding="utf-8-sig")


#%% 3) Asociaciones (V de Cramér corregida, p por permutación)
def cramer_v(x, y):
    ct = tabla(x, y)
    n = ct.sum()
    if min(ct.shape) < 2:
        return np.nan
    esp = ct.sum(1, keepdims=True) * ct.sum(0, keepdims=True) / n
    chi2 = ((ct - esp) ** 2 / esp).sum()
    r, k = ct.shape
    phi2 = max(0, chi2 / n - (k - 1) * (r - 1) / (n - 1))
    rc, kc = r - (r - 1) ** 2 / (n - 1), k - (k - 1) ** 2 / (n - 1)
    den = min(kc - 1, rc - 1)
    return math.sqrt(phi2 / den) if den > 0 else np.nan


VARS = {"grupo": f"Grupo SCIAN ({N_OPT} díg.)", "scian2": "Sector", "tipo_tratamiento": "Tipo",
        "nivel_tratamiento": "Nivel", "receptor_tipo": "Receptor", "tamano": "Tamaño (personal)",
        "q_terciles": "Gasto instalado (terciles)"}
nv = list(VARS)
V = pd.DataFrame(np.nan, index=nv, columns=nv)
P = V.copy()
for i, a in enumerate(nv):
    for c in nv[i + 1:]:
        d = b[(b[a] != "No especificado") & (b[c] != "No especificado")]
        v = cramer_v(d[a], d[c])
        perm = np.array([cramer_v(d[a].to_numpy(), rng.permutation(d[c].to_numpy()))
                         for _ in range(N_PERM)])
        p = (1 + (perm >= v).sum()) / (N_PERM + 1)
        V.loc[a, c] = V.loc[c, a] = round(v, 3)
        P.loc[a, c] = P.loc[c, a] = round(p, 3)
asoc = (V.stack().rename("V_cramer").to_frame().join(P.stack().rename("p_perm"))
        .reset_index().rename(columns={"level_0": "var_1", "level_1": "var_2"}))
asoc = asoc[asoc.var_1 < asoc.var_2].assign(var_1=lambda d: d.var_1.map(VARS),
                                             var_2=lambda d: d.var_2.map(VARS))
asoc.sort_values("V_cramer", ascending=False).to_csv(TABLAS / "eda_asociaciones.csv",
                                                     index=False, encoding="utf-8-sig")

fig, ax = plt.subplots(figsize=(7, 5.6))
m = np.ma.masked_invalid(V.to_numpy(dtype=float))
ax.imshow(m, cmap=SECUENCIAL, vmin=0, vmax=max(0.6, np.nanmax(V.to_numpy(dtype=float))))
for i in range(len(nv)):
    for j in range(len(nv)):
        if i != j and not np.isnan(V.iat[i, j]):
            p = P.iat[i, j]
            est = "**" if p < 0.01 else "*" if p < 0.05 else ""
            ax.text(j, i, f"{V.iat[i, j]:.2f}{est}", ha="center", va="center", fontsize=7.5,
                    color="white" if V.iat[i, j] > 0.4 else TINTA)
ax.set_xticks(range(len(nv)), [VARS[v] for v in nv], rotation=35, ha="right", fontsize=7.5)
ax.set_yticks(range(len(nv)), [VARS[v] for v in nv], fontsize=7.5)
for s in ax.spines.values():
    s.set_visible(False)
ax.set_title("Asociación entre variables (V de Cramér corregida; * p<0.05, ** p<0.01 por "
             "permutación)", fontsize=8.5, loc="left")
guardar(fig, "e02_asociaciones")


#%% 4) Cruces en el nivel óptimo
def heat(ct, titulo, nombre, ancho=None, xrot=35):
    ct = ct.loc[ct.sum(axis=1).sort_values(ascending=False).index]
    ct = ct.loc[:, ct.sum() > 0]
    fig, ax = plt.subplots(figsize=(ancho or 3 + 0.9 * ct.shape[1], 0.9 + 0.3 * len(ct)))
    vmax = ct.to_numpy().max()
    ax.imshow(np.ma.masked_equal(ct.to_numpy(dtype=float), 0), cmap=SECUENCIAL, vmin=0,
              vmax=vmax, aspect="auto")
    for i in range(ct.shape[0]):
        for j in range(ct.shape[1]):
            if ct.iat[i, j]:
                ax.text(j, i, ct.iat[i, j], ha="center", va="center", fontsize=7,
                        color="white" if ct.iat[i, j] > 0.55 * vmax else TINTA)
    ax.set_xticks(range(ct.shape[1]), [corto(c) for c in ct.columns], rotation=xrot,
                  ha="right" if xrot else "center", fontsize=7.2)
    ax.set_yticks(range(len(ct)), [str(i)[:55] for i in ct.index], fontsize=7)
    ax.set_xticks(np.arange(-.5, ct.shape[1]), minor=True)
    ax.set_yticks(np.arange(-.5, ct.shape[0]), minor=True)
    ax.grid(which="minor", color=SUPERFICIE, lw=1.5)
    ax.tick_params(which="minor", length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(titulo, fontsize=9, loc="left")
    guardar(fig, nombre)


heat(pd.crosstab(b.grupo, b.receptor_tipo).reindex(columns=RECEPTORES, fill_value=0),
     f"PTAR por grupo SCIAN ({N_OPT} díg.) y cuerpo receptor", "e03_grupo_receptor")
heat(pd.crosstab(b.grupo, b.tamano), f"PTAR por grupo SCIAN ({N_OPT} díg.) y tamaño del "
     "establecimiento", "e04_grupo_tamano", xrot=0)
heat(pd.crosstab(b.tipo_tratamiento, b.receptor_tipo).reindex(index=TIPOS_TRAT,
                                                              columns=RECEPTORES, fill_value=0),
     "¿A dónde descarga cada tipo de tratamiento?", "e05_tipo_receptor")
heat(pd.crosstab(b.tipo_tratamiento, b.tamano).reindex(index=TIPOS_TRAT, fill_value=0),
     "Tipo de tratamiento según tamaño del establecimiento", "e06_tipo_tamano", xrot=0)
heat(pd.crosstab(b.nivel_tratamiento, b.receptor_tipo).reindex(
    index=NIVELES_TRAT, columns=RECEPTORES, fill_value=0),
     "Nivel de tratamiento según cuerpo receptor", "e07_nivel_receptor")

# gasto y distancia a ríos por grupo
orden = b.groupby("grupo").q_instalado_ls.median().sort_values().index
fig, axs = plt.subplots(1, 2, figsize=(11, 0.9 + 0.3 * len(orden)), sharey=True)
for i, gr in enumerate(orden):
    d = b[b.grupo == gr]
    jit = rng.uniform(-0.2, 0.2, len(d))
    for ax, col in [(axs[0], "q_instalado_ls"), (axs[1], "dist_rio_atoyac_km")]:
        ax.scatter(d[col].clip(lower=0.005), i + jit, c=d.tipo_tratamiento.map(COLOR_TRAT),
                   s=22, edgecolors="white", linewidths=0.5, zorder=3)
        med = d[col].median()
        ax.plot([max(med, 0.005)] * 2, [i - 0.35, i + 0.35], color=TINTA, lw=1.4, zorder=4)
axs[0].set_xscale("log")
axs[0].set_xlabel("Gasto instalado (l/s, escala log)")
axs[1].set_xlabel("Distancia de la PTAR al río Atoyac (km)")
axs[0].set_yticks(range(len(orden)), [o[:50] for o in orden], fontsize=7)
for ax in axs:
    ax.grid(axis="x", color=REJILLA, lw=0.6)
    ax.set_axisbelow(True)
fig.legend(handles=[Patch(color=COLOR_TRAT[t], label=corto(t)) for t in TIPOS_TRAT
                    if (b.tipo_tratamiento == t).any()],
           loc="lower center", ncol=6, fontsize=7, bbox_to_anchor=(0.5, -0.02))
fig.suptitle(f"Tamaño de la planta y cercanía al Atoyac por grupo SCIAN ({N_OPT} díg.); "
             "color = tipo; raya = mediana", fontsize=9.5, x=0.01, ha="left")
fig.tight_layout(rect=(0, 0.05, 1, 1))
guardar(fig, "e08_gasto_y_atoyac_grupo")

# gasto según tipo y nivel
fig, axs = plt.subplots(1, 2, figsize=(10, 3.6))
for ax, col, orden_c, colores in [(axs[0], "tipo_tratamiento", TIPOS_TRAT, COLOR_TRAT),
                                  (axs[1], "nivel_tratamiento", NIVELES_TRAT, COLOR_NIVEL)]:
    cats = [c for c in orden_c if (b[col] == c).any()]
    for i, c in enumerate(cats):
        d = b[b[col] == c].q_instalado_ls.clip(lower=0.005)
        ax.scatter(d, i + rng.uniform(-0.2, 0.2, len(d)), color=colores[c], s=20,
                   edgecolors="white", linewidths=0.5)
        ax.plot([d.median()] * 2, [i - 0.35, i + 0.35], color=TINTA, lw=1.4)
        ax.text(d.max() * 1.3, i, f"mediana {d.median():.2f} l/s (n={len(d)})", va="center",
                fontsize=6.8)
    ax.set_yticks(range(len(cats)), [corto(c) for c in cats], fontsize=7.5)
    ax.set_xscale("log")
    ax.set_xlim(right=b.q_instalado_ls.max() * 40)
    ax.set_xlabel("Gasto instalado (l/s, log)")
    ax.grid(axis="x", color=REJILLA, lw=0.6)
    ax.invert_yaxis()
axs[0].set_title("Por tipo de tratamiento", fontsize=8.5, loc="left")
axs[1].set_title("Por nivel de tratamiento", fontsize=8.5, loc="left")
fig.suptitle("¿Las plantas grandes tratan distinto?", fontsize=10, x=0.01, ha="left")
fig.tight_layout()
guardar(fig, "e09_gasto_tipo_nivel")


#%% 5) Perfil por grupo (nivel óptimo, grupos con 3+ PTAR)
def barras(ax, serie, orden_c, colores, titulo):
    vc = serie.value_counts().reindex(orden_c).dropna()
    vc = vc[vc > 0]
    ax.barh(range(len(vc)), vc.values, color=[colores[k] for k in vc.index], height=0.65)
    for i, v in enumerate(vc.values):
        ax.text(v, i, f" {int(v)}", va="center", fontsize=7)
    ax.set_yticks(range(len(vc)), [corto(k) for k in vc.index], fontsize=7)
    ax.invert_yaxis()
    ax.set_xlim(0, vc.max() * 1.35)
    ax.set_xticks([])
    ax.set_title(titulo, fontsize=8, loc="left")
    for s in ("bottom",):
        ax.spines[s].set_visible(False)


perfiles = []
grupos = b.grupo.value_counts()
grupos = grupos[grupos >= MIN_PERFIL].index.tolist()
gp = puntos(b)
gp["x"], gp["y"] = gp.geometry.x, gp.geometry.y
COLOR_TAM = {"≤ 50 personas": "#9ecae1", "51–250 personas": "#4292c6", "251+ personas": "#08519c"}
for k, gr in enumerate(grupos):
    d = b[b.grupo == gr]
    dg = gp[b.grupo == gr]
    trat, trat_p = modo(d.tipo_tratamiento)
    rec, rec_p = modo(d.receptor_tipo)
    perfiles.append({
        "grupo": gr, "n_ptar": len(d), "n_usuarios": d.id_usuario.nunique(),
        "tipo_dominante": trat, "pct_tipo": trat_p,
        "nivel_dominante": modo(d.nivel_tratamiento)[0],
        "pct_secundario": round(100 * (d.nivel_tratamiento == "Secundario").mean(), 1),
        "receptor_dominante": rec, "pct_receptor": rec_p,
        "pct_descarga_a_cuerpo_de_agua": round(100 * d.descarga_a_cuerpo_de_agua.mean(), 1),
        "pct_251mas_personas": round(100 * (d.tamano == "251+ personas").mean(), 1),
        "q_instalado_total_ls": round(d.q_instalado_ls.sum(), 2),
        "q_mediana_ls": round(d.q_instalado_ls.median(), 2),
        "dist_atoyac_mediana_km": round(d.dist_rio_atoyac_km.median(), 2),
        "clases_6dig": "; ".join(sorted(set(d.scian6 + " " + d.scian6_nombre))),
        "procesos_originales": "; ".join(d["ptar_PROCESO DE TRATAMIENTO"].fillna("NE")
                                         .value_counts().index[:5]),
    })
    alto_lista = max(2.2, 0.2 * len(d))
    alto_clases = max(1.8, 0.22 * d.scian6.nunique() + 0.6)
    fig = plt.figure(figsize=(11, 3.6 + alto_clases + alto_lista), layout="constrained")
    f_sup, f_med, f_inf = fig.subfigures(3, 1, height_ratios=[3.6, alto_clases, alto_lista])
    a_sup = f_sup.subplots(1, 4, width_ratios=[1.4, 1, 1, 1.1])
    ax = a_sup[0]
    dibujar_base(ax, municipios=False)
    ax.scatter(gp.x, gp.y, s=4, c=GRIS_OTROS, linewidths=0, zorder=4)
    ax.scatter(dg.x, dg.y, s=40, c=d.tipo_tratamiento.map(COLOR_TRAT), edgecolors="white",
               linewidths=0.7, zorder=6)
    ax.set_title("Ubicación (color = tipo)", fontsize=8, loc="left")
    barras(a_sup[1], d.tipo_tratamiento, TIPOS_TRAT, COLOR_TRAT, "Tipo")
    barras(a_sup[2], d.nivel_tratamiento, NIVELES_TRAT, COLOR_NIVEL, "Nivel")
    barras(a_sup[3], d.receptor_tipo, RECEPTORES, COLOR_RECEPTOR, "Receptor")
    a_med = f_med.subplots(1, 2, width_ratios=[1, 2.2])
    barras(a_med[0], d.tamano, list(COLOR_TAM), COLOR_TAM, "Tamaño (personal)")
    clases = d.scian6 + " " + d.scian6_nombre.str.slice(0, 55)
    col6 = {c: TINTA_2 for c in clases.value_counts().index}
    barras(a_med[1], clases, list(col6), col6, "Clases SCIAN (6 díg.)")
    ax = f_inf.subplots()
    dd = d.sort_values("q_instalado_ls")
    ax.barh(range(len(dd)), dd.q_instalado_ls, color=dd.tipo_tratamiento.map(COLOR_TRAT), height=0.7)
    ax.set_xscale("log")
    ax.set_yticks(range(len(dd)), [f"{c} {u[:45]}  ·  {p_[:30] if isinstance(p_, str) else 'NE'}"
                                   for c, u, p_ in zip(dd.CONSECUTIVO, dd.usuario,
                                                       dd["ptar_PROCESO DE TRATAMIENTO"])],
                  fontsize=6.5)
    ax.set_xlabel("Gasto instalado (l/s, log)", fontsize=7)
    ax.grid(axis="x", color=REJILLA, lw=0.5)
    ax.set_title("Cada PTAR: CONSECUTIVO usuario · proceso declarado (color = tipo)", fontsize=8,
                 loc="left")
    fig.suptitle(f"{gr} — {len(d)} PTAR; dominante: {corto(trat)} ({trat_p:.0f} %); "
                 f"{perfiles[-1]['pct_descarga_a_cuerpo_de_agua']:.0f} % descarga a cuerpo de agua",
                 fontsize=10, x=0.01, ha="left")
    guardar(fig, f"e10_perfil_{d[G].iloc[0]}")
pd.DataFrame(perfiles).to_csv(TABLAS / "eda_perfiles_grupo.csv", index=False, encoding="utf-8-sig")

# Variación dentro de cada grupo: ¿las clases de 6 dígitos tratan distinto?
dentro = []
for gr in grupos:
    d = b[b.grupo == gr]
    if d.scian6.nunique() > 1:
        sub = d[d.tipo_tratamiento != "No especificado"]
        dentro.append({"grupo": gr, "n_clases": d.scian6.nunique(),
                       "U_tipo_por_clase": round(u_coef(sub.scian6, sub.tipo_tratamiento), 3)
                       if sub.tipo_tratamiento.nunique() > 1 else 0.0})
pd.DataFrame(dentro).to_csv(TABLAS / "eda_variacion_dentro_grupo.csv", index=False,
                            encoding="utf-8-sig")
print(f"Perfiles: {len(grupos)} grupos con {MIN_PERFIL}+ PTAR; terciles de gasto: {cortes_q}")
