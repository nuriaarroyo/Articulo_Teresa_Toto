"""
Paso 1b – PTAR de la cuenca consolidadas: aplica las decisiones de revisión manual
sobre los registros del mismo usuario y deja la tabla de PTAR con la que trabajan
el cruce (03) y los pasos siguientes.

Entradas: data/01_porcessed/ptar/ptar_inventario_2019.csv   (paso 01: los 219 registros)
          data/01_porcessed/ptar/ptar_decisiones.csv         (REGISTRO MANUAL de decisiones)
          data/teresa_excel/6_INVENTARIO_PTARI_2019_-RIO_ALTO_ATOYAC.xlsx, hoja "ptars"
          (NO. DE PLANTAS y No. DE PLANTAS EN OPERACIÓN, que no vienen en merge_usuarios_ptar)
Salida  : data/01_porcessed/ptar/ptar_cuenca_2019.csv

1. Universo: solo registros con coordenadas válidas dentro de la cuenca (en_cuenca).
2. Decisiones (columna 'accion' de ptar_decisiones.csv; un CONSECUTIVO que no aparece
   ahí se MANTIENE tal cual):
     MANTENER          el registro se queda como está
     DESCARTAR         registro duplicado de 'integrar_en'; se elimina sin sumar nada
     SUMAR_A_COMPLEJO  planta del mismo complejo que 'integrar_en': se elimina como fila,
                       pero sus gastos (instalado y de operación) y su número de plantas
                       se suman al registro 'integrar_en'
     SALIDA_ADICIONAL  misma planta que 'integrar_en' con otro destino del agua: se elimina
                       como fila y su CUERPO RECEPTOR O REUSO se agrega al de 'integrar_en'
                       separado por " ; " (no se suman gastos ni plantas)
   'no_plantas_final' (opcional) fija el número de plantas del registro que se queda.
3. Se recalculan id_usuario, n_ptar_usuario, ptar_mismo_usuario y tipo_usuario sobre la
   tabla consolidada.

Columnas nuevas
  no_plantas_inventario   NO. DE PLANTAS tal como lo trae el inventario
  no_plantas_operacion    No. DE PLANTAS EN OPERACIÓN del inventario
  no_plantas              número de plantas después de las decisiones
  consecutivos_integrados CONSECUTIVO de todos los registros que representa esta fila
  decision, decision_comentario   lo que dice ptar_decisiones.csv para esta fila
"""

#%%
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
DIR_PTAR = ROOT / "data" / "01_porcessed" / "ptar"
ENTRADA = DIR_PTAR / "ptar_inventario_2019.csv"
DECISIONES = DIR_PTAR / "ptar_decisiones.csv"
INVENTARIO = ROOT / "data" / "teresa_excel" / "6_INVENTARIO_PTARI_2019_-RIO_ALTO_ATOYAC.xlsx"
SALIDA = DIR_PTAR / "ptar_cuenca_2019.csv"

RADIO_COMPLEJO_KM = 1.0          # igual que en 01_ptar_en_cuenca.py
ACCIONES = {"MANTENER", "DESCARTAR", "SUMAR_A_COMPLEJO", "SALIDA_ADICIONAL"}
GASTOS = ["GASTO INSTALADO (l/s)", "GASTO DE OPERACIÓN (l/s)"]
RECEPTOR = "CUERPO RECEPTOR O REUSO"

#%% Lectura
ptar = pd.read_csv(ENTRADA, encoding="utf-8-sig")
plantas = pd.read_excel(INVENTARIO, sheet_name="ptars")
plantas.columns = [" ".join(str(c).split()) for c in plantas.columns]
plantas = plantas[["CONSECUTIVO", "NO. DE PLANTAS", "No. DE PLANTAS EN OPERACIÓN"]].rename(
    columns={"NO. DE PLANTAS": "no_plantas_inventario",
             "No. DE PLANTAS EN OPERACIÓN": "no_plantas_operacion"})
ptar = ptar.merge(plantas, on="CONSECUTIVO", how="left", validate="1:1")

dec = pd.read_csv(DECISIONES, encoding="utf-8-sig")
dec["accion"] = dec["accion"].str.strip().str.upper()
dec["integrar_en"] = pd.to_numeric(dec["integrar_en"], errors="coerce").astype("Int64")
dec["no_plantas_final"] = pd.to_numeric(dec["no_plantas_final"], errors="coerce").astype("Int64")

# Controles del registro de decisiones
assert dec["CONSECUTIVO"].is_unique, "CONSECUTIVO repetido en ptar_decisiones.csv"
malas = set(dec["accion"]) - ACCIONES
assert not malas, f"Acciones desconocidas en ptar_decisiones.csv: {malas}"
mueve = dec[dec["accion"] != "MANTENER"]
assert mueve["integrar_en"].notna().all(), "DESCARTAR / SUMAR / SALIDA requieren 'integrar_en'"
destino = dec.set_index("CONSECUTIVO")["accion"]
encadenado = mueve[mueve["integrar_en"].map(destino).fillna("MANTENER") != "MANTENER"]
assert encadenado.empty, f"'integrar_en' apunta a un registro que también se elimina: {encadenado['CONSECUTIVO'].tolist()}"
fuera = set(dec["CONSECUTIVO"]) | set(mueve["integrar_en"].astype(int))
fuera -= set(ptar.loc[ptar["en_cuenca"], "CONSECUTIVO"])
if fuera:
    print(f"AVISO: decisiones sobre registros fuera de la cuenca (se ignoran): {sorted(fuera)}")

#%% 1. Universo: PTAR con coordenadas dentro de la cuenca
cuenca = ptar[ptar["en_cuenca"]].copy().set_index("CONSECUTIVO")
print(f"Inventario: {len(ptar)} registros | dentro de la cuenca: {len(cuenca)}")

#%% 2. Decisiones
cuenca["no_plantas"] = cuenca["no_plantas_inventario"].astype("Int64")
cuenca["consecutivos_integrados"] = cuenca.index.astype(str)
cuenca = cuenca.join(dec.set_index("CONSECUTIVO")[["accion", "comentario"]]
                     .rename(columns={"accion": "decision", "comentario": "decision_comentario"}))
cuenca["decision"] = cuenca["decision"].fillna("MANTENER")

for _, d in mueve.iterrows():
    c, k = d["CONSECUTIVO"], int(d["integrar_en"])
    if c not in cuenca.index or k not in cuenca.index:
        continue
    if d["accion"] == "SUMAR_A_COMPLEJO":
        for g in GASTOS:
            cuenca.loc[k, g] = cuenca.loc[k, g] + cuenca.loc[c, g]
        cuenca.loc[k, "no_plantas"] += cuenca.loc[c, "no_plantas"]
    elif d["accion"] == "SALIDA_ADICIONAL":
        cuenca.loc[k, RECEPTOR] = f"{cuenca.loc[k, RECEPTOR]} ; {cuenca.loc[c, RECEPTOR]}"
    cuenca.loc[k, "consecutivos_integrados"] += f", {c}"

for c, n in dec.dropna(subset=["no_plantas_final"]).set_index("CONSECUTIVO")["no_plantas_final"].items():
    if c in cuenca.index:
        cuenca.loc[c, "no_plantas"] = n

eliminados = cuenca[cuenca["decision"] != "MANTENER"]
cuenca = cuenca[cuenca["decision"] == "MANTENER"].reset_index()
print(f"Eliminados por decisión: {len(eliminados)} "
      f"({eliminados['decision'].value_counts().to_dict()}) -> {len(cuenca)} registros")

#%% 3. Recalcular la agrupación por usuario en la tabla consolidada
cuenca["n_ptar_usuario"] = cuenca.groupby("id_usuario")["CONSECUTIVO"].transform("size")
cuenca["ptar_mismo_usuario"] = cuenca.groupby("id_usuario")["CONSECUTIVO"].transform(
    lambda s: [", ".join(str(x) for x in s if x != c) for c in s]).values


def tipo_usuario(g: pd.DataFrame) -> str:
    if len(g) == 1:
        return "UNICA"
    la, lo = np.radians(g["lat"].values), np.radians(g["lon"].values)
    h = (np.sin((la[:, None] - la) / 2) ** 2
         + np.cos(la[:, None]) * np.cos(la) * np.sin((lo[:, None] - lo) / 2) ** 2)
    dmax = (2 * 6371 * np.arcsin(np.sqrt(h))).max()
    return "COMPLEJO" if dmax <= RADIO_COMPLEJO_KM else "MULTISEDE"


cuenca["tipo_usuario"] = cuenca["id_usuario"].map(
    cuenca.groupby("id_usuario").apply(tipo_usuario, include_groups=False))

#%% Resumen y salida
print(f"\nPTAR de la cuenca (registros): {len(cuenca)}")
print(f"Plantas físicas (no_plantas):  {cuenca['no_plantas'].sum()}")
print(f"Usuarios distintos:            {cuenca['id_usuario'].nunique()}")
print("PTAR por usuario:", cuenca.groupby("id_usuario").size().value_counts().sort_index().to_dict())
print("tipo_usuario:", cuenca["tipo_usuario"].value_counts().to_dict())
integrados = cuenca[cuenca["consecutivos_integrados"].str.contains(",")]
if len(integrados):
    print("\nRegistros que integran a otros:")
    print(integrados[["CONSECUTIVO", "consecutivos_integrados", "no_plantas", *GASTOS, RECEPTOR]]
          .to_string(index=False))

cuenca.to_csv(SALIDA, index=False, encoding="utf-8-sig")
print(f"\n-> {SALIDA.relative_to(ROOT)}")
