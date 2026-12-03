"""
Paso 4b – SECCIÓN 1 del cruce (por nombre): resultados en tablas limpias y validación de
giros contra SCIAN. La sección 2 (proximidad + giro, para las PTAR sin usuario por nombre)
es 03b_cruce_proximidad_giro.py.

Correr después de 04 (usa el estado de la auditoría manual):
    03 -> 04 -> 04b -> 03b

Entradas: data/01_porcessed/ptar/ptar_cuenca_2019.csv                (paso 01b)
          data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv (paso 04, con auditoría)
          data/01_porcessed/cruce_ptar_denue/candidatos.csv          (paso 03)
          data/01_porcessed/denue_maestro_cuenca.csv                 (paso 02)
Salidas : outputs/01_cruce_ptar_denue/seccion1_nombre/   (SOLO LECTURA: se reescriben al correr;
          la auditoría se edita en revision_coincidencias.xlsx)
  cruce_ALTA.csv, cruce_MEDIA.csv, cruce_BAJA.csv
      Una fila por PTAR cuyo mejor candidato es de esa clase. Une cinco bloques:
        ptar_*      datos de la PTAR (inventario consolidado)
        denue_*     datos completos del establecimiento DENUE candidato
        nombre_*    evidencia de nombre (puntajes, palabras comunes, variante, alias, marca)
        ev_*        otra evidencia (distancia, municipio, giro, sector, dirección)
        revision_*  estado de la auditoría manual (estado_final, validacion, comentario)
  validacion_giro_scian.csv, validacion_giro_scian_resumen.csv
      PTAR ALTA o auditadas como correctas: ¿el SCIAN del usuario asignado es consistente
      con el giro CONAGUA y con el sector de la revisión manual?
"""

#%%
import sys
from pathlib import Path

import pandas as pd


def encontrar_raiz() -> Path:
    try:
        inicio = Path(__file__).resolve().parent
    except NameError:
        inicio = Path.cwd()
    for p in [inicio, *inicio.parents]:
        if (p / "data" / "00_raw").is_dir():
            return p
    raise FileNotFoundError(f"No encontré data/00_raw subiendo desde {inicio}")


sys.stdout.reconfigure(encoding="utf-8")
ROOT = encontrar_raiz()
sys.path.insert(0, str(ROOT / "scripts" / "denue"))
from giros import giro_compatible, sector_compatible  # noqa: E402

CRUCE = ROOT / "data" / "01_porcessed" / "cruce_ptar_denue"
PTAR_CSV = ROOT / "data" / "01_porcessed" / "ptar" / "ptar_cuenca_2019.csv"
DENUE_CSV = ROOT / "data" / "01_porcessed" / "denue_maestro_cuenca.csv"
SALIDA = ROOT / "outputs" / "01_cruce_ptar_denue" / "seccion1_nombre"

ACEPTADAS = ["VALIDADO", "CORREGIDO_A_MANO"]

COL_NOMBRE, COL_RAZON = "Nombre de la Unidad Económica", "Razón social"
COL_SCIAN = "Código de la clase de actividad SCIAN"
COL_ESTRATO = "Descripcion estrato personal ocupado"

COLS_PTAR = ["CONSECUTIVO", "usuario", "id_usuario", "tipo_usuario", "MUNICIPIO", "LOCALIDAD",
             "TIPO DE INDUSTRIA O GIRO", "rev_sector", "rev_industria_agrupada",
             "NIVEL DE TRATAMIENTO", "PROCESO DE TRATAMIENTO", "GASTO INSTALADO (l/s)",
             "GASTO DE OPERACIÓN (l/s)", "CUERPO RECEPTOR O REUSO", "no_plantas",
             "consecutivos_integrados", "lat", "lon"]
COLS_DENUE = ["ID", COL_NOMBRE, COL_RAZON, COL_SCIAN, "Nombre de clase de la actividad",
              COL_ESTRATO, "Tipo de vialidad", "Nombre de la vialidad",
              "Número exterior o kilómetro", "Nombre de asentamiento humano",
              "Corredor industrial, centro comercial o mercado público", "Código Postal",
              "Localidad", "Municipio", "Entidad federativa", "Latitud", "Longitud",
              "Fecha de incorporación al DENUE", "en_filtro_estudio", "grupos_estudio"]
COLS_NOMBRE = ["sim_parcial", "sim_completa", "peso_comun", "palabras_comunes",
               "variante_ptar", "variante_denue", "via_alias", "marca_compartida"]
COLS_EV = ["dist_km", "mismo_municipio", "giro_compatible", "sector_compatible",
           "sim_direccion", "evidencias"]
COLS_REV = ["estado_final", "validacion", "denue_ID_correcto", "comentario_revision",
            "final_denue_ID"]


def norm_id(s: pd.Series) -> pd.Series:
    """IDs DENUE como texto sin '.0' (pandas los lee como float cuando hay vacíos)."""
    return s.astype(str).str.replace(r"\.0$", "", regex=True).replace({"nan": pd.NA, "<NA>": pd.NA})


#%% Lectura
ptar = pd.read_csv(PTAR_CSV, encoding="utf-8-sig")
res = pd.read_csv(CRUCE / "ptar_usuarios_denue.csv", encoding="utf-8-sig", dtype=str)
res["CONSECUTIVO"] = res["CONSECUTIVO"].astype(int)
for c in ["mejor_denue_ID", "final_denue_ID", "denue_ID_correcto"]:
    res[c] = norm_id(res[c])
cand = pd.read_csv(CRUCE / "candidatos.csv", encoding="utf-8-sig", dtype={"denue_ID": str})
denue = pd.read_csv(DENUE_CSV, dtype=str, encoding="utf-8-sig")
SALIDA.mkdir(parents=True, exist_ok=True)
print(f"PTAR: {len(ptar)} | estado_final: {res['estado_final'].value_counts().to_dict()}")

#%% 1. Una tabla por clase: PTAR | DENUE | nombre | evidencia | revisión
bloque_ptar = ptar[COLS_PTAR].add_prefix("ptar_").rename(columns={"ptar_CONSECUTIVO": "CONSECUTIVO"})
bloque_denue = denue[COLS_DENUE].add_prefix("denue_")
par = cand[["CONSECUTIVO", "denue_ID", *COLS_NOMBRE, *COLS_EV]].rename(
    columns={"denue_ID": "par_denue_ID", **{c: f"nombre_{c}" for c in COLS_NOMBRE},
             **{c: f"ev_{c}" for c in COLS_EV}})
bloque_rev = res[["CONSECUTIVO", "mejor_clase", "mejor_denue_ID", *COLS_REV]].rename(
    columns={c: f"revision_{c}" for c in COLS_REV})

base = (bloque_rev
        .merge(bloque_ptar, on="CONSECUTIVO", how="left", validate="1:1")
        .merge(bloque_denue, left_on="mejor_denue_ID", right_on="denue_ID", how="left")
        .merge(par, left_on=["CONSECUTIVO", "mejor_denue_ID"],
               right_on=["CONSECUTIVO", "par_denue_ID"], how="left")
        .drop(columns=["mejor_denue_ID", "par_denue_ID"]))
orden = (["CONSECUTIVO", "mejor_clase"] + [c for c in base if c.startswith("ptar_")]
         + [c for c in base if c.startswith("denue_")] + [c for c in base if c.startswith("nombre_")]
         + [c for c in base if c.startswith("ev_")] + [c for c in base if c.startswith("revision_")])
base = base[orden].sort_values("CONSECUTIVO")

print("\nTablas por clase:")
for clase in ["ALTA", "MEDIA", "BAJA"]:
    t = base[base["mejor_clase"] == clase]
    t.to_csv(SALIDA / f"cruce_{clase}.csv", index=False, encoding="utf-8-sig")
    print(f"  cruce_{clase}.csv: {len(t)} PTAR | {t['revision_estado_final'].value_counts().to_dict()}")

#%% 2. Validación de giros: SCIAN del usuario vs giro CONAGUA y sector de la revisión
val = res[(res["mejor_clase"].eq("ALTA") & ~res["estado_final"].eq("RECHAZADO"))
          | res["estado_final"].isin(ACEPTADAS)].copy()
val["denue_ID"] = val["final_denue_ID"].fillna(val["mejor_denue_ID"])
val = val[["CONSECUTIVO", "usuario", "mejor_clase", "estado_final", "denue_ID"]].merge(
    ptar[["CONSECUTIVO", "TIPO DE INDUSTRIA O GIRO", "rev_sector", "rev_industria_agrupada",
          "rev_actividad_especifica"]], on="CONSECUTIVO").merge(
    denue[["ID", COL_NOMBRE, COL_RAZON, COL_SCIAN, "Nombre de clase de la actividad"]],
    left_on="denue_ID", right_on="ID", how="left").drop(columns="ID")
val["subsector_scian"] = val[COL_SCIAN].str[:3]
val["giro_consistente"] = [giro_compatible(g, s) for g, s in
                           zip(val["TIPO DE INDUSTRIA O GIRO"], val[COL_SCIAN])]
val["sector_consistente"] = [sector_compatible(r, s) for r, s in
                             zip(val["rev_sector"], val[COL_SCIAN])]


def resultado(r) -> str:
    if r["giro_consistente"] is False:
        return "INCONSISTENTE_GIRO_CONAGUA"
    if r["sector_consistente"] is False:
        return "INCONSISTENTE_SECTOR_REVISION"
    if r["sector_consistente"] is True:
        return "CONSISTENTE"
    return "SOLO_GIRO_CONAGUA (sin sector de revisión)"


val["resultado"] = val.apply(resultado, axis=1)
val = val.sort_values(["resultado", "CONSECUTIVO"])
val.to_csv(SALIDA / "validacion_giro_scian.csv", index=False, encoding="utf-8-sig")
resumen = (val.groupby(["resultado"]).size().rename("n_ptar").reset_index()
           .assign(pct=lambda d: (100 * d["n_ptar"] / d["n_ptar"].sum()).round(1)))
resumen.to_csv(SALIDA / "validacion_giro_scian_resumen.csv", index=False, encoding="utf-8-sig")
print(f"\nValidación de giros ({len(val)} PTAR ALTA o auditadas como correctas):")
print(resumen.to_string(index=False))
inc = val[val["resultado"].str.startswith("INCONSISTENTE")]
if len(inc):
    print("\nInconsistentes:")
    print(inc[["CONSECUTIVO", "usuario", "rev_sector", COL_SCIAN, "Nombre de clase de la actividad"]]
          .to_string(index=False, max_colwidth=45))

print(f"\n-> {SALIDA.relative_to(ROOT)}/")
