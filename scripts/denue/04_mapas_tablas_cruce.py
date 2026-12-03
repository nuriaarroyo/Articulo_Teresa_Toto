"""
Paso 4 – Mapas, tabla resultante y tablas resumen del cruce PTAR ↔ DENUE.

Entradas: data/01_porcessed/ptar/ptar_cuenca_2019.csv (paso 01b)
          data/01_porcessed/cruce_ptar_denue/resumen_ptar.csv, candidatos.csv
          data/01_porcessed/cruce_ptar_denue/revision_coincidencias.xlsx (si ya existe: se
          conservan las columnas 'validacion' y 'comentario' que se llenaron a mano)
          capas de cuenca y municipios (data/00_raw/cuenca_atoyac/capas_gpkg/)

Salidas
  data/01_porcessed/cruce_ptar_denue/
    revision_coincidencias.xlsx  libro de revisión (ver revision_excel.py):
                              llenar 'validacion' con SI / NO (y 'comentario').
                              Al volver a correr NO se pierde lo ya llenado.
    ptar_usuarios_denue.csv   TABLA RESULTANTE: una fila por PTAR con su usuario DENUE,
                              SCIAN y 'estado_final' (VALIDADO, RECHAZADO o la clase sin revisar)
  outputs/01_cruce_ptar_denue/
    mapa_cruce_ptar_denue.html/.png   todas las PTAR por confianza + línea a su usuario DENUE
    mapa_por_validar.html/.png        solo MEDIA / BAJA / SOLO_NOMBRE, con número de PTAR
    tablas/t1_clases.csv                    PTAR por clase de coincidencia
    tablas/t2_clase_por_giro.csv            clase × giro del inventario CONAGUA
    tablas/t3_clase_por_sector_revision.csv clase × sector de la revisión manual
    tablas/t4_subsector_scian_usuarios.csv  subsector SCIAN de los usuarios identificados
    tablas/t5_clase_por_coordenadas.csv     clase × calidad de coordenadas de la PTAR
    tablas/t6_ptar_sectores_estudio.csv     PTAR cuyo usuario es de las actividades del estudio
    tablas/t7_distancias.csv                distancia PTAR–usuario por clase
    resumen_cruce.md                        resumen legible con las tablas principales

Colores: confianza = escala ordinal de un solo azul (oscuro = ALTA), sin coincidencia en
gris, establecimiento DENUE en naranja con otro símbolo (identidad no solo por color).
"""

#%%
import sys
from pathlib import Path

import geopandas as gpd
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
sys.path.insert(0, str(ROOT / "scripts" / "data_preprocessing"))
from mapas_utils import (CRS_MAPA, agregar_base, agregar_escala_norte,  # noqa: E402
                         extension_con_margen, guardar_figura)
sys.path.insert(0, str(ROOT / "scripts" / "denue"))
from revision_excel import EDITABLES, escribir_revision, leer_ediciones  # noqa: E402

CRUCE = ROOT / "data" / "01_porcessed" / "cruce_ptar_denue"
PTAR_CSV = ROOT / "data" / "01_porcessed" / "ptar" / "ptar_cuenca_2019.csv"
CAPAS = ROOT / "data" / "00_raw" / "cuenca_atoyac" / "capas_gpkg"
FIGURAS = ROOT / "outputs" / "01_cruce_ptar_denue"
TABLAS = FIGURAS / "tablas"

COL_NOMBRE, COL_RAZON = "Nombre de la Unidad Económica", "Razón social"
COL_SCIAN = "Código de la clase de actividad SCIAN"
CLASES = ["ALTA", "MEDIA", "BAJA", "SOLO_NOMBRE", "SIN_COINCIDENCIA_NOMBRE"]
CON_USUARIO = ["ALTA", "MEDIA", "BAJA", "SOLO_NOMBRE"]

# Escala ordinal azul (paleta de referencia, pasos 650 / 450 / 250) + gris + naranja
COLOR_CLASE = {"ALTA": "#104281", "MEDIA": "#2a78d6", "BAJA": "#86b6ef",
               "SOLO_NOMBRE": "#86b6ef", "SIN_COINCIDENCIA_NOMBRE": "#898781"}
SIMBOLO_CLASE = {"ALTA": "circle", "MEDIA": "circle", "BAJA": "circle",
                 "SOLO_NOMBRE": "square", "SIN_COINCIDENCIA_NOMBRE": "circle-open"}
COLOR_DENUE, COLOR_LINEA = "#eb6834", "#52514e"
RADIO_ETIQUETA_M = 600  # PTAR más cercanas que esto comparten etiqueta en los mapas

SUBSECTOR_SCIAN = {
    "111": "Agricultura", "112": "Cría de animales", "115": "Servicios agropecuarios",
    "212": "Minería no metálica", "311": "Industria alimentaria", "312": "Bebidas y tabaco",
    "313": "Insumos y acabados textiles", "314": "Productos textiles (no prendas)",
    "315": "Prendas de vestir", "316": "Cuero y piel", "321": "Madera", "322": "Papel",
    "323": "Impresión", "324": "Derivados del petróleo", "325": "Química",
    "326": "Plástico y hule", "327": "Minerales no metálicos", "331": "Metálicas básicas",
    "332": "Productos metálicos", "333": "Maquinaria y equipo",
    "334": "Computación y electrónica", "335": "Equipo eléctrico",
    "336": "Equipo de transporte", "337": "Muebles", "339": "Otras manufacturas",
    "493": "Almacenamiento", "562": "Manejo de residuos", "622": "Hospitales",
}


def tabla_pct(serie: pd.Series, nombre: str) -> pd.DataFrame:
    t = serie.value_counts().rename("n_ptar").to_frame()
    t["porcentaje"] = (100 * t["n_ptar"] / t["n_ptar"].sum()).round(1)
    return t.rename_axis(nombre).reset_index()


def a_markdown(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    filas = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    filas += ["| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |"
              for r in df.itertuples(index=False)]
    return "\n".join(filas)


#%% Lectura
ptar = pd.read_csv(PTAR_CSV, encoding="utf-8-sig")
resumen = pd.read_csv(CRUCE / "resumen_ptar.csv", encoding="utf-8-sig")
cand = pd.read_csv(CRUCE / "candidatos.csv", encoding="utf-8-sig", dtype={"denue_ID": str})
resumen["mejor_denue_ID"] = resumen["mejor_denue_ID"].astype("Int64").astype(str).replace("<NA>", pd.NA)

# Datos del mejor candidato (coordenadas DENUE, en_filtro_estudio, evidencias)
denue_full = pd.read_csv(ROOT / "data" / "01_porcessed" / "denue_maestro_cuenca.csv", dtype=str,
                         encoding="utf-8-sig",
                         usecols=["ID", "Latitud", "Longitud", "Municipio", "en_filtro_estudio",
                                  "grupos_estudio", COL_NOMBRE, COL_RAZON, COL_SCIAN,
                                  "Nombre de clase de la actividad"])
denue = denue_full[["ID", "Latitud", "Longitud", "Municipio", "en_filtro_estudio", "grupos_estudio"]]
mejor = (cand[cand["clase"].isin(CON_USUARIO)]
         .drop_duplicates("CONSECUTIVO")[["CONSECUTIVO", "denue_ID", "mismo_municipio",
                                          "giro_compatible", "sim_direccion",
                                          "marca_compartida"]])
base = (ptar[["CONSECUTIVO", "usuario", "ESTADO", "MUNICIPIO", "TIPO DE INDUSTRIA O GIRO",
              "NIVEL DE TRATAMIENTO", "PROCESO DE TRATAMIENTO", "GASTO DE OPERACIÓN (l/s)",
              "lat", "lon", "estado_coord", "en_cuenca", "rev_sector",
              "id_usuario", "n_ptar_usuario", "tipo_usuario", "ptar_mismo_usuario"]]
        .merge(resumen[["CONSECUTIVO", "mejor_clase", "mejor_denue_ID", f"mejor_{COL_NOMBRE}",
                        f"mejor_{COL_RAZON}", f"mejor_{COL_SCIAN}",
                        "mejor_Nombre de clase de la actividad", "mejor_estrato",
                        "mejor_dist_km", "mejor_sim_parcial", "mejor_sim_completa",
                        "mejor_palabras_comunes", "mejor_evidencias", "denue_compartido_con"]],
               on="CONSECUTIVO", how="left")
        .merge(mejor, on="CONSECUTIVO", how="left")
        .merge(denue.rename(columns={"ID": "mejor_denue_ID", "Latitud": "denue_lat",
                                     "Longitud": "denue_lon", "Municipio": "denue_municipio"}),
               on="mejor_denue_ID", how="left"))
base["mejor_clase"] = pd.Categorical(base["mejor_clase"].fillna("SIN_COINCIDENCIA_NOMBRE"),
                                     CLASES, ordered=True)
base["subsector_scian"] = base[f"mejor_{COL_SCIAN}"].astype("Int64").astype(str).str[:3]
base.loc[base["mejor_denue_ID"].isna(), "subsector_scian"] = pd.NA
base["subsector_nombre"] = base["subsector_scian"].map(SUBSECTOR_SCIAN)

#%% Consistencia por usuario (grupos de PTAR del mismo usuario, ver 01_ptar_en_cuenca.py)
con_id = base["mejor_denue_ID"].notna()
alertas = {c: [] for c in base["CONSECUTIVO"]}
base["denue_sugerido_por_grupo"] = pd.NA
for gid, g in base[base["n_ptar_usuario"] > 1].groupby("id_usuario"):
    ids = g.loc[g["mejor_denue_ID"].notna(), "mejor_denue_ID"]
    tipo = g["tipo_usuario"].iat[0]
    if tipo == "COMPLEJO" and ids.nunique() > 1:
        for c in g["CONSECUTIVO"]:
            alertas[c].append("COMPLEJO_CON_USUARIOS_DENUE_DISTINTOS")
    if len(ids) and ids.size < len(g):
        sugerido = ids.mode().iat[0]
        for c in g.loc[g["mejor_denue_ID"].isna(), "CONSECUTIVO"]:
            alertas[c].append("SUGERIDO_POR_GRUPO" + ("_OTRA_SEDE" if tipo == "MULTISEDE" else ""))
            base.loc[base["CONSECUTIVO"] == c, "denue_sugerido_por_grupo"] = sugerido
# Un mismo establecimiento DENUE emparejado con PTAR de usuarios distintos del inventario
cruzados = base[con_id].groupby("mejor_denue_ID")["id_usuario"].nunique()
for did in cruzados[cruzados > 1].index:
    for c in base.loc[base["mejor_denue_ID"] == did, "CONSECUTIVO"]:
        alertas[c].append("DENUE_COMPARTIDO_ENTRE_USUARIOS")
base["alerta_grupo"] = base["CONSECUTIVO"].map(lambda c: "; ".join(alertas[c]))

# Otros candidatos (además del mejor) para corregir a mano
otros = (cand[cand["clase"].isin(CON_USUARIO)]
         .merge(base[["CONSECUTIVO", "mejor_denue_ID"]], on="CONSECUTIVO")
         .query("denue_ID != mejor_denue_ID")
         .groupby("CONSECUTIVO")
         .apply(lambda g: " | ".join(f"{i} {n} ({d} km)" for i, n, d in
                                    list(zip(g["denue_ID"], g[COL_NOMBRE], g["dist_km"]))[:4]
                                    ) if len(g) else "", include_groups=False))
base["otros_candidatos"] = base["CONSECUTIVO"].map(otros).fillna("")

#%% Auditoría manual: libro de revisión (una fila por PTAR; se conserva lo ya llenado)
arch_rev = CRUCE / "revision_coincidencias.xlsx"
arch_csv_anterior = CRUCE / "validacion_manual.csv"     # formato anterior (se migra)
prioridad = {"SOLO_NOMBRE": 2, "BAJA": 3, "MEDIA": 4, "ALTA": 5, "SIN_COINCIDENCIA_NOMBRE": 6}
val = base[["CONSECUTIVO", "mejor_clase", "alerta_grupo", "mejor_denue_ID"]].copy()
val["prioridad_revision"] = np.where(val["alerta_grupo"] != "", 1,
                                     val["mejor_clase"].astype(str).map(prioridad))
for c in EDITABLES:
    val[c] = ""
previo = leer_ediciones(arch_rev, arch_csv_anterior)
if len(previo):
    # validacion SI/NO solo vale si el candidato sigue siendo el mismo; la corrección a mano
    # (denue_ID_correcto) y el comentario se conservan siempre
    cambio = previo.merge(val[["CONSECUTIVO", "mejor_denue_ID"]].fillna(""), on="CONSECUTIVO",
                          how="left", suffixes=("", "_actual"))
    huerfanas = cambio[(cambio["validacion"] != "") &
                       (cambio["mejor_denue_ID"] != cambio["mejor_denue_ID_actual"])]
    if len(huerfanas):
        print(f"AVISO: {len(huerfanas)} validaciones SI/NO ya no corresponden al mejor candidato "
              f"actual; se guardan en validacion_huerfanas.csv")
        huerfanas.to_csv(CRUCE / "validacion_huerfanas.csv", index=False, encoding="utf-8-sig")
    previo.loc[previo["CONSECUTIVO"].isin(huerfanas["CONSECUTIVO"]), "validacion"] = ""
    val = val.drop(columns=EDITABLES).merge(previo.drop(columns="mejor_denue_ID"),
                                            on="CONSECUTIVO", how="left")
    val[EDITABLES] = val[EDITABLES].fillna("")

# Merge PTAR | DENUE candidato | evidencia | auditoría
COLS_PTAR = ["CONSECUTIVO", "usuario", "id_usuario", "tipo_usuario", "ptar_mismo_usuario",
             "ESTADO", "MUNICIPIO", "LOCALIDAD", "TIPO DE INDUSTRIA O GIRO", "rev_sector",
             "rev_tipo_industria", "NIVEL DE TRATAMIENTO", "PROCESO DE TRATAMIENTO",
             "GASTO INSTALADO (l/s)", "GASTO DE OPERACIÓN (l/s)", "CUERPO RECEPTOR O REUSO",
             "lat", "lon", "estado_coord", "en_cuenca", "mun_espacial"]
COLS_DENUE = ["ID", COL_NOMBRE, COL_RAZON, COL_SCIAN, "Nombre de clase de la actividad",
              "Descripcion estrato personal ocupado", "Tipo de vialidad", "Nombre de la vialidad",
              "Número exterior o kilómetro", "Nombre de asentamiento humano",
              "Corredor industrial, centro comercial o mercado público", "Código Postal",
              "Localidad", "Municipio", "Entidad federativa", "Número de teléfono",
              "Correo electrónico", "Sitio en Internet", "Latitud", "Longitud",
              "Fecha de incorporación al DENUE", "en_filtro_estudio", "grupos_estudio",
              "posible_duplicado_de"]
ptar_rev = ptar[[c for c in COLS_PTAR if c in ptar]].add_prefix("ptar_")
denue_rev = (pd.read_csv(ROOT / "data" / "01_porcessed" / "denue_maestro_cuenca.csv", dtype=str,
                         encoding="utf-8-sig", usecols=lambda c: c in COLS_DENUE)
             [COLS_DENUE].add_prefix("denue_"))
ev = base[["CONSECUTIVO", "mejor_clase", "alerta_grupo", "mejor_dist_km", "mejor_sim_parcial",
           "mejor_sim_completa", "mejor_palabras_comunes", "marca_compartida", "mismo_municipio",
           "giro_compatible", "sim_direccion", "denue_compartido_con", "denue_sugerido_por_grupo",
           "otros_candidatos", "mejor_denue_ID"]].copy()
# Si no hay candidato pero sí sugerencia por grupo, se muestran los datos del sugerido
ev["denue_mostrado"] = ev["mejor_denue_ID"].fillna(ev["denue_sugerido_por_grupo"])
ev = ev.rename(columns=lambda c: c if c in ("CONSECUTIVO", "denue_mostrado") else
               "ev_" + c.removeprefix("mejor_"))
rev = (val[["CONSECUTIVO", "prioridad_revision", *EDITABLES]]
       .merge(ev, on="CONSECUTIVO")
       .merge(ptar_rev, left_on="CONSECUTIVO", right_on="ptar_CONSECUTIVO")
       .merge(denue_rev, left_on="denue_mostrado", right_on="denue_ID", how="left"))
orden_cols = (["prioridad_revision", "ptar_CONSECUTIVO", "ev_clase", "ev_alerta_grupo"]
              + [c for c in ptar_rev if c != "ptar_CONSECUTIVO"] + list(denue_rev)
              + [c for c in ev if c.startswith("ev_")
                 and c not in ("ev_clase", "ev_alerta_grupo", "ev_denue_ID")]
              + EDITABLES)
rev = rev.sort_values(["prioridad_revision", "ptar_id_usuario", "ptar_CONSECUTIVO"])
por_clase = {c: g[orden_cols] for c, g in rev.groupby(rev["ev_clase"].astype(str))}

# Hoja de otros candidatos (todos los pares que no son el mejor), con datos DENUE completos
otros_rev = (cand.merge(base[["CONSECUTIVO", "mejor_denue_ID"]], on="CONSECUTIVO")
             .query("denue_ID != mejor_denue_ID")
             [["CONSECUTIVO", "usuario_ptar", "clase", "denue_ID", "dist_km", "sim_parcial",
               "sim_completa", "palabras_comunes", "marca_compartida"]]
             .rename(columns={"CONSECUTIVO": "ptar_CONSECUTIVO", "usuario_ptar": "ptar_usuario",
                              "clase": "ev_clase", "denue_ID": "_id", "dist_km": "ev_dist_km",
                              "sim_parcial": "ev_sim_parcial", "sim_completa": "ev_sim_completa",
                              "palabras_comunes": "ev_palabras_comunes",
                              "marca_compartida": "ev_marca_compartida"})
             .merge(denue_rev, left_on="_id", right_on="denue_ID", how="left")
             .drop(columns="_id")
             .sort_values(["ptar_CONSECUTIVO", "ev_clase", "ev_dist_km"]))
otros_rev = otros_rev[[c for c in otros_rev if c.startswith(("ptar_", "denue_"))]
                      + [c for c in otros_rev if c.startswith("ev_")]]

LEEME = [
    "Una hoja por clase de coincidencia (SOLO_NOMBRE, BAJA, MEDIA, ALTA, SIN_COINCIDENCIA). "
    "Cada PTAR aparece en UNA sola hoja.",
    "Cada fila = PTAR del inventario (columnas ptar_, azul) | establecimiento DENUE candidato "
    "(columnas denue_, naranja) | evidencia (ev_, gris) | auditoría (amarillo).",
    "Ordenadas por prioridad_revision: 1 = alerta de grupo, 2 = SOLO_NOMBRE, 3 = BAJA, "
    "4 = MEDIA, 5 = ALTA, 6 = sin coincidencia.",
    "validacion: SI si el establecimiento DENUE es el usuario de la PTAR; NO si no lo es.",
    "denue_ID_correcto: si el candidato está mal o falta, el ID DENUE correcto (búscalo en "
    "OTROS_CANDIDATOS, en ev_otros_candidatos o en denue_maestro_cuenca.csv). Tiene prioridad "
    "sobre validacion.",
    "comentario: libre.",
    "En SIN_COINCIDENCIA, si hay ev_denue_sugerido_por_grupo, las columnas denue_ muestran ese "
    "establecimiento sugerido (otra planta del mismo usuario).",
    "Solo se leen validacion, denue_ID_correcto y comentario: lo demás se regenera. Guarda el "
    "libro, ciérralo y vuelve a correr scripts/denue/04_mapas_tablas_cruce.py y 05_reporte_pdf.py.",
    "Lo llenado se conserva. validacion SI/NO se descarta (y se guarda en "
    "validacion_huerfanas.csv) solo si el cruce cambia el candidato de esa PTAR.",
]
if escribir_revision(arch_rev, por_clase, otros_rev, LEEME):
    print(f"Libro de revisión -> {arch_rev.relative_to(ROOT)}")
    if arch_csv_anterior.exists():   # reemplazado por el libro de revisión
        try:
            arch_csv_anterior.unlink()
        except PermissionError:
            print(f"  ({arch_csv_anterior.name} está abierto; ya no se usa, puedes borrarlo)")
else:
    print(f"AVISO: {arch_rev.name} está abierto en Excel; ciérralo y vuelve a correr para "
          f"actualizarlo (lo auditado ya se leyó y se usa en la tabla resultante).")
n_rev = ((val["validacion"].str.strip() != "") | (val["denue_ID_correcto"].str.strip() != "")).sum()
print(f"Auditoría: {len(val)} PTAR ({(val['prioridad_revision'] == 1).sum()} con alerta de "
      f"grupo), {n_rev} ya revisadas")

#%% Tabla resultante: usuario final de cada PTAR
ed = val.set_index("CONSECUTIVO")[EDITABLES]
base["validacion"] = base["CONSECUTIVO"].map(ed["validacion"].str.strip().str.upper()).fillna("")
base["denue_ID_correcto"] = base["CONSECUTIVO"].map(ed["denue_ID_correcto"].str.strip()).fillna("")
base["comentario_revision"] = base["CONSECUTIVO"].map(ed["comentario"].str.strip()).fillna("")
corr = base["denue_ID_correcto"] != ""
si = base["validacion"].isin(["SI", "SÍ", "S"])
no = base["validacion"].isin(["NO", "N"])
base["estado_final"] = np.select(
    [corr, si, no, base["mejor_clase"].isin(CON_USUARIO),
     base["denue_sugerido_por_grupo"].notna()],
    ["CORREGIDO_A_MANO", "VALIDADO", "RECHAZADO",
     base["mejor_clase"].astype(str) + " (sin revisar)", "SUGERIDO_POR_GRUPO (sin revisar)"],
    default="SIN_USUARIO")
# El sugerido por grupo solo se asigna si es el mismo complejo; si es otra sede
# (MULTISEDE) queda como sugerencia en la auditoría y no en la tabla final.
sugerido_mismo_sitio = base["denue_sugerido_por_grupo"].where(base["tipo_usuario"] != "MULTISEDE")
base["final_denue_ID"] = np.select(
    [corr, no, base["mejor_denue_ID"].notna()],
    [base["denue_ID_correcto"], pd.NA, base["mejor_denue_ID"]],
    default=sugerido_mismo_sitio)
base["final_denue_ID"] = base["final_denue_ID"].astype(object).where(
    pd.notna(base["final_denue_ID"]), None)
info = denue_full.set_index("ID")[[COL_NOMBRE, COL_RAZON, COL_SCIAN, "Nombre de clase de la actividad"]]
info.columns = ["final_nombre_denue", "final_razon_social", "final_scian", "final_clase_actividad"]
base = base.join(info, on="final_denue_ID")
faltan = base["final_denue_ID"].notna() & base["final_nombre_denue"].isna()
if faltan.any():
    print(f"AVISO: denue_ID_correcto que no existe en el DENUE maestro: "
          f"{base.loc[faltan, ['CONSECUTIVO', 'final_denue_ID']].values.tolist()}")
base["subsector_scian"] = base["final_scian"].str[:3]
base["subsector_nombre"] = base["subsector_scian"].map(SUBSECTOR_SCIAN)
final = base.drop(columns=["denue_lat", "denue_lon"])
final.to_csv(CRUCE / "ptar_usuarios_denue.csv", index=False, encoding="utf-8-sig")
print(f"Tabla resultante -> {(CRUCE / 'ptar_usuarios_denue.csv').relative_to(ROOT)}")
print(f"  usuarios del inventario: {base['id_usuario'].nunique()} | establecimientos DENUE "
      f"distintos asignados: {base['final_denue_ID'].nunique()}")

#%% Tablas resumen
TABLAS.mkdir(parents=True, exist_ok=True)
t1 = tabla_pct(base["mejor_clase"].astype(str), "clase").set_index("clase").reindex(
    CLASES, fill_value=0).reset_index()

t2 = pd.crosstab(base["TIPO DE INDUSTRIA O GIRO"], base["mejor_clase"], margins=True,
                 margins_name="Total").reset_index()

sector_rev = (base["rev_sector"].fillna("Sin revisión (195–219)")
              .str.split(r"\s[–-]\s|\s/\s|/", regex=True).str[0].str.strip())
t3 = (pd.crosstab(sector_rev, base["mejor_clase"], margins=True, margins_name="Total")
      .sort_values("Total", ascending=False).reset_index().rename(columns={"rev_sector": "sector_revision"}))

ident = base[base["mejor_clase"].isin(["ALTA", "MEDIA"])]
t4 = (ident.groupby(["subsector_scian", "subsector_nombre"], dropna=False)
      .agg(n_ptar=("CONSECUTIVO", "size"),
           ptar=("CONSECUTIVO", lambda s: ", ".join(map(str, s))))
      .sort_values("n_ptar", ascending=False).reset_index())

t5 = pd.crosstab([base["estado_coord"], base["en_cuenca"]], base["mejor_clase"]).reset_index()

t6 = base[base["mejor_clase"].isin(CON_USUARIO) & base["en_filtro_estudio"].eq("True")][
    ["CONSECUTIVO", "usuario", "mejor_clase", "grupos_estudio", f"mejor_{COL_SCIAN}",
     "mejor_Nombre de clase de la actividad", "NIVEL DE TRATAMIENTO", "PROCESO DE TRATAMIENTO",
     "estado_final"]].sort_values(["grupos_estudio", "CONSECUTIVO"])

t7 = (base[base["mejor_clase"].isin(CON_USUARIO)].groupby("mejor_clase", observed=True)
      ["mejor_dist_km"].describe(percentiles=[0.5, 0.9])
      [["count", "min", "50%", "90%", "max"]].round(3).reset_index()
      .rename(columns={"count": "n_con_distancia", "50%": "mediana_km", "90%": "p90_km",
                       "min": "min_km", "max": "max_km"}))

t8 = (base[base["n_ptar_usuario"] > 1]
      .groupby(["id_usuario", "tipo_usuario"])
      .agg(n_ptar=("CONSECUTIVO", "size"),
           ptar=("CONSECUTIVO", lambda s: ", ".join(map(str, s))),
           usuarios_inventario=("usuario", lambda s: " | ".join(dict.fromkeys(s))),
           denue_asignados=("final_denue_ID", lambda s: ", ".join(dict.fromkeys(s.dropna()))),
           alertas=("alerta_grupo", lambda s: "; ".join(sorted({a for x in s for a in x.split("; ") if a}))))
      .reset_index().sort_values("n_ptar", ascending=False))

for nombre, t in [("t1_clases", t1), ("t8_usuarios_varias_ptar", t8), ("t2_clase_por_giro", t2),
                  ("t3_clase_por_sector_revision", t3), ("t4_subsector_scian_usuarios", t4),
                  ("t5_clase_por_coordenadas", t5), ("t6_ptar_sectores_estudio", t6),
                  ("t7_distancias", t7)]:
    t.to_csv(TABLAS / f"{nombre}.csv", index=False, encoding="utf-8-sig")
print(f"Tablas -> {TABLAS.relative_to(ROOT)}/ (t1–t7)")

#%% Mapas
cuenca = gpd.read_file(CAPAS / "caaresa_cuenca_alto_atoyac_21_reg_a.gpkg").to_crs(CRS_MAPA)
cuenca_mapa = gpd.GeoSeries([cuenca.geometry.union_all()], crs=CRS_MAPA)
municipios = gpd.read_file(CAPAS / "caaresa_division_municipal_20_mun_a.gpkg").to_crs(CRS_MAPA)


def proyectar(lon, lat) -> tuple[np.ndarray, np.ndarray]:
    g = gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs="EPSG:4326").to_crs(CRS_MAPA)
    return g.x.values, g.y.values


en_mapa = base[base["estado_coord"].eq("OK")].copy()
en_mapa["x"], en_mapa["y"] = proyectar(en_mapa["lon"], en_mapa["lat"])
tiene_d = en_mapa["denue_lat"].notna()
en_mapa.loc[tiene_d, "dx"], en_mapa.loc[tiene_d, "dy"] = proyectar(
    pd.to_numeric(en_mapa.loc[tiene_d, "denue_lon"]), pd.to_numeric(en_mapa.loc[tiene_d, "denue_lat"]))


def texto_hover(df: pd.DataFrame) -> list[str]:
    out = []
    for d in df.to_dict("records"):
        s =(f"<b>PTAR {d['CONSECUTIVO']}: {d['usuario']}</b><br>"
             f"{d['MUNICIPIO']} · {d['TIPO DE INDUSTRIA O GIRO']} · {d['PROCESO DE TRATAMIENTO']}<br>"
             f"Clase: <b>{d['mejor_clase']}</b>")
        if pd.notna(d.get("mejor_denue_ID")):
            s += (f"<br>Usuario DENUE: {d[f'mejor_{COL_NOMBRE}']}"
                  f"<br>SCIAN {d[f'mejor_{COL_SCIAN}']} – {d['mejor_Nombre de clase de la actividad']}"
                  f"<br>Distancia: {d['mejor_dist_km']} km · palabras: {d['mejor_palabras_comunes']}")
        out.append(s)
    return out


def mapa(df: pd.DataFrame, clases: list[str], titulo: str, subtitulo: str,
         etiquetas: bool = False, ext=None) -> go.Figure:
    zoom = ext is not None
    if ext is None:
        pts_b = [cuenca_mapa.total_bounds]
        if len(df):
            pts_b.append((df["x"].min(), df["y"].min(), df["x"].max(), df["y"].max()))
        ext = extension_con_margen(*pts_b)
    fig = go.Figure()
    agregar_base(fig, cuenca_mapa, municipios, ext)

    # Líneas PTAR -> usuario DENUE
    con = df[df["dx"].notna() & df["mejor_clase"].isin(clases)]
    lx, ly = [], []
    for r in con.itertuples():
        lx += [r.x, r.dx, None]
        ly += [r.y, r.dy, None]
    fig.add_trace(go.Scatter(x=lx, y=ly, mode="lines", line=dict(color=COLOR_LINEA, width=1),
                             name="PTAR → usuario DENUE", hoverinfo="skip"))
    # Establecimientos DENUE emparejados
    fig.add_trace(go.Scatter(
        x=con["dx"], y=con["dy"], mode="markers", name=f"Usuario DENUE (n = {len(con)})",
        marker=dict(symbol="diamond", size=8, color=COLOR_DENUE, line=dict(width=1, color="white")),
        text=[f"<b>{a}</b><br>SCIAN {b}" for a, b in
              zip(con[f"mejor_{COL_NOMBRE}"], con[f"mejor_{COL_SCIAN}"])],
        hovertemplate="%{text}<extra></extra>"))
    # PTAR por clase (de menor a mayor confianza para que ALTA quede encima)
    for clase in reversed(CLASES):
        if clase not in clases:
            continue
        sub = df[df["mejor_clase"] == clase]
        if sub.empty:
            continue
        abierto = clase == "SIN_COINCIDENCIA_NOMBRE"
        fig.add_trace(go.Scatter(
            x=sub["x"], y=sub["y"], mode="markers",
            name=f"PTAR – {clase.replace('_', ' ').capitalize()} (n = {len(sub)})",
            marker=dict(symbol=SIMBOLO_CLASE[clase], size=10, color=COLOR_CLASE[clase],
                        line=dict(width=2 if abierto else 1.5,
                                  color=COLOR_CLASE[clase] if abierto else "white")),
            hovertext=texto_hover(sub), hoverinfo="text"))
    if etiquetas:
        # Una sola etiqueta por grupo de PTAR a ≤ RADIO_ETIQUETA_M entre sí -> "107, 137, 143"
        vis = df[df["mejor_clase"].isin(clases)].sort_values("CONSECUTIVO")
        grupos: list[dict] = []
        for x, y, c in zip(vis["x"], vis["y"], vis["CONSECUTIVO"]):
            g = next((g for g in grupos if np.hypot(g["x"] - x, g["y"] - y) <= RADIO_ETIQUETA_M), None)
            if g:
                g["t"].append(str(c))
            else:
                grupos.append({"x": x, "y": y, "t": [str(c)]})
        grupos = pd.DataFrame(grupos)
        grupos["t"] = grupos["t"].map(", ".join)
        fig.add_trace(go.Scatter(x=grupos["x"], y=grupos["y"], mode="text", text=grupos["t"],
                                 textposition="top right", showlegend=False, hoverinfo="skip",
                                 textfont=dict(size=11, color="#0b0b0b")))
    agregar_escala_norte(fig, ext)
    xmin, ymin, xmax, ymax = ext
    # En los acercamientos la leyenda va fuera del mapa para no tapar puntos
    leyenda_fuera = zoom
    fig.update_layout(
        title=dict(text=f"<b>{titulo}</b><br><span style='font-size:13px'>{subtitulo}</span>",
                   x=0.5, xanchor="center", font=dict(size=17)),
        legend=dict(x=1.01 if leyenda_fuera else 0.01, y=0.99, xanchor="left",
                    bgcolor="rgba(255,255,255,0.9)", bordercolor="#888",
                    borderwidth=1, font=dict(size=12), itemsizing="constant"),
        xaxis=dict(range=[xmin, xmax], visible=False, constrain="domain"),
        yaxis=dict(range=[ymin, ymax], visible=False, scaleanchor="x", scaleratio=1),
        plot_bgcolor="#fcfcfb", paper_bgcolor="#fcfcfb",
        width=1450 if leyenda_fuera else 1100, height=950,
        margin=dict(l=20, r=340 if leyenda_fuera else 20, t=90, b=50),
        font=dict(family="Arial", color="#0b0b0b"),
        hoverlabel=dict(bgcolor="white", font=dict(size=12)))
    fig.add_annotation(
        xref="paper", yref="paper", x=0, y=-0.035, xanchor="left", showarrow=False,
        font=dict(size=10, color="#52514e"),
        text=(f"Fuente: inventario PTAR CONAGUA 2019; INEGI, DENUE; límite de cuenca: CAARESA. "
              f"Proyección {CRS_MAPA}. Solo PTAR con coordenadas válidas "
              f"({len(base) - len(en_mapa)} sin coordenadas o fuera de rango no se muestran)."))
    return fig


FIGURAS.mkdir(parents=True, exist_ok=True)
n_usuario = base["mejor_clase"].isin(CON_USUARIO).sum()
guardar_figura(
    mapa(en_mapa, CLASES, "PTAR del inventario CONAGUA 2019 y su usuario en el DENUE",
         f"{n_usuario} de {len(base)} PTAR con candidato a usuario; color = confianza de la "
         f"coincidencia (azul oscuro = alta)"),
    FIGURAS, "mapa_cruce_ptar_denue", ROOT)
por_validar = ["MEDIA", "BAJA", "SOLO_NOMBRE"]
guardar_figura(
    mapa(en_mapa[en_mapa["mejor_clase"].isin(por_validar)], por_validar,
         "Coincidencias PTAR–DENUE por validar",
         "Clases MEDIA, BAJA y SOLO_NOMBRE; etiqueta = CONSECUTIVO de la PTAR "
         "(ver revision_coincidencias.xlsx)", etiquetas=True),
    FIGURAS, "mapa_por_validar", ROOT)

# Acercamiento a la zona metropolitana de Puebla (donde se concentran las PTAR y se
# enciman las etiquetas en el mapa completo)
ZOOM_MUNICIPIOS = ["Puebla", "San Andrés Cholula", "San Pedro Cholula", "Cuautlancingo",
                   "Coronango", "Amozoc", "Juan C. Bonilla", "San Miguel Xoxtla"]
zona = municipios[municipios["nom_mun"].isin(ZOOM_MUNICIPIOS)].geometry.union_all()
# Encuadre = puntos (PTAR y usuarios DENUE) que caen en esos municipios, no los polígonos
# completos (el municipio de Puebla se extiende mucho al sur, sin PTAR)
xs = pd.concat([en_mapa["x"], en_mapa["dx"].dropna()]).values
ys = pd.concat([en_mapa["y"], en_mapa["dy"].dropna()]).values
dentro = gpd.GeoSeries(gpd.points_from_xy(xs, ys), crs=CRS_MAPA).within(zona).values
ext_zoom = extension_con_margen(
    (xs[dentro].min(), ys[dentro].min(), xs[dentro].max(), ys[dentro].max()), margen=0.08)
guardar_figura(
    mapa(en_mapa, CLASES, "PTAR y su usuario DENUE – zona metropolitana de Puebla",
         "Acercamiento del mapa general; color = confianza de la coincidencia "
         "(detalle de cada PTAR al pasar el cursor en el .html)",
         etiquetas=False, ext=ext_zoom),
    FIGURAS, "mapa_cruce_zoom_puebla", ROOT)
guardar_figura(
    mapa(en_mapa[en_mapa["mejor_clase"].isin(por_validar)], por_validar,
         "Coincidencias por validar – zona metropolitana de Puebla",
         "Etiqueta = CONSECUTIVO de la PTAR (ver revision_coincidencias.xlsx)",
         etiquetas=True, ext=ext_zoom),
    FIGURAS, "mapa_por_validar_zoom_puebla", ROOT)

#%% Resumen en Markdown
md = [
    "# Resumen del cruce PTAR (CONAGUA 2019) ↔ DENUE",
    "",
    "Generado por `scripts/denue/04_mapas_tablas_cruce.py`. Método y criterios en "
    "`scripts/denue/README.md`.",
    "",
    f"- PTAR en el inventario: **{len(base)}**",
    f"- Con candidato a usuario en el DENUE: **{n_usuario}** "
    f"({100 * n_usuario / len(base):.0f} %)",
    f"- Validadas a mano: **{(base['estado_final'] == 'VALIDADO').sum()}** · "
    f"rechazadas: **{(base['estado_final'] == 'RECHAZADO').sum()}** · "
    f"pendientes: **{n_usuario - n_rev}**",
    f"- Usuarios de actividades del estudio (alimentos, textil, …): **{len(t6)}**",
    "",
    "## PTAR por clase de coincidencia", "", a_markdown(t1), "",
    "## Clase por giro del inventario", "", a_markdown(t2), "",
    "## Subsector SCIAN de los usuarios identificados (ALTA + MEDIA)", "",
    a_markdown(t4.drop(columns="ptar")), "",
    "## Distancia PTAR–usuario por clase (km)", "", a_markdown(t7), "",
    "## Archivos", "",
    "- Tabla resultante: `data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv`",
    "- Para validar: `data/01_porcessed/cruce_ptar_denue/revision_coincidencias.xlsx` "
    "(columna `validacion` = SI / NO)",
    "- Mapas: `mapa_cruce_ptar_denue.html`, `mapa_por_validar.html` y sus acercamientos "
    "`*_zoom_puebla.html` (los .html son interactivos: zoom y detalle al pasar el cursor)",
    "- Todas las tablas: `tablas/t1…t7`",
]
(FIGURAS / "resumen_cruce.md").write_text("\n".join(md), encoding="utf-8")
print(f"Resumen -> {(FIGURAS / 'resumen_cruce.md').relative_to(ROOT)}")
