"""
Paso 6 – Mini informe (EDA) de las PTAR cuyo usuario DENUE pasó la auditoría manual.

Toma de ptar_usuarios_denue.csv las PTAR con estado_final VALIDADO o CORREGIDO_A_MANO y
describe: industria (subsector SCIAN del usuario), distancia PTAR–usuario, distribución en el
territorio, tipo y nivel de tratamiento, y capacidad (gasto instalado vs. de operación).
Tratamiento y capacidad se comparan con el total de PTAR de la cuenca (paso 01b).

Uso:
  python scripts/denue/06_informe_validadas_pdf.py               # solo auditadas
  python scripts/denue/06_informe_validadas_pdf.py --provisional # + ALTA/MEDIA/BAJA/SOLO_NOMBRE
                                                                   sin revisar (marcado en el PDF)
Entradas: data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv (paso 4)
          data/01_porcessed/ptar/ptar_cuenca_2019.csv (paso 1b; gasto instalado, localidad)
Salida  : outputs/01_cruce_ptar_denue/informe_ptar_validadas.pdf
          outputs/01_cruce_ptar_denue/figuras_informe/*.png
"""

#%%
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go


def encontrar_raiz() -> Path:
    try:
        inicio = Path(__file__).resolve().parent
    except NameError:
        inicio = Path.cwd()
    for p in [inicio, *inicio.parents]:
        if (p / "data" / "00_raw").is_dir():
            return p
    raise FileNotFoundError(f"No encontré data/00_raw subiendo desde {inicio}")


ROOT = encontrar_raiz()
sys.path.insert(0, str(ROOT / "scripts" / "denue"))
sys.path.insert(0, str(ROOT / "scripts" / "data_preprocessing"))
from mapas_utils import (CRS_MAPA, agregar_base, agregar_escala_norte,  # noqa: E402
                         extension_con_margen)
from pdf_utils import (CATEGORICA, GRIS_OTROS, REJILLA, SUPERFICIE, TINTA, TINTA_2,  # noqa: E402
                       P, construir_pdf, imagen, tabla)
from reportlab.platypus import PageBreak, Spacer  # noqa: E402

PROVISIONAL = "--provisional" in sys.argv
CRUCE = ROOT / "data" / "01_porcessed" / "cruce_ptar_denue"
CAPAS = ROOT / "data" / "00_raw" / "cuenca_atoyac" / "capas_gpkg"
SALIDA = ROOT / "outputs" / "01_cruce_ptar_denue"
FIG = SALIDA / "figuras_informe"
PDF = SALIDA / ("informe_ptar_validadas_PROVISIONAL.pdf" if PROVISIONAL
                else "informe_ptar_validadas.pdf")
ACEPTADAS = ["VALIDADO", "CORREGIDO_A_MANO"]
SIN_REVISAR = ["ALTA (sin revisar)", "MEDIA (sin revisar)", "BAJA (sin revisar)",
               "SOLO_NOMBRE (sin revisar)"]
AZUL = CATEGORICA[0]
TOP_MAPA = 3   # categorías con color en el mapa (tope validado para dispersión); resto = "Otras"


def clasificar_proceso(txt) -> str:
    """Agrupa el texto libre de PROCESO DE TRATAMIENTO (50 variantes) en tipos."""
    t = str(txt).upper()
    if not isinstance(txt, str) or "NO ESPECIFICADO" in t:
        return "No especificado"
    bio = any(k in t for k in ("BIOL", "LODOS", "ANAEROB", "BIODIGEST", "REACTOR", "SBR",
                               "PERCOLADOR", "HUMEDAL", "LAGUNA", "AEROB"))
    fq = any(k in t for k in ("FISICOQU", "FLOCUL", "COAGUL", "NEUTRALIZ", "OXIDA", "CLORA",
                              "ELECTRO", "PRECIPIT", "FLOTACI", "NANOFILTR", "OSMOSIS",
                              "MEMBRAN", "DESINFEC", "FILTRACI"))
    fis = any(k in t for k in ("SEDIMENT", "CRIBADO", "SÉPTICA", "SEPTICA", "TRAMPA",
                               "DESARENADOR", "TAMIZ", "DECANTA"))
    if "DUAL" in t or (bio and (fq or fis)):
        return "Combinado (biológico + otro)"
    if bio:
        return "Biológico"
    if fq:
        return "Fisicoquímico"
    if fis:
        return "Físico / primario"
    return "Otro"


def num(s):
    return pd.to_numeric(s, errors="coerce")


#%% Datos
b = pd.read_csv(CRUCE / "ptar_usuarios_denue.csv", encoding="utf-8-sig",
                dtype={"final_scian": str, "comentario_revision": str, "final_denue_ID": str})
b["comentario_revision"] = b["comentario_revision"].fillna("")
inv = pd.read_csv(ROOT / "data" / "01_porcessed" / "ptar" / "ptar_cuenca_2019.csv",
                  encoding="utf-8-sig")
b = b.merge(inv[["CONSECUTIVO", "GASTO INSTALADO (l/s)", "LOCALIDAD"]], on="CONSECUTIVO", how="left")
b["tipo_proceso"] = b["PROCESO DE TRATAMIENTO"].map(clasificar_proceso)
b["nivel"] = b["NIVEL DE TRATAMIENTO"].str.strip().str.capitalize()
b["q_inst"] = num(b["GASTO INSTALADO (l/s)"])
b["q_oper"] = num(b["GASTO DE OPERACIÓN (l/s)"])
b["uso_pct"] = 100 * b["q_oper"] / b["q_inst"]
b["subsector"] = np.where(b["subsector_scian"].notna(),
                          b["subsector_scian"].astype("Int64").astype(str) + " " +
                          b["subsector_nombre"].fillna("Otro"), None)

estados_ok = ACEPTADAS + (SIN_REVISAR if PROVISIONAL else [])
v = b[b["estado_final"].isin(estados_ok) & b["final_denue_ID"].notna()].copy()
n_tot, n_v = len(b), len(v)
if n_v == 0:
    sys.exit("No hay PTAR auditadas todavía (estado_final VALIDADO / CORREGIDO_A_MANO). "
             "Llena revision_coincidencias.xlsx y corre 04, o usa --provisional.")
FIG.mkdir(parents=True, exist_ok=True)


def guardar(fig, nombre):
    ruta = FIG / f"{nombre}.png"
    fig.savefig(ruta, dpi=200, facecolor=SUPERFICIE, bbox_inches="tight")
    plt.close(fig)
    return ruta


def ejes_limpios(ax):
    ax.set_facecolor(SUPERFICIE)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="x", color=REJILLA, lw=0.6, zorder=0)


def barras_h(serie: pd.Series, titulo: str, nombre: str, maximo=12):
    c = serie.value_counts()
    if len(c) > maximo:
        c = pd.concat([c.iloc[:maximo - 1], pd.Series({"Otros": c.iloc[maximo - 1:].sum()})])
    c = c.iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 0.32 * len(c) + 0.8), facecolor=SUPERFICIE)
    ax.barh(c.index, c.values, color=[GRIS_OTROS if k == "Otros" else AZUL for k in c.index],
            height=0.7, zorder=3)
    for y, val in enumerate(c.values):
        ax.text(val, y, f"  {val} ({100 * val / c.sum():.0f} %)", va="center", fontsize=7.5,
                color=TINTA)
    ax.set_xlim(0, c.max() * 1.25)
    ax.set_title(titulo, fontsize=9, color=TINTA, loc="left")
    ax.tick_params(axis="y", labelsize=7.5)
    ejes_limpios(ax)
    return guardar(fig, nombre)


def barras_comparadas(col: str, titulo: str, nombre: str, orden=None):
    """% en PTAR auditadas vs. todas las PTAR de la cuenca (dos series → leyenda)."""
    pv = v[col].value_counts(normalize=True) * 100
    pt = b[col].value_counts(normalize=True) * 100
    cats = orden or list(pt.sort_values(ascending=False).index)
    y = np.arange(len(cats))
    fig, ax = plt.subplots(figsize=(7, 0.45 * len(cats) + 0.9), facecolor=SUPERFICIE)
    ax.barh(y + 0.19, [pv.get(c, 0) for c in cats], height=0.36, color=AZUL, zorder=3,
            label=f"PTAR con usuario auditado (n = {n_v})")
    ax.barh(y - 0.19, [pt.get(c, 0) for c in cats], height=0.36, color=GRIS_OTROS, zorder=3,
            label=f"Todas las PTAR de la cuenca (n = {n_tot})")
    for yy, c in zip(y, cats):
        ax.text(pv.get(c, 0), yy + 0.19, f" {pv.get(c, 0):.0f} %", va="center", fontsize=7)
        ax.text(pt.get(c, 0), yy - 0.19, f" {pt.get(c, 0):.0f} %", va="center", fontsize=7,
                color=TINTA_2)
    ax.set_yticks(y, cats, fontsize=7.5)
    ax.invert_yaxis()
    ax.set_xlabel("% de PTAR")
    ax.set_title(titulo, fontsize=9, color=TINTA, loc="left")
    ax.legend(fontsize=7, frameon=False, loc="lower right")
    ejes_limpios(ax)
    return guardar(fig, nombre)


#%% 1. Industria
fig_ind = barras_h(v["subsector"], "PTAR por subsector SCIAN de su usuario DENUE", "industria")
ind = v["subsector"].value_counts().rename_axis("Subsector SCIAN").reset_index(name="PTAR")
ind["%"] = (100 * ind["PTAR"] / n_v).round(1)
ind["Usuarios DENUE distintos"] = ind["Subsector SCIAN"].map(
    v.groupby("subsector")["final_denue_ID"].nunique())
n_estudio = v["en_filtro_estudio"].astype(str).eq("True").sum()

#%% 2. Distancia
d = v["mejor_dist_km"].dropna()
dist_tab = pd.DataFrame({
    "Medida": ["PTAR con distancia", "Media", "Mediana", "Percentil 90", "Máxima",
               "≤ 0.3 km (mismo predio)", "> 1 km"],
    "Valor": [len(d), f"{d.mean():.2f} km", f"{d.median():.3f} km", f"{d.quantile(.9):.2f} km",
              f"{d.max():.2f} km", f"{(d <= 0.3).sum()} ({100 * (d <= 0.3).mean():.0f} %)",
              f"{(d > 1).sum()} ({100 * (d > 1).mean():.0f} %)"]})
fig, ax = plt.subplots(figsize=(7, 2.4), facecolor=SUPERFICIE)
bins = np.logspace(np.log10(max(d.min(), 0.002)), np.log10(d.max() * 1.05), 25)
ax.hist(d.clip(lower=0.002), bins=bins, color=AZUL, edgecolor=SUPERFICIE, lw=1.5, zorder=3)
ax.axvline(d.median(), color=TINTA, lw=1.4)
ax.text(d.median(), ax.get_ylim()[1] * 0.92, f"  mediana {d.median() * 1000:.0f} m",
        fontsize=7.5)
ax.set_xscale("log")
ax.set_xlabel("Distancia PTAR → usuario DENUE (km, escala log)")
ax.set_ylabel("PTAR")
ejes_limpios(ax)
fig_dist = guardar(fig, "distancia")

#%% 3. Territorio
cuenca = gpd.read_file(CAPAS / "caaresa_cuenca_alto_atoyac_21_reg_a.gpkg").to_crs(CRS_MAPA)
cuenca_m = gpd.GeoSeries([cuenca.geometry.union_all()], crs=CRS_MAPA)
municipios = gpd.read_file(CAPAS / "caaresa_division_municipal_20_mun_a.gpkg").to_crs(CRS_MAPA)
vm = v[v["estado_coord"].eq("OK")].copy()
g = gpd.GeoSeries(gpd.points_from_xy(vm["lon"], vm["lat"]), crs="EPSG:4326").to_crs(CRS_MAPA)
vm["x"], vm["y"] = g.x.values, g.y.values
top = v["subsector_nombre"].value_counts().index[:TOP_MAPA].tolist()
vm["cat"] = vm["subsector_nombre"].where(vm["subsector_nombre"].isin(top), "Otras industrias")
ext = extension_con_margen(cuenca_m.total_bounds)
fmap = go.Figure()
agregar_base(fmap, cuenca_m, municipios, ext)
for i, cat in enumerate([*top, "Otras industrias"]):
    s = vm[vm["cat"] == cat]
    otra = cat == "Otras industrias"
    fmap.add_trace(go.Scatter(
        x=s["x"], y=s["y"], mode="markers", name=f"{cat} (n = {len(s)})",
        marker=dict(size=11 if not otra else 9, symbol="circle" if not otra else "circle-open",
                    color=GRIS_OTROS if otra else CATEGORICA[i],
                    line=dict(width=1.5 if not otra else 2,
                              color="white" if not otra else "#898781"))))
agregar_escala_norte(fmap, ext)
xmin, ymin, xmax, ymax = ext
fmap.update_layout(
    legend=dict(x=0.01, y=0.99, bgcolor="rgba(255,255,255,0.9)", bordercolor="#888",
                borderwidth=1, font=dict(size=13)),
    xaxis=dict(range=[xmin, xmax], visible=False, constrain="domain"),
    yaxis=dict(range=[ymin, ymax], visible=False, scaleanchor="x", scaleratio=1),
    plot_bgcolor=SUPERFICIE, paper_bgcolor=SUPERFICIE, width=1000, height=950,
    margin=dict(l=10, r=10, t=10, b=10), font=dict(family="Arial", color=TINTA))
fig_mapa = FIG / "mapa_validadas.png"
fmap.write_image(fig_mapa, scale=2)
terr_est = v["ESTADO"].str.title().value_counts().rename_axis("Estado").reset_index(name="PTAR")
terr_mun = (v.groupby(v["MUNICIPIO"].str.title())
            .agg(PTAR=("CONSECUTIVO", "size"),
                 subsectores=("subsector_nombre", lambda s: ", ".join(
                     f"{k} ({c})" for k, c in s.value_counts().head(3).items())))
            .sort_values("PTAR", ascending=False).head(12).reset_index()
            .rename(columns={"MUNICIPIO": "Municipio", "subsectores": "Subsectores principales"}))

#%% 4. Tratamiento
orden_tipo = ["Biológico", "Fisicoquímico", "Combinado (biológico + otro)", "Físico / primario",
              "Otro", "No especificado"]
fig_tipo = barras_comparadas("tipo_proceso", "Tipo de proceso de tratamiento", "tipo_proceso",
                             [c for c in orden_tipo if c in set(b["tipo_proceso"])])
fig_nivel = barras_comparadas("nivel", "Nivel de tratamiento", "nivel",
                              [c for c in ["Primario", "Secundario", "Terciario", "No especificado"]
                               if c in set(b["nivel"])])
top_sub = v["subsector_nombre"].value_counts().index[:8]
trat = (pd.crosstab(v["subsector_nombre"].where(v["subsector_nombre"].isin(top_sub), "Otras"),
                    v["tipo_proceso"]).reindex(columns=[c for c in orden_tipo if c in
                                                        set(v["tipo_proceso"])], fill_value=0))
trat["Total"] = trat.sum(1)
trat = trat.sort_values("Total", ascending=False).rename_axis("Subsector").reset_index()


#%% 5. Capacidad
def resumen_q(df: pd.DataFrame, etiqueta: str) -> dict:
    return {"Grupo": etiqueta, "PTAR": len(df),
            "Gasto instalado total (l/s)": f"{df['q_inst'].sum():,.1f}",
            "Gasto de operación total (l/s)": f"{df['q_oper'].sum():,.1f}",
            "Mediana instalado (l/s)": f"{df['q_inst'].median():.2f}",
            "Uso global (%)": f"{100 * df['q_oper'].sum() / df['q_inst'].sum():.0f}",
            "Mediana de uso por PTAR (%)": f"{df['uso_pct'].median():.0f}",
            "Operan al 100 % declarado": f"{(df['uso_pct'].round(1) == 100).sum()}"}


cap = pd.DataFrame([resumen_q(v, "Con usuario auditado"), resumen_q(b, "Todas las PTAR")])
cap_sub = (v.groupby("subsector_nombre")
           .agg(PTAR=("CONSECUTIVO", "size"), instalado=("q_inst", "sum"),
                operacion=("q_oper", "sum"), mediana_uso=("uso_pct", "median"))
           .sort_values("instalado", ascending=False).head(10))
cap_sub["uso global (%)"] = (100 * cap_sub["operacion"] / cap_sub["instalado"]).round(0)
cap_sub = cap_sub.round({"instalado": 2, "operacion": 2}).reset_index()
cap_sub[["mediana_uso", "uso global (%)"]] = cap_sub[["mediana_uso", "uso global (%)"]].round(0).astype("Int64")
cap_sub.columns = ["Subsector", "PTAR", "Instalado (l/s)", "Operación (l/s)",
                   "Mediana de uso (%)", "Uso global (%)"]
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.6), facecolor=SUPERFICIE)
q = v["q_inst"].dropna()
axs[0].hist(q, bins=np.logspace(np.log10(q.min()), np.log10(q.max()), 20), color=AZUL,
            edgecolor=SUPERFICIE, lw=1.5, zorder=3)
axs[0].set_xscale("log")
axs[0].set_xlabel("Gasto instalado (l/s, escala log)")
axs[0].set_ylabel("PTAR")
u = v["uso_pct"].dropna().clip(upper=150)
axs[1].hist(u, bins=np.arange(0, 155, 10), color=AZUL, edgecolor=SUPERFICIE, lw=1.5, zorder=3)
axs[1].set_xlabel("Gasto de operación / instalado (%)")
for ax in axs:
    ejes_limpios(ax)
    ax.tick_params(labelsize=7.5)
fig.tight_layout()
fig_cap = guardar(fig, "capacidad")

#%% Notas de la auditoría (rechazadas, descartadas y aceptadas con nota)
notas = b[(b["comentario_revision"].fillna("") != "") &
          (b["estado_final"].isin(["RECHAZADO"]) |
           b["comentario_revision"].str.contains("NOTA|DESCART|grupo empresarial", case=False,
                                                 na=False))]
notas = notas[["CONSECUTIVO", "usuario", "estado_final", "comentario_revision"]]
notas.columns = ["#", "Usuario (inventario)", "Estado", "Nota de la auditoría"]

#%% Documento
pct = 100 * n_v / n_tot
story = [P("PTAR con usuario identificado en el DENUE: análisis exploratorio", "titulo"),
         P("Inventario de PTAR CONAGUA 2019 · cuenca del Alto Atoyac", "centro"), Spacer(1, 8)]
if PROVISIONAL:
    story.append(P("<b>VERSIÓN PROVISIONAL:</b> incluye coincidencias ALTA/MEDIA/BAJA/SOLO "
                   "NOMBRE que aún no se auditan a mano.", "p"))
story += [
    P("Alcance", "h1"),
    P(f"Este informe describe las <b>{n_v}</b> PTAR ({pct:.0f} % de las {n_tot} PTAR de la cuenca) "
      f"cuyo usuario se identificó en el DENUE y pasó la auditoría manual. Corresponden a "
      f"<b>{v['id_usuario'].nunique()}</b> usuarios del inventario y "
      f"<b>{v['final_denue_ID'].nunique()}</b> establecimientos DENUE distintos (un usuario puede "
      f"tener varias plantas). <b>{n_estudio}</b> son de actividades del estudio (alimentos, "
      f"textil, salud, residuos, agropecuario). Es una muestra, no un censo: las PTAR sin usuario "
      f"identificado (empresas cerradas o renombradas, sin coordenadas, fuera de los sectores "
      f"descargados) pueden tener otra composición. Por eso tratamiento y capacidad se comparan "
      f"con el total de PTAR de la cuenca."),
    P("1. ¿De qué industria son?", "h1"),
    P(f"Subsector SCIAN oficial del establecimiento DENUE asignado como usuario. Los tres "
      f"principales: " + ", ".join(f"{r['Subsector SCIAN']} ({r['%']} %)"
                                   for _, r in ind.head(3).iterrows()) + "."),
    imagen(fig_ind, 15), Spacer(1, 4), tabla(ind, [8, 2, 2, 4]),
    P("2. Distancia entre la PTAR y su usuario", "h1"),
    P("Distancia de gran círculo entre las coordenadas de la PTAR (inventario) y las del "
      "establecimiento DENUE. Distancias pequeñas indican que la planta está dentro del predio "
      "del usuario; las de varios kilómetros suelen deberse a coordenadas imprecisas del "
      "inventario o a otra sede de la misma empresa (ver notas de la auditoría)."),
    tabla(dist_tab, [6, 4]), Spacer(1, 4), imagen(fig_dist, 16),
    P("3. Distribución en el territorio", "h1"),
    P(f"Se muestran con color los {TOP_MAPA} subsectores más frecuentes; el resto, en gris hueco. "
      f"{n_v - len(vm)} PTAR auditadas no tienen coordenadas válidas en el inventario y no "
      f"aparecen en el mapa."),
    imagen(fig_mapa, 13.5), tabla(terr_est, [6, 3]), Spacer(1, 4), tabla(terr_mun, [4.5, 1.5, 10]),
    PageBreak(),
    P("4. Tratamiento", "h1"),
    P("El inventario describe el proceso en texto libre (50 variantes). Se agrupó en tipos: "
      "<b>biológico</b> (lodos activados, anaerobio, biodigestor, reactor biológico…), "
      "<b>fisicoquímico</b> (floculación, coagulación, neutralización, filtración, cloración…), "
      "<b>combinado</b> (biológico más otra etapa, o «dual»), <b>físico/primario</b> "
      "(sedimentación, cribado, fosa séptica, trampa de grasas) y <b>no especificado</b>."),
    imagen(fig_tipo, 15), imagen(fig_nivel, 15),
    P("Tipo de tratamiento por subsector del usuario", "h2"),
    tabla(trat, [4.6] + [11.4 / (len(trat.columns) - 1)] * (len(trat.columns) - 1)),
    PageBreak(),
    P("5. Capacidad", "h1"),
    P("El inventario reporta el gasto (caudal) instalado y el de operación en l/s. El uso es "
      "operación / instalado. Un uso de exactamente 100 % es frecuente porque muchas plantas "
      "declaran el mismo valor en ambos campos: conviene leerlo como «sin dato de holgura» más "
      "que como plantas saturadas."),
    tabla(cap, [3.2, 1.2, 2.2, 2.2, 2, 1.6, 2, 2]), Spacer(1, 4), imagen(fig_cap, 16),
    P("Capacidad por subsector (10 con mayor gasto instalado)", "h2"),
    tabla(cap_sub, [5, 1.4, 2.4, 2.4, 2.4, 2.4]),
]
if len(notas):
    story += [P("6. Notas de la auditoría", "h1"),
              P("Coincidencias rechazadas o descartadas (quedan registradas aunque no entran al "
                "análisis) y aceptadas con alguna salvedad."),
              tabla(notas, [1, 5, 2.6, 7.4], larga=True)]
story.append(P("Fuente: inventario de PTAR CONAGUA 2019; INEGI, DENUE; cruce y auditoría en "
               "scripts/denue/ (ver README).", "nota"))
construir_pdf(PDF, story, "PTAR con usuario identificado – EDA",
              "PTAR con usuario DENUE identificado · cuenca del Alto Atoyac")
print(f"{n_v} PTAR ({pct:.0f} %) -> {PDF.relative_to(ROOT)}")
