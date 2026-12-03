"""
Paso 2 – Tablas del panorama de tratamiento por industria, en cada nivel SCIAN (6 → 2 dígitos).

Por cada grupo SCIAN: cuántas PTAR, usuarios y establecimientos; qué usuarios y actividades;
tipo y nivel de tratamiento (conteos y dominante); gastos y uso de capacidad; distancia
PTAR–establecimiento; y qué porcentaje de la industria de la cuenca representan
(contra todos los establecimientos DENUE del código y contra los de 51+ personas).

Solo en el nivel de clase (6 dígitos), para las clases con 3+ PTAR: concentración espacial
(distancia estándar de sus PTAR contra la de su propia industria en la cuenca, municipio
principal y vecino más cercano).

Entradas: data/02_analisis_pares/base_pares_ptar_denue.csv, …/universo_denue_por_scian.csv,
          data/01_porcessed/denue_maestro_cuenca.csv (universo con coordenadas)
Salidas : outputs/02_analisis_pares/tablas/
            resumen_general.csv, resumen_scian{6,5,4,3,2}.csv,
            cruce_tratamiento_scian{6,4,3,2}.csv, cruce_nivel_scian{6,4,3,2}.csv,
            concentracion_clase6.csv, pares_por_clase6.csv
"""

#%%
import geopandas as gpd
import numpy as np
import pandas as pd

from comun import (CRS_MAPA, MAESTRO_CSV, NIVELES, NIVELES_TRAT, ROOT, TABLAS, TIPOS_TRAT,
                   cargar_base, cargar_universo, modo)

MIN_CONCENTRACION = 3  # PTAR mínimas para medir concentración espacial de una clase

b = cargar_base()
uni = cargar_universo()
TABLAS.mkdir(parents=True, exist_ok=True)


def lista(s, max_items=None):
    v = sorted(set(s.dropna().astype(str).str.strip()) - {""})
    if max_items and len(v) > max_items:
        return "; ".join(v[:max_items]) + f"; … (+{len(v) - max_items})"
    return "; ".join(v)


def resumir(g: pd.DataFrame) -> pd.Series:
    trat, trat_pct = modo(g["tipo_tratamiento"])
    niv, niv_pct = modo(g["nivel_tratamiento"])
    est = g.drop_duplicates("denue_ID")
    qi, qo = g["q_instalado_ls"].sum(), g["q_operacion_ls"].sum()
    fila = {
        "n_ptar": len(g),
        "n_usuarios": g["id_usuario"].nunique(),
        "n_establecimientos": est["denue_ID"].nunique(),
        "n_establecimientos_51mas": int(est["establecimiento_grande"].sum()),
        "usuarios": lista(g["usuario"]),
        "actividades_denue": lista(g["actividad_denue"]),
        "tratamiento_dominante": trat, "pct_tratamiento_dominante": trat_pct,
        **{f"n_{t}": int((g["tipo_tratamiento"] == t).sum()) for t in TIPOS_TRAT},
        "nivel_dominante": niv, "pct_nivel_dominante": niv_pct,
        **{f"n_nivel_{t}": int((g["nivel_tratamiento"] == t).sum()) for t in NIVELES_TRAT},
        "q_instalado_total_ls": round(qi, 3), "q_operacion_total_ls": round(qo, 3),
        "uso_capacidad_agregado_pct": round(100 * qo / qi, 1) if qi else np.nan,
        "uso_capacidad_mediana_pct": g["uso_capacidad_pct"].median(),
        "n_operacion_igual_instalado": int((g["bandera_capacidad"] == "OPERACION_IGUAL_A_INSTALADO").sum()),
        "dist_mediana_km": round(g["dist_ptar_denue_km"].median(), 3),
        "dist_max_km": round(g["dist_ptar_denue_km"].max(), 3),
        "n_ptar_a_mas_de_1km": int((g["dist_ptar_denue_km"] > 1).sum()),
        "municipios": lista(g["municipio_ptar"]),
    }
    return pd.Series(fila)


#%% Resumen por nivel
for n in NIVELES:
    col = f"scian{n}"
    t = (b.groupby([col, f"{col}_nombre"]).apply(resumir, include_groups=False)
          .reset_index().rename(columns={col: "codigo", f"{col}_nombre": "nombre"}))
    u = uni[uni["nivel"] == n][["codigo", "n_denue_cuenca", "n_denue_cuenca_51mas"]]
    t = t.merge(u, on="codigo", how="left")
    t["pct_industria"] = (100 * t["n_establecimientos"] / t["n_denue_cuenca"]).round(2)
    t["pct_industria_51mas"] = (100 * t["n_establecimientos_51mas"]
                                / t["n_denue_cuenca_51mas"].replace(0, np.nan)).round(1)
    t.insert(0, "nivel", n)
    t = t.sort_values(["n_ptar", "codigo"], ascending=[False, True])
    t.to_csv(TABLAS / f"resumen_scian{n}.csv", index=False, encoding="utf-8-sig")
    print(f"  resumen_scian{n}.csv: {len(t)} grupos")

#%% Cruces (conteos) SCIAN × tipo y SCIAN × nivel
for n in [6, 4, 3, 2]:
    col = f"scian{n}"
    etiqueta = b[col] + " " + b[f"{col}_nombre"]
    ct = pd.crosstab(etiqueta, b["tipo_tratamiento"]).reindex(columns=TIPOS_TRAT, fill_value=0)
    ct.assign(total=ct.sum(axis=1)).to_csv(TABLAS / f"cruce_tratamiento_scian{n}.csv",
                                           encoding="utf-8-sig")
    cn = pd.crosstab(etiqueta, b["nivel_tratamiento"]).reindex(columns=NIVELES_TRAT, fill_value=0)
    cn.assign(total=cn.sum(axis=1)).to_csv(TABLAS / f"cruce_nivel_scian{n}.csv",
                                           encoding="utf-8-sig")

#%% Concentración espacial (solo clase de 6 dígitos)
COL_SCIAN = "Código de la clase de actividad SCIAN"
maestro = pd.read_csv(MAESTRO_CSV, encoding="utf-8-sig", dtype=str,
                      usecols=["ID", COL_SCIAN, "Latitud", "Longitud"])
maestro = maestro.dropna(subset=["Latitud", "Longitud", COL_SCIAN])
gm = gpd.GeoDataFrame(maestro, geometry=gpd.points_from_xy(
    maestro.Longitud.astype(float), maestro.Latitud.astype(float)), crs="EPSG:4326").to_crs(CRS_MAPA)
gm["x"], gm["y"] = gm.geometry.x, gm.geometry.y

gp = gpd.GeoDataFrame(b, geometry=gpd.points_from_xy(b.ptar_lon, b.ptar_lat),
                      crs="EPSG:4326").to_crs(CRS_MAPA)
gp["x"], gp["y"] = gp.geometry.x, gp.geometry.y


def dist_estandar(x, y):
    return float(np.sqrt(((x - x.mean()) ** 2 + (y - y.mean()) ** 2).mean()) / 1000)


ds_todas = dist_estandar(gp.x, gp.y)
filas = []
for cod, g in gp.groupby("scian6"):
    if len(g) < MIN_CONCENTRACION:
        continue
    univ = gm[gm[COL_SCIAN] == cod]
    ds_p = dist_estandar(g.x, g.y)
    ds_u = dist_estandar(univ.x, univ.y) if len(univ) >= 2 else np.nan
    xy = g[["x", "y"]].to_numpy()
    dd = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1)) / 1000
    np.fill_diagonal(dd, np.inf)
    mun = g["municipio_ptar"].value_counts()
    razon = round(ds_p / ds_u, 2) if ds_u else np.nan
    centro = gpd.GeoSeries(gpd.points_from_xy([g.x.mean()], [g.y.mean()]),
                           crs=CRS_MAPA).to_crs("EPSG:4326").iloc[0]
    filas.append({
        "codigo": cod, "nombre": g["scian6_nombre"].iloc[0], "n_ptar": len(g),
        "n_denue_clase_cuenca": len(univ),
        "pct_de_la_clase_con_ptar": round(100 * g["denue_ID"].nunique() / len(univ), 1) if len(univ) else np.nan,
        "dist_estandar_ptar_km": round(ds_p, 2),
        "dist_estandar_industria_km": round(ds_u, 2),
        "razon_vs_industria": round(razon, 2),
        "razon_vs_todas_las_ptar": round(ds_p / ds_todas, 2),
        "vecino_mas_cercano_medio_km": round(float(dd.min(axis=1).mean()), 2),
        "municipio_principal": mun.index[0],
        "pct_en_municipio_principal": round(100 * mun.iloc[0] / len(g), 1),
        "n_municipios": len(mun),
        "centro_lat": round(centro.y, 5), "centro_lon": round(centro.x, 5),
        "lectura": ("concentrada respecto a su industria" if razon < 0.5 else
                    "dispersión parecida a su industria" if razon <= 1 else
                    "más dispersa que su industria"),
    })
conc = pd.DataFrame(filas).sort_values("razon_vs_industria")
conc.to_csv(TABLAS / "concentracion_clase6.csv", index=False, encoding="utf-8-sig")
print(f"  concentracion_clase6.csv: {len(conc)} clases con {MIN_CONCENTRACION}+ PTAR "
      f"(distancia estándar de todas las PTAR = {ds_todas:.1f} km)")

#%% Pares por clase (fichas) y resumen general
cols = ["scian6", "scian6_nombre", "CONSECUTIVO", "usuario", "denue_ID",
        "denue_Nombre de la Unidad Económica", "actividad_inventario", "estrato",
        "ptar_PROCESO DE TRATAMIENTO", "tipo_tratamiento", "nivel_tratamiento",
        "q_instalado_ls", "q_operacion_ls", "uso_capacidad_pct", "bandera_capacidad",
        "dist_ptar_denue_km", "municipio_ptar", "metodo_asignacion"]
b.sort_values(["scian6", "CONSECUTIVO"])[cols].to_csv(
    TABLAS / "pares_por_clase6.csv", index=False, encoding="utf-8-sig")

gen = pd.DataFrame([
    ("PTAR con usuario DENUE", len(b)),
    ("Usuarios (id_usuario)", b.id_usuario.nunique()),
    ("Establecimientos DENUE distintos", b.denue_ID.nunique()),
    ("Establecimientos con 51+ personas", int(b.drop_duplicates("denue_ID").establecimiento_grande.sum())),
    *[(f"Asignadas por: {k}", v) for k, v in b.metodo_asignacion.value_counts().items()],
    *[(f"Grupos SCIAN: {nom}", b[f"scian{n}"].nunique())
      for nom, n in zip(["clases (6)", "subramas (5)", "ramas (4)", "subsectores (3)",
                         "sectores (2)"], NIVELES)],
    ("Gasto instalado total (l/s)", round(b.q_instalado_ls.sum(), 2)),
    ("Gasto de operación total (l/s)", round(b.q_operacion_ls.sum(), 2)),
    ("PTAR con operación = instalado", int((b.bandera_capacidad == "OPERACION_IGUAL_A_INSTALADO").sum())),
    ("Distancia mediana PTAR–establecimiento (km)", round(b.dist_ptar_denue_km.median(), 3)),
    ("PTAR a más de 1 km de su establecimiento", int((b.dist_ptar_denue_km > 1).sum())),
    ("Distancia estándar de todas las PTAR (km)", round(ds_todas, 1)),
], columns=["indicador", "valor"])
gen.to_csv(TABLAS / "resumen_general.csv", index=False, encoding="utf-8-sig")
print(f"Tablas -> {TABLAS.relative_to(ROOT)}")
