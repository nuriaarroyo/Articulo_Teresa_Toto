"""
Paso 1 – Verificar qué PTAR del inventario CONAGUA 2019 están dentro de la cuenca.

Fuente: data/teresa_excel/6_INVENTARIO_PTARI_2019_-RIO_ALTO_ATOYAC.xlsx, hoja
"merge_usuarios_ptar" (una fila por registro CONSECUTIVO, con NOMBRE DEL USUARIO
y coordenadas de la planta en la misma fila).

Se usa esta hoja como base (y no las CSV de Libro1) porque:
  - PTAR_CAA_2019.csv no trae el nombre del usuario y omite los 25 registros
    "Sin Dato" de coordenadas.
  - Revisión_PTAR_2019.csv (revisión manual) usa el mismo CONSECUTIVO, pero solo
    llega al 194: le faltan los registros 195–219.
De Revisión_PTAR_2019.csv se toman las columnas de sector asignadas a mano
(columnas rev_*); para 195–219 quedan vacías.

Para cada registro se calcula:
  estado_coord   : OK | SIN_DATO | FUERA_DE_RANGO (lejos de Puebla/Tlaxcala)
  en_cuenca      : True/False (punto dentro del polígono de la cuenca)
  dist_cuenca_km : distancia al límite de la cuenca si está fuera (0 si dentro)
  mun_espacial   : municipio donde cae el punto (capa municipal de la cuenca)
  mun_coincide   : ¿coincide con el MUNICIPIO declarado en el inventario?

Agrupación por usuario (un usuario puede tener varias PTAR / varios registros):
  id_usuario         : grupo de registros del mismo usuario. Se unen si comparten la
                       clave de empresa (nombre sin forma jurídica, sin sufijos de planta
                       "A/B/C", "PLANTA …", "DIVISIÓN …"; CIA = COMPAÑÍA) o un alias de
                       empresa entre paréntesis ("(BASF)", "(IDESA)").
  n_ptar_usuario     : cuántas PTAR tiene ese usuario
  tipo_usuario       : UNICA | COMPLEJO (todas sus plantas con coordenadas a ≤ 1 km
                       entre sí) | MULTISEDE (alguna a > 1 km) | SIN_COORD (no se puede saber)
  ptar_mismo_usuario : CONSECUTIVO de las demás PTAR del grupo

Salida: data/01_porcessed/ptar/ptar_inventario_2019.csv (los 219 registros, con
banderas; NO se descarta nada, el filtrado se hace en el paso 3).
"""

#%%
import sys
import unicodedata
from pathlib import Path

import geopandas as gpd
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
from nombres import alias_de_grupo, clave_empresa, variantes_nombre  # noqa: E402

RADIO_COMPLEJO_KM = 1.0
INVENTARIO = ROOT / "data" / "teresa_excel" / "6_INVENTARIO_PTARI_2019_-RIO_ALTO_ATOYAC.xlsx"
HOJA = "merge_usuarios_ptar"
CAPAS = ROOT / "data" / "00_raw" / "cuenca_atoyac" / "capas_gpkg"
CUENCA_GPKG = CAPAS / "caaresa_cuenca_alto_atoyac_21_reg_a.gpkg"
MUNICIPIOS_GPKG = CAPAS / "caaresa_division_municipal_20_mun_a.gpkg"
REVISION = ROOT / "data" / "exctract_libro1" / "Revisión_PTAR_2019.csv"
COLS_REVISION = {"Tipo de industria": "rev_tipo_industria", "Sector": "rev_sector",
                 "Industria agrupada": "rev_industria_agrupada",
                 "Actividad específica": "rev_actividad_especifica"}
SALIDA = ROOT / "data" / "01_porcessed" / "ptar" / "ptar_inventario_2019.csv"

CRS_METROS = "EPSG:6372"
# Caja amplia Puebla–Tlaxcala: lo que caiga fuera es casi seguro un error de captura
CAJA = dict(lon_min=-99.0, lon_max=-97.0, lat_min=18.0, lat_max=20.5)


def sin_acentos(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return " ".join(s.upper().split())


#%% Lectura
ptar = pd.read_excel(INVENTARIO, sheet_name=HOJA)
ptar.columns = [" ".join(str(c).split()) for c in ptar.columns]   # quita saltos de línea
for c in ptar.select_dtypes("object"):
    ptar[c] = ptar[c].map(lambda v: " ".join(str(v).split()) if isinstance(v, str) else v)
ptar = ptar.rename(columns={"NOMBRE DEL USUARIO": "usuario"})
print(f"Inventario: {len(ptar)} registros")

lat = pd.to_numeric(ptar["LATITUD"], errors="coerce")
lon = pd.to_numeric(ptar["LONGITUD"], errors="coerce")
ptar["lat"], ptar["lon"] = lat, lon
con_coord = lat.notna() & lon.notna()
en_caja = lon.between(CAJA["lon_min"], CAJA["lon_max"]) & lat.between(CAJA["lat_min"], CAJA["lat_max"])
ptar["estado_coord"] = "OK"
ptar.loc[~con_coord, "estado_coord"] = "SIN_DATO"
ptar.loc[con_coord & ~en_caja, "estado_coord"] = "FUERA_DE_RANGO"

#%% Dentro / fuera de la cuenca
cuenca = gpd.read_file(CUENCA_GPKG).to_crs(CRS_METROS)
cuenca_geom = cuenca.geometry.union_all()
municipios = gpd.read_file(MUNICIPIOS_GPKG).to_crs(CRS_METROS)

pts = gpd.GeoDataFrame(
    ptar.loc[con_coord, ["CONSECUTIVO"]],
    geometry=gpd.points_from_xy(lon[con_coord], lat[con_coord]), crs="EPSG:4326",
).to_crs(CRS_METROS)

ptar["en_cuenca"] = False
ptar.loc[pts.index, "en_cuenca"] = pts.within(cuenca_geom).values
ptar["dist_cuenca_km"] = pd.NA
ptar.loc[pts.index, "dist_cuenca_km"] = (pts.distance(cuenca_geom) / 1000).round(2).values

unido = gpd.sjoin(pts, municipios[["nom_mun", "geometry"]], how="left", predicate="within")
unido = unido[~unido.index.duplicated()]
ptar["mun_espacial"] = pd.NA
ptar.loc[unido.index, "mun_espacial"] = unido["nom_mun"].values
ptar["mun_coincide"] = pd.NA
tiene_mun = ptar["mun_espacial"].notna()
ptar.loc[tiene_mun, "mun_coincide"] = (
    ptar.loc[tiene_mun, "MUNICIPIO"].map(sin_acentos)
    == ptar.loc[tiene_mun, "mun_espacial"].map(sin_acentos)
)

#%% Resumen
print(ptar["estado_coord"].value_counts().to_string())
ok = ptar["estado_coord"] == "OK"
print(f"\nCon coordenadas válidas: {ok.sum()} | dentro de la cuenca: {ptar['en_cuenca'].sum()} "
      f"| fuera: {(ok & ~ptar['en_cuenca']).sum()}")
fuera = ptar[con_coord & ~ptar["en_cuenca"]]
if len(fuera):
    print("\nRegistros con coordenadas FUERA de la cuenca:")
    print(fuera[["CONSECUTIVO", "MUNICIPIO", "usuario", "lon", "lat", "estado_coord",
                 "dist_cuenca_km"]].to_string(index=False))
no_coinc = ptar[ptar["mun_coincide"] == False]  # noqa: E712
print(f"\nDentro de la cuenca pero en un municipio distinto al declarado: {len(no_coinc)}")
if len(no_coinc):
    print(no_coinc[["CONSECUTIVO", "usuario", "MUNICIPIO", "mun_espacial"]].to_string(index=False))

#%% Sector asignado a mano (Revisión_PTAR_2019.csv), unido por CONSECUTIVO
if REVISION.exists():
    rev = pd.read_csv(REVISION, encoding="utf-8-sig").dropna(how="all")
    rev = rev[["Consecutivo", "Establecimiento", *COLS_REVISION]].rename(columns=COLS_REVISION)
    ptar = ptar.merge(rev, left_on="CONSECUTIVO", right_on="Consecutivo", how="left")
    # Control: el nombre debe ser el mismo en ambas tablas
    a = ptar["usuario"].map(sin_acentos).str.replace(r"[^A-Z0-9]", "", regex=True)
    b = ptar["Establecimiento"].map(sin_acentos).str.replace(r"[^A-Z0-9]", "", regex=True)
    distinto = ptar["Establecimiento"].notna() & (a != b)
    print(f"\nRevisión manual unida: {ptar['Consecutivo'].notna().sum()} de {len(ptar)} "
          f"| sin revisión (195–219): {ptar['Consecutivo'].isna().sum()} "
          f"| nombre distinto entre tablas: {distinto.sum()} (ver columna rev_nombre)")
    ptar = ptar.rename(columns={"Establecimiento": "rev_nombre"}).drop(columns="Consecutivo")

#%% Agrupación de registros por usuario (union-find sobre claves de empresa y alias)
padre = list(range(len(ptar)))


def raiz(i):
    while padre[i] != i:
        padre[i] = padre[padre[i]]
        i = padre[i]
    return i


por_clave: dict[str, int] = {}
for i, nombre in enumerate(ptar["usuario"]):
    vs = variantes_nombre(nombre)
    claves = ({clave_empresa(vs[0])} if vs else set()) | set(alias_de_grupo(nombre))
    for k in claves - {""}:
        if k in por_clave:
            padre[raiz(i)] = raiz(por_clave[k])
        else:
            por_clave[k] = i
grupo = [raiz(i) for i in range(len(ptar))]
ptar["id_usuario"] = pd.Series(grupo).map(
    {g: f"U{n:03d}" for n, g in enumerate(dict.fromkeys(grupo), start=1)}).values
ptar["n_ptar_usuario"] = ptar.groupby("id_usuario")["CONSECUTIVO"].transform("size")
ptar["ptar_mismo_usuario"] = ptar.groupby("id_usuario")["CONSECUTIVO"].transform(
    lambda s: [", ".join(str(x) for x in s if x != c) for c in s]).values


def tipo_usuario(g: pd.DataFrame) -> str:
    if len(g) == 1:
        return "UNICA"
    c = g[g["estado_coord"] == "OK"]
    if len(c) < 2:
        return "SIN_COORD"
    la, lo = np.radians(c["lat"].values), np.radians(c["lon"].values)
    h = (np.sin((la[:, None] - la) / 2) ** 2
         + np.cos(la[:, None]) * np.cos(la) * np.sin((lo[:, None] - lo) / 2) ** 2)
    dmax = (2 * 6371 * np.arcsin(np.sqrt(h))).max()
    return "COMPLEJO" if dmax <= RADIO_COMPLEJO_KM else "MULTISEDE"


tipos = ptar.groupby("id_usuario").apply(tipo_usuario, include_groups=False)
ptar["tipo_usuario"] = ptar["id_usuario"].map(tipos)
multi = ptar[ptar["n_ptar_usuario"] > 1]
print(f"\nUsuarios distintos: {ptar['id_usuario'].nunique()} (de {len(ptar)} registros) | "
      f"con varias PTAR: {multi['id_usuario'].nunique()} "
      f"({tipos[tipos != 'UNICA'].value_counts().to_dict()})")
for gid, g in multi.groupby("id_usuario"):
    print(f"  {gid} [{g['tipo_usuario'].iat[0]}] " + " | ".join(
        f"{c}: {u[:45]}" for c, u in zip(g["CONSECUTIVO"], g["usuario"])))

SALIDA.parent.mkdir(parents=True, exist_ok=True)
ptar.to_csv(SALIDA, index=False, encoding="utf-8-sig")
print(f"\n-> {SALIDA.relative_to(ROOT)}")
