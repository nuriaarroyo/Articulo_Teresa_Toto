"""
Paso 2 – DENUE maestro de la cuenca: une todas las descargas ya filtradas por cuenca
(las del estudio y las del padrón para el cruce con PTAR) sin duplicados.

Entrada : data/01_porcessed/filtro_geografico/denue_*.csv
          (salida de scripts/data_preprocessing/01_filtro_gepgrafico_scian.py; traen
           columnas carpeta_denue, modo_filtro = estudio | padron, archivo_denue)
Salidas : data/01_porcessed/denue_maestro_cuenca.csv
          data/01_porcessed/denue_maestro_reporte.csv  (conflictos y posibles duplicados)

Deduplicación
  1. Llave: ID del DENUE (si falta: Clee; si falta: nombre normalizado + SCIAN + coords).
  2. Si un mismo ID aparece en varias descargas se verifica que Clee, nombre, razón
     social, SCIAN y coordenadas coincidan. Si no coinciden se conserva la versión de la
     descarga más reciente (fecha del archivo INEGI_DENUE_ddmmaaaa) y se reporta.
  3. Posibles duplicados con ID DISTINTO (mismo nombre propio normalizado, misma clase
     SCIAN, a ≤ DUP_RADIO_M): solo se marcan (columna posible_duplicado_de), NO se
     eliminan: el DENUE puede registrar dos unidades reales en el mismo predio.

Columnas nuevas
  carpetas_denue     todas las descargas donde aparece el registro
  en_filtro_estudio  True si entró por alguna descarga del estudio (SCIAN de la literatura)
  grupos_estudio     cuáles (alimentos, textil, …)
  sector_scian       2 dígitos del SCIAN
"""

#%%
import re
import sys
from pathlib import Path

import numpy as np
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


ROOT = encontrar_raiz()
sys.path.insert(0, str(ROOT / "scripts" / "denue"))
from nombres import es_generico, normalizar_nombre  # noqa: E402

ENTRADA = ROOT / "data" / "01_porcessed" / "filtro_geografico"
SALIDA = ROOT / "data" / "01_porcessed" / "denue_maestro_cuenca.csv"
REPORTE = ROOT / "data" / "01_porcessed" / "denue_maestro_reporte.csv"

COL_NOMBRE, COL_RAZON = "Nombre de la Unidad Económica", "Razón social"
COL_SCIAN = "Código de la clase de actividad SCIAN"
CAMPOS_CONTROL = ["Clee", COL_NOMBRE, COL_RAZON, COL_SCIAN, "Latitud", "Longitud"]
DUP_RADIO_M = 50


def fecha_archivo(nombre) -> pd.Timestamp:
    m = re.search(r"(\d{2})(\d{2})(\d{4})", str(nombre))
    return pd.Timestamp(f"{m[3]}-{m[2]}-{m[1]}") if m else pd.NaT


#%% Lectura
partes = []
for f in sorted(ENTRADA.glob("denue_*.csv")):
    d = pd.read_csv(f, dtype=str, encoding="utf-8-sig")
    faltan = {"carpeta_denue", "modo_filtro"} - set(d.columns)
    if faltan:
        raise ValueError(f"{f.name} no trae {faltan}: vuelve a correr 01_filtro_gepgrafico_scian.py")
    partes.append(d)
    print(f"{f.name:65s} {d['modo_filtro'].iat[0] if len(d) else '':8s} {len(d):>7,}")
todo = pd.concat(partes, ignore_index=True)
todo["fecha_descarga"] = todo["archivo_denue"].map(fecha_archivo)
print(f"Registros (con repetidos): {len(todo):,}")

#%% Llave de deduplicación
nombre_norm = todo[COL_NOMBRE].map(normalizar_nombre)
llave_respaldo = (nombre_norm + "|" + todo[COL_SCIAN].fillna("") + "|"
                  + pd.to_numeric(todo["Latitud"], errors="coerce").round(5).astype(str) + "|"
                  + pd.to_numeric(todo["Longitud"], errors="coerce").round(5).astype(str))
todo["llave"] = ("ID:" + todo["ID"]).where(todo["ID"].notna(),
                 ("CLEE:" + todo["Clee"]).where(todo["Clee"].notna(), "NOM:" + llave_respaldo))
print("Llave usada:", todo["llave"].str.split(":").str[0].value_counts().to_dict())

#%% Conflictos entre versiones del mismo registro
reporte = []
rep = todo[todo.duplicated("llave", keep=False)]
for campo in CAMPOS_CONTROL:
    n = rep.groupby("llave")[campo].nunique(dropna=False)
    for llave in n[n > 1].index:
        vals = rep.loc[rep["llave"] == llave, ["carpeta_denue", campo]]
        reporte.append({"tipo": "conflicto_mismo_id", "llave": llave, "campo": campo,
                        "detalle": "; ".join(f"{c}={v}" for c, v in vals.values)})
print(f"Registros repetidos entre descargas: {rep['llave'].nunique():,} | "
      f"con algún campo distinto: {len({r['llave'] for r in reporte})}")

#%% Una fila por registro (la versión más reciente) + procedencia
todo = todo.sort_values("fecha_descarga", ascending=False, kind="stable")
agg = todo.groupby("llave").agg(
    carpetas_denue=("carpeta_denue", lambda s: "; ".join(sorted(set(s)))),
    en_filtro_estudio=("modo_filtro", lambda s: (s == "estudio").any()),
    grupos_estudio=("carpeta_denue", lambda s: "; ".join(sorted(
        {c.removeprefix("denue_") for c, m in zip(s, todo.loc[s.index, "modo_filtro"])
         if m == "estudio"}))),
)
maestro = (todo.drop_duplicates("llave", keep="first")
           .drop(columns=["carpeta_denue", "modo_filtro"])
           .join(agg, on="llave"))
maestro["sector_scian"] = maestro[COL_SCIAN].str[:2]

#%% Posibles duplicados con ID distinto (mismo nombre propio + SCIAN, muy cerca)
maestro["nombre_norm"] = maestro[COL_NOMBRE].map(normalizar_nombre)
propio = ~maestro[COL_NOMBRE].map(es_generico) & maestro["nombre_norm"].ne("")
maestro["posible_duplicado_de"] = ""
lat = np.radians(pd.to_numeric(maestro["Latitud"], errors="coerce"))
lon = np.radians(pd.to_numeric(maestro["Longitud"], errors="coerce"))
n_dup = 0
for _, g in maestro[propio].groupby(["nombre_norm", COL_SCIAN]):
    if len(g) < 2:
        continue
    la, lo = lat[g.index].values, lon[g.index].values
    h = (np.sin((la[:, None] - la[None, :]) / 2) ** 2
         + np.cos(la[:, None]) * np.cos(la[None, :]) * np.sin((lo[:, None] - lo[None, :]) / 2) ** 2)
    dist_m = 2 * 6371000 * np.arcsin(np.sqrt(h))
    for i, idx in enumerate(g.index):
        cerca = [g.at[j, "ID"] for k, j in enumerate(g.index) if k != i and dist_m[i, k] <= DUP_RADIO_M]
        if cerca:
            n_dup += 1
            maestro.at[idx, "posible_duplicado_de"] = "; ".join(cerca)
            reporte.append({"tipo": "posible_duplicado_id_distinto", "llave": f"ID:{g.at[idx, 'ID']}",
                            "campo": COL_NOMBRE,
                            "detalle": f"{g.at[idx, COL_NOMBRE]} | SCIAN {g.at[idx, COL_SCIAN]} "
                                       f"| ≤{DUP_RADIO_M} m de ID {', '.join(cerca)}"})
print(f"Posibles duplicados con ID distinto (marcados, no eliminados): {n_dup}")

#%% Guardar
maestro = maestro.drop(columns=["llave", "nombre_norm"])
maestro.to_csv(SALIDA, index=False, encoding="utf-8-sig")
pd.DataFrame(reporte, columns=["tipo", "llave", "campo", "detalle"]).to_csv(
    REPORTE, index=False, encoding="utf-8-sig")
print(f"\nDENUE maestro: {len(maestro):,} establecimientos -> {SALIDA.relative_to(ROOT)}")
print(f"  en filtro del estudio: {maestro['en_filtro_estudio'].sum():,} "
      f"| solo padrón: {(~maestro['en_filtro_estudio']).sum():,}")
print("  por sector SCIAN:", maestro["sector_scian"].value_counts().to_dict())
print(f"Reporte -> {REPORTE.relative_to(ROOT)}")
