"""
Filtro geográfico + filtro SCIAN de las descargas DENUE, con verificación.

Para cada carpeta data/00_raw/denue_*/ :
  1. Lee el/los CSV del DENUE (todas las columnas).
  2. Marca qué establecimientos caen dentro de la cuenca del Alto Atoyac.
  3. Conserva los que están dentro de la cuenca y tienen un código SCIAN del estudio.
  4. Guarda data/01_porcessed/filtro_geografico/<carpeta>.csv (todas las columnas).
  5. Genera un mapa (dentro = azul, fuera = rojo, límite de la cuenca) en
     outputs/00_denue_geographic_filter/<carpeta>.html (+ .png si hay kaleido).

Al final verifica que todos los códigos SCIAN del estudio aparezcan en las
descargas y guarda outputs/00_denue_geographic_filter/verificacion_scian.csv.

Requiere: pip install pandas geopandas pyogrio plotly kaleido
"""

#%%
import math
from pathlib import Path

import geopandas as gpd
import pandas as pd
import plotly.graph_objects as go
from shapely.geometry import box


def encontrar_raiz() -> Path:
    """Sube carpetas hasta encontrar la que contiene data/00_raw (raíz del proyecto)."""
    try:
        inicio = Path(__file__).resolve().parent
    except NameError:  # ventana interactiva (#%%)
        inicio = Path.cwd()
    for p in [inicio, *inicio.parents]:
        if (p / "data" / "00_raw").is_dir():
            return p
    raise FileNotFoundError(f"No encontré data/00_raw subiendo desde {inicio}")


ROOT = encontrar_raiz()
RAW = ROOT / "data" / "00_raw"
CAPAS = RAW / "cuenca_atoyac" / "capas_gpkg"
CUENCA_GPKG = CAPAS / "caaresa_cuenca_alto_atoyac_21_reg_a.gpkg"
MUNICIPIOS_GPKG = CAPAS / "caaresa_division_municipal_20_mun_a.gpkg"
SALIDA = ROOT / "data" / "01_porcessed" / "filtro_geografico"
FIGURAS = ROOT / "outputs" / "00_denue_geographic_filter"

COL_SCIAN = "Código de la clase de actividad SCIAN"
COL_LAT, COL_LON = "Latitud", "Longitud"
COL_NOMBRE = "Nombre de la Unidad Económica"
ENCODING_DENUE = "latin-1"

CRS_MAPA = "EPSG:6372"          # México ITRF2008 / LCC, en metros (escala correcta)
MOSTRAR_MUNICIPIOS = True       # límites municipales de fondo como referencia
COLOR_DENTRO, COLOR_FUERA = "#1f5fbf", "#d62728"

# Códigos SCIAN del estudio (hoja Filtro_DENUE del Excel de Teresa).
CODIGOS_SCIAN = {
    "Alimentos": ["311212", "311213", "311214", "311230", "311311", "311319",
                  "311421", "311422", "311423", "311511", "311512", "311513",
                  "311710", "311813", "311921", "311922", "311923", "311924"],
    "Mataderos": ["311612", "311613", "311614"],
    "Textil": ["313111", "313112", "313113", "313210", "313220", "313240",
               "313310", "313320"],
    "Agricultura": ["115111", "115113", "115119"],
    "Ganadería/pecuario": ["115210"],
    "Servicios de salud": ["622111", "622112", "622211", "622212", "622311", "622312"],
    "Manejo de residuos": ["562211", "562221"],
}
# Marcados "Incluir = No" en Filtro_DENUE (laboratorios y residencias).
# Cambia a True para conservarlos también.
INCLUIR_CODIGOS_NO = False
CODIGOS_NO = {"Servicios de salud": ["621511", "621512", "623111"]}

# Mencionados en otras hojas del Excel pero NO en Filtro_DENUE: solo se verifican
# (no entran al filtro). Pásalos a CODIGOS_SCIAN si decides incluirlos.
CODIGOS_MENCIONADOS = {
    "Mataderos": ["311611"],   # ref_act_extendida: "especialmente fuerte para 311611" (matanza)
    "Alimentos": ["311811"],   # Matriz_brechas_actividad_PT (2): BIMBO, panificación industrial
}
# Subsectores mencionados solo a 3 dígitos (Universo_rellenos_sanitarios: "562").
SUBSECTORES_MENCIONADOS = {"Manejo de residuos": "562"}

# Descargas "padrón" para el cruce con el inventario de PTAR: sectores SCIAN completos
# elegidos según el giro del inventario CONAGUA (31-33, 11, 21, 493). Solo se filtran
# por cuenca, SIN filtro SCIAN del estudio (si no, se perderían los dueños de PTAR).
PREFIJOS_SOLO_CUENCA = ("denue_puebla_", "denue_tlaxcala_")
# Palabra en el nombre de la carpeta padrón -> prefijos SCIAN que debería contener
SECTORES_POR_PALABRA = {
    "agricultura": ("11",), "mineria": ("21",),
    "industria": ("31", "32", "33"), "almacenamiento": ("493",),
}


def solo_cuenca(carpeta: str) -> bool:
    return carpeta.startswith(PREFIJOS_SOLO_CUENCA)


codigos = {c for lista in CODIGOS_SCIAN.values() for c in lista}
if INCLUIR_CODIGOS_NO:
    codigos |= {c for lista in CODIGOS_NO.values() for c in lista}

#%% Capas base
cuenca = gpd.read_file(CUENCA_GPKG)
print(f"Cuenca: {len(cuenca)} polígono(s), CRS {cuenca.crs}")


def unir(geoms):
    return geoms.union_all() if hasattr(geoms, "union_all") else geoms.unary_union


cuenca_geom = unir(cuenca.geometry)
cuenca_mapa = gpd.GeoSeries([cuenca_geom], crs=cuenca.crs).to_crs(CRS_MAPA)
municipios_mapa = None
if MOSTRAR_MUNICIPIOS and MUNICIPIOS_GPKG.exists():
    municipios_mapa = gpd.read_file(MUNICIPIOS_GPKG).to_crs(CRS_MAPA)


#%% Lectura y filtro
def leer_carpeta(carpeta: Path) -> dict | None:
    """Lee la carpeta y calcula, para cada registro, si está en la cuenca y en la lista SCIAN."""
    csvs = sorted(carpeta.glob("*.csv"))
    if not csvs:
        print(f"[{carpeta.name}] sin CSV, se omite")
        return None

    df = pd.concat(
        [pd.read_csv(f, encoding=ENCODING_DENUE, dtype=str).assign(archivo_denue=f.name)
         for f in csvs],
        ignore_index=True,
    )
    lat = pd.to_numeric(df[COL_LAT], errors="coerce")
    lon = pd.to_numeric(df[COL_LON], errors="coerce")
    con_coord = lat.notna() & lon.notna()

    # Puntos en WGS84 -> CRS de la cuenca -> dentro / fuera
    puntos = gpd.GeoSeries(
        gpd.points_from_xy(lon[con_coord], lat[con_coord]),
        index=df.index[con_coord], crs="EPSG:4326",
    )
    en_cuenca = pd.Series(False, index=df.index)
    en_cuenca[puntos.index] = puntos.to_crs(cuenca.crs).within(cuenca_geom)

    scian = df[COL_SCIAN].str.strip().str.split(".").str[0]
    en_codigos = (pd.Series(True, index=df.index) if solo_cuenca(carpeta.name)
                  else scian.isin(codigos))
    return {
        "carpeta": carpeta.name,
        "df": df,
        "scian": scian,
        "con_coord": con_coord,
        "en_cuenca": en_cuenca,
        "en_codigos": en_codigos,
        "puntos_mapa": puntos.to_crs(CRS_MAPA),
    }


def resumen(d: dict) -> pd.DataFrame:
    """Imprime los conteos y devuelve los registros finales (cuenca + códigos)."""
    final = d["df"][d["en_cuenca"] & d["en_codigos"]]
    modo = "solo cuenca (padrón)" if solo_cuenca(d["carpeta"]) else "cuenca + SCIAN del estudio"
    print(f"[{d['carpeta']}] modo: {modo}\n    {len(d['df']):,} registros | sin coordenadas: "
          f"{(~d['con_coord']).sum():,} | en cuenca: {d['en_cuenca'].sum():,} | "
          f"resultado: {len(final):,}")
    if solo_cuenca(d["carpeta"]):   # ¿trae los sectores que dice su nombre?
        for palabra, prefijos in SECTORES_POR_PALABRA.items():
            if palabra in d["carpeta"]:
                for pre in prefijos:
                    if not d["scian"].str.startswith(pre).any():
                        print(f"    AVISO: la carpeta dice '{palabra}' pero no trae ningún "
                              f"registro SCIAN {pre}*")
    fuera_lista = d["scian"][d["en_cuenca"] & ~d["en_codigos"]].value_counts()
    if len(fuera_lista):
        print(f"    códigos en la cuenca que NO están en la lista (descartados): "
              f"{ {k: int(v) for k, v in fuera_lista.items()} }")
    return final


#%% Mapa
def geom_a_xy(geoms) -> tuple[list, list]:
    """Coordenadas de polígonos/líneas como listas x, y separadas por None (para Plotly)."""
    xs, ys = [], []

    def agregar(coords):
        x, y = zip(*[(c[0], c[1]) for c in coords])
        xs.extend([*x, None])
        ys.extend([*y, None])

    for g in geoms:
        if g is None or g.is_empty:
            continue
        partes = getattr(g, "geoms", [g])
        for p in partes:
            if p.geom_type == "Polygon":
                agregar(p.exterior.coords)
                for anillo in p.interiors:
                    agregar(anillo.coords)
            elif p.geom_type in ("LineString", "LinearRing"):
                agregar(p.coords)
    return xs, ys


def longitud_escala(ancho_m: float) -> float:
    """Longitud 'redonda' (1, 2, 5 × 10^n m) cercana a 1/5 del ancho del mapa."""
    objetivo = ancho_m / 5
    base = 10 ** math.floor(math.log10(objetivo))
    for m in (5, 2, 1):
        if m * base <= objetivo:
            return m * base
    return base


def nombre_grupo(carpeta: str) -> str:
    return carpeta.removeprefix("denue_").replace("_", " ").capitalize()


def mapa_carpeta(d: dict, n_final: int) -> go.Figure:
    pts = d["puntos_mapa"]
    dentro = d["en_cuenca"][pts.index]
    df = d["df"].loc[pts.index]

    # Extensión: todos los puntos + cuenca, con margen
    xmin, ymin, xmax, ymax = cuenca_mapa.total_bounds
    if len(pts):
        pxmin, pymin, pxmax, pymax = pts.total_bounds
        xmin, ymin = min(xmin, pxmin), min(ymin, pymin)
        xmax, ymax = max(xmax, pxmax), max(ymax, pymax)
    margen = 0.06 * max(xmax - xmin, ymax - ymin)
    xmin, xmax, ymin, ymax = xmin - margen, xmax + margen, ymin - margen, ymax + margen

    fig = go.Figure()

    # Municipios (fondo)
    if municipios_mapa is not None:
        mun = gpd.clip(municipios_mapa, box(xmin, ymin, xmax, ymax))
        mx, my = geom_a_xy(mun.geometry.simplify(150).boundary)
        fig.add_trace(go.Scattergl(
            x=mx, y=my, mode="lines", line=dict(color="#c8c8c8", width=0.6),
            name="Límite municipal", hoverinfo="skip"))

    # Cuenca
    cx, cy = geom_a_xy(cuenca_mapa)
    fig.add_trace(go.Scatter(
        x=cx, y=cy, mode="lines", fill="toself", fillcolor="rgba(31,95,191,0.07)",
        line=dict(color="#0b2e59", width=2.2), name="Cuenca Alto Atoyac",
        hoverinfo="skip"))

    # Establecimientos: fuera primero, dentro encima
    for etiqueta, mascara, color in [
        ("Fuera de la cuenca", ~dentro, COLOR_FUERA),
        ("Dentro de la cuenca", dentro, COLOR_DENTRO),
    ]:
        sub = pts[mascara.values]
        info = df[mascara.values]
        fig.add_trace(go.Scattergl(
            x=sub.x, y=sub.y, mode="markers",
            marker=dict(size=5, color=color, opacity=0.75,
                        line=dict(width=0.3, color="white")),
            name=f"{etiqueta} (n = {len(sub):,})",
            customdata=info[[COL_NOMBRE, COL_SCIAN]].fillna("").values,
            hovertemplate="<b>%{customdata[0]}</b><br>SCIAN %{customdata[1]}<extra></extra>",
        ))

    # Barra de escala (abajo a la izquierda)
    largo = longitud_escala(xmax - xmin)
    x0, y0 = xmin + 0.04 * (xmax - xmin), ymin + 0.05 * (ymax - ymin)
    alto = 0.008 * (ymax - ymin)
    for i in range(4):
        fig.add_shape(type="rect", x0=x0 + i * largo / 4, x1=x0 + (i + 1) * largo / 4,
                      y0=y0, y1=y0 + alto, line=dict(color="black", width=1),
                      fillcolor="black" if i % 2 == 0 else "white")
    for frac, texto in [(0, "0"), (0.5, f"{largo / 2000:g}"), (1, f"{largo / 1000:g} km")]:
        fig.add_annotation(x=x0 + frac * largo, y=y0 + alto, text=texto, showarrow=False,
                           yanchor="bottom", yshift=2, font=dict(size=11))

    # Flecha de norte (arriba a la derecha)
    fig.add_annotation(xref="paper", yref="paper", x=0.97, y=0.93, ax=0, ay=45,
                       showarrow=True, arrowhead=2, arrowsize=1.6, arrowwidth=2.5,
                       arrowcolor="black", text="")
    fig.add_annotation(xref="paper", yref="paper", x=0.97, y=0.935, text="<b>N</b>",
                       showarrow=False, yanchor="bottom", font=dict(size=16))

    total = len(d["df"])
    sin_coord = int((~d["con_coord"]).sum())
    n_dentro = int(d["en_cuenca"].sum())
    fig.update_layout(
        title=dict(
            text=(f"<b>DENUE – {nombre_grupo(d['carpeta'])}: establecimientos dentro y "
                  f"fuera de la cuenca del Alto Atoyac</b><br>"
                  f"<span style='font-size:13px'>Total descargado: {total:,}"
                  f" → dentro de la cuenca: {n_dentro:,} ({n_dentro / max(total, 1):.1%})"
                  + ("" if solo_cuenca(d["carpeta"])
                     else f" → dentro y con SCIAN del estudio: {n_final:,}")
                  + f"{f' · sin coordenadas: {sin_coord:,}' if sin_coord else ''}</span>"),
            x=0.5, xanchor="center", font=dict(size=17)),
        legend=dict(x=0.01, y=0.99, bgcolor="rgba(255,255,255,0.9)",
                    bordercolor="#888", borderwidth=1, font=dict(size=12),
                    itemsizing="constant"),
        xaxis=dict(range=[xmin, xmax], visible=False, constrain="domain"),
        yaxis=dict(range=[ymin, ymax], visible=False, scaleanchor="x", scaleratio=1),
        plot_bgcolor="white", paper_bgcolor="white",
        width=1100, height=950, margin=dict(l=20, r=20, t=90, b=50),
        font=dict(family="Arial", color="#222"),
    )
    fig.add_annotation(
        xref="paper", yref="paper", x=0, y=-0.035, xanchor="left", showarrow=False,
        font=dict(size=10, color="#555"),
        text=f"Fuente: INEGI, DENUE; límite de cuenca: CAARESA. Proyección {CRS_MAPA} "
             f"(México ITRF2008 / LCC).")
    return fig


def guardar_figura(fig: go.Figure, nombre: str) -> None:
    html = FIGURAS / f"{nombre}.html"
    fig.write_html(html, include_plotlyjs="cdn")
    try:
        fig.write_image(FIGURAS / f"{nombre}.png", scale=2)
        print(f"    mapa -> {html.relative_to(ROOT)} (+ .png)")
    except Exception as e:  # kaleido no instalado / sin Chrome
        print(f"    mapa -> {html.relative_to(ROOT)} (PNG no generado: {type(e).__name__})")


#%% Verificación de códigos SCIAN
def verificar_scian(datos: list[dict]) -> pd.DataFrame:
    """Para cada código del estudio: cuántos hay en la descarga, en la cuenca y en el resultado."""
    filas = []
    esperados = [(s, c, "Sí") for s, l in CODIGOS_SCIAN.items() for c in l]
    esperados += [(s, c, "No") for s, l in CODIGOS_NO.items() for c in l]
    esperados += [(s, c, "No está en Filtro_DENUE") for s, l in CODIGOS_MENCIONADOS.items()
                  for c in l]
    # Todas las clases del subsector que aparezcan en las descargas
    ya = {c for _, c, _ in esperados}
    for sector, prefijo in SUBSECTORES_MENCIONADOS.items():
        en_datos = sorted({c for d in datos for c in d["scian"].dropna()
                           if c.startswith(prefijo) and c not in ya})
        esperados += [(sector, c, f"Subsector {prefijo} (mencionado)") for c in en_datos]
    for sector, codigo, incluir in esperados:
        n_desc = n_cuenca = n_final = 0
        carpetas = []
        for d in datos:
            es = d["scian"] == codigo
            if es.any():
                carpetas.append(d["carpeta"])
            n_desc += int(es.sum())
            n_cuenca += int((es & d["en_cuenca"]).sum())
            n_final += int((es & d["en_cuenca"] & d["en_codigos"]).sum())
        filas.append({"sector": sector, "scian": codigo, "incluir_filtro_denue": incluir,
                      "n_descarga": n_desc, "n_en_cuenca": n_cuenca, "n_resultado": n_final,
                      "carpetas": "; ".join(carpetas),
                      "estado": "FALTA EN DESCARGA" if n_desc == 0
                      else ("sin registros en la cuenca" if n_cuenca == 0 else "OK")})
    tabla = pd.DataFrame(filas)

    faltan = tabla[tabla["estado"] == "FALTA EN DESCARGA"]
    print("\nVerificación SCIAN:")
    print(f"  {len(tabla)} códigos esperados | en descarga: {(tabla.n_descarga > 0).sum()} | "
          f"con registros en la cuenca: {(tabla.n_en_cuenca > 0).sum()}")
    if len(faltan):
        print("  FALTAN en las descargas:")
        for _, r in faltan.iterrows():
            print(f"    {r.scian} ({r.sector}, Incluir={r.incluir_filtro_denue})")
    else:
        print("  Todos los códigos del estudio están en las descargas.")
    extra = tabla[~tabla["incluir_filtro_denue"].isin(["Sí", "No"])]
    if len(extra):
        print("  Mencionados en el proyecto pero fuera del filtro (revisar si incluir):")
        for _, r in extra.iterrows():
            print(f"    {r.scian} ({r.sector}) -> descarga: {r.n_descarga}, "
                  f"cuenca: {r.n_en_cuenca} [{r.incluir_filtro_denue}]")
    sin_cuenca = tabla[tabla["estado"] == "sin registros en la cuenca"]
    if len(sin_cuenca):
        print(f"  Presentes pero sin registros en la cuenca: {', '.join(sin_cuenca.scian)}")
    return tabla


#%% Cobertura municipal de cada descarga
def _norm(s) -> str:
    import unicodedata
    return " ".join(unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore")
                    .decode().upper().split())


def verificar_cobertura(datos: list[dict]) -> pd.DataFrame:
    """Municipios de la cuenca (de los estados presentes en cada descarga) sin ningún
    registro en esa descarga. Detecta municipios olvidados al descargar del mapa DENUE."""
    if not MUNICIPIOS_GPKG.exists():
        return pd.DataFrame()
    mun = gpd.read_file(MUNICIPIOS_GPKG, ignore_geometry=True)
    mun["ent"], mun["mun"] = mun["nom_ent"].map(_norm), mun["nom_mun"].map(_norm)
    # (estado, municipio, clase SCIAN) -> carpetas que tienen registros ahí
    presencia: dict[tuple, set] = {}
    for d in datos:
        df = d["df"]
        for k in set(zip(df["Entidad federativa"].map(_norm), df["Municipio"].map(_norm),
                         d["scian"])):
            presencia.setdefault(k, set()).add(d["carpeta"])

    filas = []
    for d in datos:
        df = d["df"]
        estados = set(df["Entidad federativa"].map(_norm))
        sectores = set(d["scian"].dropna())
        presentes = set(zip(df["Entidad federativa"].map(_norm), df["Municipio"].map(_norm)))
        for _, m in mun[mun["ent"].isin(estados)].iterrows():
            if (m["ent"], m["mun"]) in presentes:
                continue
            # ¿Otra descarga SÍ tiene registros de las mismas clases SCIAN en ese municipio?
            otras = set().union(*[presencia.get((m["ent"], m["mun"], s), set())
                                  for s in sectores]) - {d["carpeta"]}
            filas.append({"carpeta": d["carpeta"], "estado": m["nom_ent"],
                          "municipio_cuenca_sin_registros": m["nom_mun"],
                          "omision_probable": bool(otras),
                          "evidencia_en": "; ".join(sorted(otras))})
    tabla = pd.DataFrame(filas)
    print("\nCobertura municipal (municipios de la cuenca sin registros en la descarga):")
    if tabla.empty:
        print("  Todas las descargas cubren todos los municipios de la cuenca de sus estados.")
        return tabla
    prob = tabla[tabla["omision_probable"]]
    print(f"  {len(tabla)} combinaciones descarga–municipio sin registros; "
          f"{len(prob)} son OMISIÓN PROBABLE (otra descarga sí tiene esas clases SCIAN ahí):")
    for carpeta, g in prob.groupby("carpeta"):
        print(f"    {carpeta}: {', '.join(g['municipio_cuenca_sin_registros'])}")
    return tabla


#%% Ejecutar
def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    FIGURAS.mkdir(parents=True, exist_ok=True)
    carpetas = sorted(p for p in RAW.glob("denue_*") if p.is_dir())
    print(f"Carpetas DENUE: {[c.name for c in carpetas]}\n")

    datos = []
    for carpeta in carpetas:
        d = leer_carpeta(carpeta)
        if d is None:
            continue
        datos.append(d)
        final = resumen(d)
        destino = SALIDA / f"{carpeta.name}.csv"
        final = final.assign(
            carpeta_denue=carpeta.name,
            modo_filtro="padron" if solo_cuenca(carpeta.name) else "estudio")
        final.to_csv(destino, index=False, encoding="utf-8-sig")
        print(f"    csv  -> {destino.relative_to(ROOT)}")
        guardar_figura(mapa_carpeta(d, len(final)), carpeta.name)
        print()

    tabla = verificar_scian([d for d in datos if not solo_cuenca(d["carpeta"])])
    reporte = FIGURAS / "verificacion_scian.csv"
    tabla.to_csv(reporte, index=False, encoding="utf-8-sig")
    print(f"  reporte -> {reporte.relative_to(ROOT)}")

    cobertura = verificar_cobertura(datos)
    reporte = FIGURAS / "cobertura_municipios.csv"
    cobertura.to_csv(reporte, index=False, encoding="utf-8-sig")
    print(f"  reporte -> {reporte.relative_to(ROOT)}\nListo.")


if __name__ == "__main__":
    main()
# %%