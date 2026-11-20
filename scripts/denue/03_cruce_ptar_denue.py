"""
Paso 3 – Cruce PTAR (inventario CONAGUA 2019) ↔ DENUE maestro de la cuenca:
¿qué establecimiento del DENUE es el usuario (dueño) de cada PTAR?

Entradas: data/01_porcessed/ptar/ptar_inventario_2019.csv    (scripts/denue/01_ptar_en_cuenca.py)
          data/01_porcessed/denue_maestro_cuenca.csv          (scripts/denue/02_denue_maestro.py)
Salidas : data/01_porcessed/cruce_ptar_denue/candidatos.csv    todos los pares evaluados y clasificados
          data/01_porcessed/cruce_ptar_denue/resumen_ptar.csv  una fila por PTAR con su mejor candidato

1. Generación de candidatos (bloqueo, para no comparar 219 × 31 000 pares a ciegas)
   - por NOMBRE: índice invertido palabra -> establecimientos. Para cada palabra
     informativa de la PTAR se buscan palabras iguales o parecidas (≥ RATIO_PALABRA)
     en el vocabulario del DENUE, y siglas (MIM ~ MEXICANA DE INDUSTRIAS Y MARCAS).
   - por PROXIMIDAD: todo establecimiento a ≤ RADIO_MISMO_PREDIO_KM.
2. Similitud de nombre (nombres.py normaliza: formas jurídicas, acentos, sinónimos)
   - cada palabra pesa por su rareza (IDF) en ~31 000 nombres del DENUE
   - parcial  = % del nombre corto que aparece en el largo
   - completa = % del nombre largo cubierto
   - peso_comun ≥ PESO_MIN: se exige compartir al menos una palabra poco frecuente
     (aparece en ≤ DF_INFORMATIVA nombres del DENUE)
3. Clasificación: el requisito de nombre crece con la distancia
      ALTA            ≤ 1 km  y parcial ≥ 85
      MEDIA           ≤ 1 km  y parcial ≥ 70,  o  1–5 km, parcial ≥ 85 y completa ≥ 50
      (siglas sueltas valen como parcial 70: solo llegan a MEDIA y a ≤ 1 km;
       DENUE sin nombre propio —"… SIN NOMBRE"— nunca coincide por nombre)
      MEDIA (marca)   ≤ 1 km y comparten una palabra casi única (≤ DF_MARCA nombres),
                      p. ej. SCHNEIDER ELECTRIC MEXICO ~ SCHNEIDER INDUSTRIAL TLAXCALA
      BAJA            5–15 km, parcial ≥ 85 y completa ≥ 75
      SOLO_NOMBRE     > 15 km o PTAR sin coordenadas: parcial y completa ≥ 90 y mismo municipio
      SOLO_PROXIMIDAD ≤ 0.2 km sin coincidencia de nombre (no cuenta como coincidencia)
4. Evidencia adicional (columnas, no cambian la clase; sirven para validar y ordenar)
   mismo_municipio, giro_compatible (giro CONAGUA vs sector SCIAN), sim_direccion
   (dirección del inventario vs calle/colonia/localidad DENUE), estrato de personal.

Nada se acepta automáticamente: las salidas son candidatos para validar.
"""

#%%
import math
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher, get_close_matches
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
from nombres import (es_generico, normalizar_nombre, palabras, sigla,  # noqa: E402
                     sin_acentos, variantes_nombre)

PTAR_CSV = ROOT / "data" / "01_porcessed" / "ptar" / "ptar_inventario_2019.csv"
DENUE_CSV = ROOT / "data" / "01_porcessed" / "denue_maestro_cuenca.csv"
SALIDA = ROOT / "data" / "01_porcessed" / "cruce_ptar_denue"

# Parámetros (ajustables)
RADIO_ALTA_KM, RADIO_MEDIA_KM, RADIO_BAJA_KM = 1.0, 5.0, 15.0
RADIO_MISMO_PREDIO_KM = 0.2
UMBRAL_FUERTE, UMBRAL_MEDIO = 85, 70
UMBRAL_COMPLETA_MEDIA, UMBRAL_COMPLETA_BAJA, UMBRAL_SOLO_NOMBRE = 50, 75, 90
DF_INFORMATIVA = 30          # palabra "poco frecuente": aparece en ≤ 30 nombres del DENUE
DF_MARCA = 5                 # palabra casi única (marca): aparece en ≤ 5 nombres del DENUE
DF_MAX_BLOQUEO = 400        # palabras más comunes no generan candidatos por sí solas
RATIO_PALABRA = 0.85         # similitud mínima entre palabras (errores de escritura)

COL_NOMBRE, COL_RAZON = "Nombre de la Unidad Económica", "Razón social"
COL_SCIAN = "Código de la clase de actividad SCIAN"
COLS_DIRECCION = ["Nombre de la vialidad", "Nombre de entre vialidad 1",
                  "Nombre de asentamiento humano", "Localidad",
                  "Corredor industrial, centro comercial o mercado público",
                  "Número exterior o kilómetro", "Código Postal"]

# Giro del inventario CONAGUA -> prefijos SCIAN compatibles
GIRO_A_SCIAN = {
    "INDUSTRIAL": ("31", "32", "33"), "AGROPECUARIO": ("11",), "PECUARIO": ("11",),
    "MINERIA": ("21", "327"), "ALMACENAMIENTO Y DISTRIBUCION DE PETROLEO Y GAS": ("49", "43", "46"),
    "SERVICIOS": ("46", "48", "49", "56", "62", "81", "33"),
}


def norm_txt(s) -> str:
    return " ".join(sin_acentos(str(s)).upper().split()) if isinstance(s, str) else ""


#%% Lectura y preparación
ptar = pd.read_csv(PTAR_CSV, encoding="utf-8-sig")
denue = pd.read_csv(DENUE_CSV, dtype=str, encoding="utf-8-sig")
denue["lat"] = pd.to_numeric(denue["Latitud"], errors="coerce")
denue["lon"] = pd.to_numeric(denue["Longitud"], errors="coerce")
print(f"PTAR: {len(ptar)} | DENUE maestro: {len(denue):,}")

ptar["variantes"] = ptar["usuario"].map(variantes_nombre)
denue["variantes"] = [
    list(dict.fromkeys(v for v in (normalizar_nombre(a), normalizar_nombre(b)) if v))
    for a, b in zip(denue[COL_NOMBRE], denue[COL_RAZON])
]
denue["generico"] = denue[COL_NOMBRE].map(es_generico) & denue[COL_RAZON].isna()

# IDF con el DENUE (cada establecimiento cuenta una vez por palabra)
df_pal = Counter(w for vs in denue["variantes"] for w in {p for v in vs for p in palabras(v)})
N = len(denue)


def idf(w: str) -> float:
    return math.log((N + 1) / (df_pal.get(w, 0) + 1)) + 1


PESO_MIN = math.log((N + 1) / (DF_INFORMATIVA + 1)) + 1   # = idf de una palabra con df = DF_INFORMATIVA

#%% Índices para generar candidatos
indice = defaultdict(set)            # palabra -> filas DENUE
indice_sigla = defaultdict(set)      # sigla -> filas DENUE
for j, vs in enumerate(denue["variantes"]):
    for v in vs:
        for w in palabras(v):
            indice[w].add(j)
        s = sigla(v)
        if s:
            indice_sigla[s].add(j)
vocab = list(indice)
vocab_por_inicial = defaultdict(list)
for w in vocab:
    vocab_por_inicial[w[0]].append(w)

_parecidas_cache: dict[str, list[str]] = {}


def parecidas(w: str) -> list[str]:
    """Palabras del vocabulario DENUE iguales o casi iguales a w (incluye SPINTEX~ESPINTEX)."""
    if w not in _parecidas_cache:
        res = {w} if w in indice else set()
        if len(w) >= 4:
            pool = vocab_por_inicial.get(w[0], []) + vocab_por_inicial.get("E", [])
            res |= set(get_close_matches(w, pool, n=10, cutoff=RATIO_PALABRA))
        _parecidas_cache[w] = sorted(res)
    return _parecidas_cache[w]


#%% Similitud de nombres
def similitud(a: str, b: str) -> tuple[float, float, float, str]:
    """(parcial %, completa %, peso_comun, palabras compartidas)."""
    pa, pb = palabras(a), palabras(b)
    if not pa or not pb:
        return 0.0, 0.0, 0.0, ""
    por_palabras = _similitud_palabras(pa, pb)
    # sigla de un lado contra una palabra del otro (MIM ~ MEXICO INDUSTRIAS MARCAS).
    # Evidencia débil: vale como parcial = UMBRAL_MEDIO y completa = 50, así solo
    # puede llegar a MEDIA y solo si además está a ≤ 1 km.
    for x, y in ((a, pb), (b, pa)):
        s = sigla(x)
        if s and s in y and idf(s) >= PESO_MIN and por_palabras[0] < UMBRAL_MEDIO:
            return float(UMBRAL_MEDIO), 50.0, round(idf(s), 2), f"sigla:{s}"
    return por_palabras


def _similitud_palabras(pa: list[str], pb: list[str]) -> tuple[float, float, float, str]:
    corto, largo = (pa, pb) if sum(map(idf, pa)) <= sum(map(idf, pb)) else (pb, pa)
    comun, peso, total = [], 0.0, 0.0
    for w in corto:
        total += idf(w)
        mejor = max(largo, key=lambda x: SequenceMatcher(None, w, x).ratio())
        r = 1.0 if w == mejor else (   # parecido aproximado solo en palabras de ≥ 5 letras
            SequenceMatcher(None, w, mejor).ratio() if min(len(w), len(mejor)) >= 5 else 0)
        if r >= RATIO_PALABRA:
            peso += min(idf(w), idf(mejor)) * r
            comun.append(w if w == mejor else f"{w}~{mejor}")
    total_largo = sum(idf(w) for w in largo)
    return (round(100 * peso / total, 1), round(min(100, 100 * peso / total_largo), 1),
            round(peso, 2), " ".join(comun))


def mejor_similitud(vs_a, vs_b):
    mejor = (0.0, 0.0, 0.0, "", "", "")
    for a in vs_a:
        for b in vs_b:
            p, comp, w, c = similitud(a, b)
            if (p, comp, w) > mejor[:3]:
                mejor = (p, comp, w, c, a, b)
    return mejor


def sim_direccion(dir_ptar: str, dir_denue: str) -> float:
    """% de palabras de la dirección del inventario que aparecen en la del DENUE."""
    a = {w for w in norm_txt(dir_ptar).replace(",", " ").split() if len(w) >= 3 or w.isdigit()}
    a -= {"SIN", "CARRETERA", "CALLE", "AVENIDA", "COL", "COLONIA", "NUM", "KM", "PUEBLA",
          "TLAXCALA", "FEDERAL", "LOTE", "MANZANA", "PARQUE", "INDUSTRIAL", "DATO"}
    if not a:
        return np.nan
    b = set(norm_txt(dir_denue).split())
    return round(100 * len(a & b) / len(a), 1)


def clasificar(parcial, completa, peso, dist, mismo_mun, generico, marca) -> str | None:
    # DENUE sin nombre propio ("FUNDICION SIN NOMBRE") no puede coincidir por nombre
    hay = peso >= PESO_MIN and not generico
    d = np.inf if pd.isna(dist) else dist
    if hay and d <= RADIO_ALTA_KM and parcial >= UMBRAL_FUERTE:
        return "ALTA"
    # Marca compartida (palabra en ≤ DF_MARCA nombres del DENUE) a ≤ 1 km:
    # "SCHNEIDER ELECTRIC MEXICO" ~ "SCHNEIDER INDUSTRIAL TLAXCALA"
    if marca and not generico and d <= RADIO_ALTA_KM and parcial < UMBRAL_MEDIO:
        return "MEDIA"
    # A más de 1 km ya no basta que el nombre corto esté contenido en el largo
    # ("FAMA" ⊂ "CERAS Y VELADORAS LA FAMA"): se pide también cubrir la mitad del largo.
    if hay and ((d <= RADIO_ALTA_KM and parcial >= UMBRAL_MEDIO)
                or (d <= RADIO_MEDIA_KM and parcial >= UMBRAL_FUERTE
                    and completa >= UMBRAL_COMPLETA_MEDIA)):
        return "MEDIA"
    if hay and d <= RADIO_BAJA_KM and parcial >= UMBRAL_FUERTE and completa >= UMBRAL_COMPLETA_BAJA:
        return "BAJA"
    if (hay and mismo_mun and parcial >= UMBRAL_SOLO_NOMBRE
            and completa >= UMBRAL_SOLO_NOMBRE):
        return "SOLO_NOMBRE"
    if d <= RADIO_MISMO_PREDIO_KM:
        return "SOLO_PROXIMIDAD"
    return None


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    h = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * np.arcsin(np.sqrt(h))


#%% Cruce
ok = ptar["estado_coord"].eq("OK").values
mun_denue = denue["Municipio"].map(norm_txt).values
scian = denue[COL_SCIAN].fillna("").values
dir_denue = denue[COLS_DIRECCION].fillna("").astype(str).agg(" ".join, axis=1).values

filas = []
for i, p in ptar.iterrows():
    # candidatos por nombre
    cand = set()
    for v in p["variantes"]:
        for w in palabras(v):
            for w2 in parecidas(w):
                if df_pal.get(w2, 0) <= DF_MAX_BLOQUEO:
                    cand |= indice[w2]
            cand |= indice_sigla.get(w, set())
        s = sigla(v)
        if s:
            cand |= indice.get(s, set())
    # distancias y candidatos por proximidad
    if ok[i]:
        dist = haversine_km(p["lat"], p["lon"], denue["lat"].values, denue["lon"].values)
        cand |= set(np.flatnonzero(dist <= RADIO_MISMO_PREDIO_KM))
    else:
        dist = np.full(len(denue), np.nan)

    # marca: coincidencia EXACTA (el parecido aproximado da PLATA~PLANTA, TENIDOS~TEJIDOS)
    marcas_ptar = {w for v in p["variantes"] for w in palabras(v)
                   if len(w) >= 4 and 0 < df_pal.get(w, 0) <= DF_MARCA}
    muns_ptar = {norm_txt(p["MUNICIPIO"]), norm_txt(p.get("mun_espacial"))} - {""}
    giro = norm_txt(p["TIPO DE INDUSTRIA O GIRO"])
    prefijos = GIRO_A_SCIAN.get(giro, ())
    for j in cand:
        d = denue.iloc[j]
        parcial, completa, peso, comun, va, vb = mejor_similitud(p["variantes"], d["variantes"])
        mismo_mun = mun_denue[j] in muns_ptar
        marca = bool(marcas_ptar & {w for v in d["variantes"] for w in palabras(v)})
        clase = clasificar(parcial, completa, peso, dist[j], mismo_mun, d["generico"], marca)
        if clase is None:
            continue
        filas.append({
            "clase": clase, "CONSECUTIVO": p["CONSECUTIVO"], "usuario_ptar": p["usuario"],
            "giro_ptar": p["TIPO DE INDUSTRIA O GIRO"], "rev_sector_ptar": p.get("rev_sector"),
            "municipio_ptar": p["MUNICIPIO"], "estado_coord_ptar": p["estado_coord"],
            "proceso_ptar": p["PROCESO DE TRATAMIENTO"],
            "denue_ID": d["ID"], COL_NOMBRE: d[COL_NOMBRE], COL_RAZON: d[COL_RAZON],
            COL_SCIAN: d[COL_SCIAN], "Nombre de clase de la actividad": d["Nombre de clase de la actividad"],
            "estrato": d["Descripcion estrato personal ocupado"], "municipio_denue": d["Municipio"],
            "en_filtro_estudio": d["en_filtro_estudio"], "denue_generico": d["generico"],
            "dist_km": None if np.isnan(dist[j]) else round(float(dist[j]), 3),
            "sim_parcial": parcial, "sim_completa": completa, "peso_comun": peso,
            "palabras_comunes": comun, "variante_ptar": va, "variante_denue": vb,
            "marca_compartida": marca, "mismo_municipio": mismo_mun,
            "giro_compatible": scian[j].startswith(prefijos) if prefijos else None,
            "sim_direccion": sim_direccion(p.get("LOCALIDAD"), dir_denue[j]),
        })

cand = pd.DataFrame(filas)
orden = {"ALTA": 0, "MEDIA": 1, "BAJA": 2, "SOLO_NOMBRE": 3, "SOLO_PROXIMIDAD": 4}
cand["_o"] = cand["clase"].map(orden)
cand["evidencias"] = (cand[["mismo_municipio", "giro_compatible"]].fillna(False).astype(int).sum(1)
                      + (cand["sim_direccion"] >= 50).astype(int))
cand = (cand.sort_values(["CONSECUTIVO", "_o", "sim_parcial", "evidencias", "dist_km"],
                         ascending=[True, True, False, False, True])
        .drop(columns="_o"))

#%% Resumen por PTAR (mejor candidato con coincidencia de nombre)
con_nombre = cand[cand["clase"] != "SOLO_PROXIMIDAD"]
mejor = con_nombre.drop_duplicates("CONSECUTIVO").set_index("CONSECUTIVO")
n_clase = cand.pivot_table(index="CONSECUTIVO", columns="clase", values="denue_ID",
                           aggfunc="count", fill_value=0).add_prefix("n_")
cols_ptar = ["CONSECUTIVO", "usuario", "MUNICIPIO", "TIPO DE INDUSTRIA O GIRO", "rev_sector",
             "PROCESO DE TRATAMIENTO", "estado_coord", "en_cuenca"]
resumen = (ptar[[c for c in cols_ptar if c in ptar]].set_index("CONSECUTIVO")
           .join(mejor[["clase", "denue_ID", COL_NOMBRE, COL_RAZON, COL_SCIAN,
                        "Nombre de clase de la actividad", "estrato", "dist_km",
                        "sim_parcial", "sim_completa", "palabras_comunes", "evidencias"]]
                 .add_prefix("mejor_"))
           .join(n_clase).reset_index())
resumen["mejor_clase"] = resumen["mejor_clase"].fillna("SIN_COINCIDENCIA_NOMBRE")
# Un mismo establecimiento DENUE puede ser mejor candidato de varias PTAR (varias plantas)
resumen["denue_compartido_con"] = resumen.groupby("mejor_denue_ID")["CONSECUTIVO"].transform(
    lambda s: "; ".join(map(str, s)) if len(s) > 1 else "")

SALIDA.mkdir(parents=True, exist_ok=True)
cand.to_csv(SALIDA / "candidatos.csv", index=False, encoding="utf-8-sig")
resumen.to_csv(SALIDA / "resumen_ptar.csv", index=False, encoding="utf-8-sig")

print(f"Palabra informativa: aparece en ≤ {DF_INFORMATIVA} nombres (PESO_MIN = {PESO_MIN:.2f})")
print(f"Pares candidatos clasificados: {len(cand):,}")
print("\nMejor clase por PTAR:")
print(resumen["mejor_clase"].value_counts().reindex(
    [*list(orden)[:-1], "SIN_COINCIDENCIA_NOMBRE"], fill_value=0).to_string())
print("\nPares por clase:", cand["clase"].value_counts().to_dict())
print(f"\n-> {SALIDA.relative_to(ROOT)}/candidatos.csv, resumen_ptar.csv")
