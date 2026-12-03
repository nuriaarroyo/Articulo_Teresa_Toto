"""
Paso 3b – SECCIÓN 2 del cruce: candidatos por proximidad + giro para las PTAR que NO se
emparejaron por nombre (sección 1: pasos 03, 04 y 04b).

Correr después de 04 (usa el estado de la auditoría de la sección 1):
    03 -> 04 -> 04b (resultados sección 1) -> 03b (sección 2)

Universo: PTAR cuyo estado_final en ptar_usuarios_denue.csv es
    SIN_USUARIO                    ningún candidato por nombre
    RECHAZADO                      el candidato por nombre se rechazó en la auditoría
    SUGERIDO_POR_GRUPO (sin rev.)  sin nombre propio; otra PTAR del mismo usuario tiene DENUE

Entradas: data/01_porcessed/ptar/ptar_cuenca_2019.csv                (paso 01b)
          data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv (paso 04)
          data/01_porcessed/denue_maestro_cuenca.csv                 (paso 02)
Salidas : outputs/01_cruce_ptar_denue/seccion2_proximidad_giro/
  postulados_proximidad_giro.csv   EDITABLE. Una fila por par PTAR–establecimiento postulado
                                   (hasta N_POSTULADOS por PTAR). Llenar 'validacion' (SI / NO)
                                   y 'comentario'. Al volver a correr se conservan por
                                   (CONSECUTIVO, denue_ID).
  resumen_postulados.csv           una fila por PTAR: nivel del primer postulado, cuántos
                                   compatibles hay y, si ya se validó, el establecimiento elegido

Método (no usa el nombre)
  1. Actividad compatible: si la PTAR tiene sector de la revisión manual (rev_sector), su
     subsector SCIAN (giros.SECTOR_A_SCIAN); si no, el giro CONAGUA (giros.GIRO_A_SCIAN).
  2. Distancia ≤ RADIO_KM (el 75 % de los usuarios validados por nombre está a ≤ 0.3 km).
  3. Orden: primero los no asignados ya a otra PTAR, luego los grandes (≥ 51 personas: el
     84 % de los usuarios validados por nombre lo son) y luego los más cercanos.
  4. En las PTAR RECHAZADAS se excluye el candidato que se rechazó.
  5. En las SUGERIDO_POR_GRUPO se agrega además el establecimiento del grupo (fuente = GRUPO),
     aunque esté fuera del radio: su distancia ayuda a ver si es otra sede.
  nivel (del primer postulado por proximidad)
     FUERTE  grande, a ≤ RADIO_FUERTE_KM y único grande compatible libre en el radio
     MEDIA   grande (≥ 51 personas)
     DEBIL   chico, o ya asignado a otra PTAR
"""

#%%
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


sys.stdout.reconfigure(encoding="utf-8")
ROOT = encontrar_raiz()
sys.path.insert(0, str(ROOT / "scripts" / "denue"))
from giros import prefijos_giro, prefijos_sector, sector_compatible  # noqa: E402

PTAR_CSV = ROOT / "data" / "01_porcessed" / "ptar" / "ptar_cuenca_2019.csv"
RES_CSV = ROOT / "data" / "01_porcessed" / "cruce_ptar_denue" / "ptar_usuarios_denue.csv"
DENUE_CSV = ROOT / "data" / "01_porcessed" / "denue_maestro_cuenca.csv"
SALIDA = ROOT / "outputs" / "01_cruce_ptar_denue" / "seccion2_proximidad_giro"
POSTULADOS = SALIDA / "postulados_proximidad_giro.csv"

RADIO_KM = 0.5
RADIO_FUERTE_KM = 0.3
N_POSTULADOS = 3
ESTRATO_GRANDE = 4           # ≥ "51 a 100 personas"
UNIVERSO = ["SIN_USUARIO", "RECHAZADO", "SUGERIDO_POR_GRUPO (sin revisar)"]
EDITABLES = ["validacion", "comentario"]

COL_NOMBRE, COL_RAZON = "Nombre de la Unidad Económica", "Razón social"
COL_SCIAN = "Código de la clase de actividad SCIAN"
COL_ESTRATO = "Descripcion estrato personal ocupado"
ORDEN_ESTRATO = {"0 a 5 personas": 0, "6 a 10 personas": 1, "11 a 30 personas": 2,
                 "31 a 50 personas": 3, "51 a 100 personas": 4, "101 a 250 personas": 5,
                 "251 y más personas": 6}
COLS_DIRECCION = ["Nombre de la vialidad", "Número exterior o kilómetro",
                  "Nombre de asentamiento humano",
                  "Corredor industrial, centro comercial o mercado público", "Localidad"]


def norm_id(s: pd.Series) -> pd.Series:
    return s.astype(str).str.replace(r"\.0$", "", regex=True).replace({"nan": pd.NA, "<NA>": pd.NA})


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    h = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * np.arcsin(np.sqrt(h))


#%% Lectura
ptar = pd.read_csv(PTAR_CSV, encoding="utf-8-sig")
res = pd.read_csv(RES_CSV, encoding="utf-8-sig", dtype=str)
res["CONSECUTIVO"] = res["CONSECUTIVO"].astype(int)
for c in ["mejor_denue_ID", "final_denue_ID", "denue_sugerido_por_grupo"]:
    res[c] = norm_id(res[c])
denue = pd.read_csv(DENUE_CSV, dtype=str, encoding="utf-8-sig")
denue["lat"] = pd.to_numeric(denue["Latitud"], errors="coerce")
denue["lon"] = pd.to_numeric(denue["Longitud"], errors="coerce")
denue["estrato_n"] = denue[COL_ESTRATO].map(ORDEN_ESTRATO)
denue["direccion"] = denue[COLS_DIRECCION].fillna("").astype(str).agg(" ".join, axis=1).str.strip()
scian = denue[COL_SCIAN].fillna("").values
SALIDA.mkdir(parents=True, exist_ok=True)

# Establecimientos ya asignados (sección 1) -> a qué PTAR
asignado = (res[res["final_denue_ID"].notna()]
            .groupby("final_denue_ID")["CONSECUTIVO"].agg(lambda s: ", ".join(map(str, s))))
uni = (res[res["estado_final"].isin(UNIVERSO)]
       [["CONSECUTIVO", "estado_final", "mejor_denue_ID", "denue_sugerido_por_grupo"]]
       .merge(ptar, on="CONSECUTIVO"))
print(f"Sección 2 – universo: {len(uni)} PTAR | {uni['estado_final'].value_counts().to_dict()}")


#%% Postulados
def fila(p, comun, d, dist, fuente, rango, nivel, n_comp, n_grandes):
    return {**comun, "fuente": fuente, "rango": rango, "nivel": nivel,
            "denue_ID": d["ID"], "denue_nombre": d[COL_NOMBRE], "denue_razon_social": d[COL_RAZON],
            "denue_scian": d[COL_SCIAN], "denue_clase_actividad": d["Nombre de clase de la actividad"],
            "denue_estrato": d[COL_ESTRATO], "denue_direccion": d["direccion"],
            "denue_municipio": d["Municipio"], "denue_lat": d["lat"], "denue_lon": d["lon"],
            "dist_km": round(float(dist), 3),
            "sector_compatible": sector_compatible(p["rev_sector"], d[COL_SCIAN]),
            "ya_asignado_a": asignado.get(d["ID"]),
            "n_compatibles_radio": n_comp, "n_grandes_libres_radio": n_grandes, "motivo": None}


filas = []
for _, p in uni.iterrows():
    pre_sector = prefijos_sector(p["rev_sector"])
    base_act, pre = (("sector_revision", pre_sector) if pre_sector
                     else ("giro_conagua", prefijos_giro(p["TIPO DE INDUSTRIA O GIRO"])))
    comun = {"CONSECUTIVO": p["CONSECUTIVO"], "usuario": p["usuario"],
             "id_usuario": p["id_usuario"], "estado_seccion1": p["estado_final"],
             "municipio": p["MUNICIPIO"], "localidad_ptar": p["LOCALIDAD"],
             "giro_conagua": p["TIPO DE INDUSTRIA O GIRO"], "rev_sector": p["rev_sector"],
             "base_actividad": base_act, "scian_compatibles": " ".join(pre),
             "ptar_lat": p["lat"], "ptar_lon": p["lon"]}
    dist = haversine_km(p["lat"], p["lon"], denue["lat"].values, denue["lon"].values)

    # Establecimiento sugerido por el grupo (otra PTAR del mismo usuario)
    g = p["denue_sugerido_por_grupo"]
    if pd.notna(g) and (denue["ID"] == g).any():
        j = np.flatnonzero(denue["ID"].values == g)[0]
        filas.append(fila(p, comun, denue.iloc[j], dist[j], "GRUPO", 0, None, None, None))

    ok = ((dist <= RADIO_KM) & np.array([s.startswith(pre) for s in scian])) if pre \
        else np.zeros(len(denue), bool)
    c = denue[ok].assign(dist_km=dist[ok])
    if p["estado_final"] == "RECHAZADO":
        c = c[c["ID"] != p["mejor_denue_ID"]]
    if c.empty:
        filas.append({**comun, "fuente": "PROXIMIDAD_GIRO", "rango": None, "nivel": None,
                      "motivo": f"sin establecimientos compatibles a ≤ {RADIO_KM} km"})
        continue
    c["libre"] = ~c["ID"].isin(asignado.index)
    c["grande"] = c["estrato_n"].fillna(-1) >= ESTRATO_GRANDE
    c = c.sort_values(["libre", "grande", "dist_km"], ascending=[False, False, True])
    n_grandes = int((c["grande"] & c["libre"]).sum())
    top = c.iloc[0]
    if top["grande"] and top["libre"]:
        nivel = "FUERTE" if n_grandes == 1 and top["dist_km"] <= RADIO_FUERTE_KM else "MEDIA"
    else:
        nivel = "DEBIL"
    for r, (_, d) in enumerate(c.head(N_POSTULADOS).iterrows(), start=1):
        filas.append(fila(p, comun, d, d["dist_km"], "PROXIMIDAD_GIRO", r,
                          nivel if r == 1 else None, len(c), n_grandes))

post = pd.DataFrame(filas)
post["denue_ID"] = post["denue_ID"].astype("string")
post["rango"] = post["rango"].astype("Int64")

#%% Conservar lo ya revisado (validacion / comentario) por (CONSECUTIVO, denue_ID)
post[EDITABLES] = ""
if POSTULADOS.exists():
    prev = pd.read_csv(POSTULADOS, encoding="utf-8-sig", dtype=str).fillna("")
    prev["CONSECUTIVO"] = prev["CONSECUTIVO"].astype(float).astype(int)
    prev["denue_ID"] = prev["denue_ID"].str.replace(r"\.0$", "", regex=True)
    prev = prev[(prev[EDITABLES] != "").any(axis=1)][["CONSECUTIVO", "denue_ID", *EDITABLES]]
    clave = ["CONSECUTIVO", "denue_ID"]
    post = post.drop(columns=EDITABLES).merge(prev, on=clave, how="left")
    post[EDITABLES] = post[EDITABLES].fillna("")
    perdidas = prev.merge(post[clave], on=clave, how="left", indicator=True)
    perdidas = perdidas[perdidas["_merge"] == "left_only"]
    if len(perdidas):
        arch = SALIDA / "postulados_huerfanos.csv"
        perdidas.drop(columns="_merge").to_csv(arch, index=False, encoding="utf-8-sig")
        print(f"AVISO: {len(perdidas)} revisiones ya no corresponden a un postulado -> {arch.name}")
post = post.sort_values(["CONSECUTIVO", "rango"], na_position="last")
post.to_csv(POSTULADOS, index=False, encoding="utf-8-sig")

#%% Resumen por PTAR
prox = post[post["fuente"] == "PROXIMIDAD_GIRO"].drop_duplicates("CONSECUTIVO")
elegido = (post[post["validacion"].str.upper().eq("SI")]
           .groupby("CONSECUTIVO")["denue_ID"].agg(lambda s: ", ".join(s.dropna())))
grupo = post[post["fuente"] == "GRUPO"].set_index("CONSECUTIVO")
resumen = uni[["CONSECUTIVO", "usuario", "estado_final", "rev_sector"]].rename(
    columns={"estado_final": "estado_seccion1"}).merge(
    prox[["CONSECUTIVO", "base_actividad", "nivel", "denue_ID", "denue_nombre", "denue_estrato",
          "dist_km", "n_compatibles_radio", "n_grandes_libres_radio", "motivo"]]
    .rename(columns={"denue_ID": "primer_denue_ID", "denue_nombre": "primer_denue_nombre",
                     "denue_estrato": "primer_estrato", "dist_km": "primer_dist_km"}),
    on="CONSECUTIVO", how="left")
resumen["grupo_denue_ID"] = resumen["CONSECUTIVO"].map(grupo["denue_ID"])
resumen["grupo_dist_km"] = resumen["CONSECUTIVO"].map(grupo["dist_km"])
resumen["nivel"] = resumen["nivel"].fillna("SIN_CANDIDATO")
resumen["validado_denue_ID"] = resumen["CONSECUTIVO"].map(elegido)
resumen.to_csv(SALIDA / "resumen_postulados.csv", index=False, encoding="utf-8-sig")

print(f"\nPostulados por proximidad + giro (≤ {RADIO_KM} km):")
print("  nivel del primer postulado:", resumen["nivel"].value_counts().to_dict())
print("  base de actividad:", resumen["base_actividad"].value_counts().to_dict())
print(f"  con sugerencia del grupo: {resumen['grupo_denue_ID'].notna().sum()}")
print(f"  ya revisadas (validacion = SI): {resumen['validado_denue_ID'].notna().sum()}")
print(f"\n-> {SALIDA.relative_to(ROOT)}/postulados_proximidad_giro.csv (editable), resumen_postulados.csv")
