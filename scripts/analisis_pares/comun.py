"""
Módulo compartido del análisis de pares PTAR–usuario DENUE (no se corre solo).

Contiene: rutas, nombres SCIAN por nivel, clasificación del proceso de tratamiento,
paleta fija (códigos de color) y utilidades de mapas estáticos (matplotlib).
"""

import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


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

# ---------------------------------------------------------------- rutas
PTAR_CSV = ROOT / "data" / "01_porcessed" / "ptar" / "ptar_cuenca_2019.csv"
MAESTRO_CSV = ROOT / "data" / "01_porcessed" / "denue_maestro_cuenca.csv"
CRUCE_S1 = ROOT / "data" / "01_porcessed" / "cruce_ptar_denue" / "ptar_usuarios_denue.csv"
CRUCE_S2 = (ROOT / "outputs" / "01_cruce_ptar_denue" / "seccion2_proximidad_giro"
            / "postulados_proximidad_giro.csv")
CAPAS = ROOT / "data" / "00_raw" / "cuenca_atoyac" / "capas_gpkg"

DATOS = ROOT / "data" / "02_analisis_pares"
BASE_CSV = DATOS / "base_pares_ptar_denue.csv"
UNIVERSO_CSV = DATOS / "universo_denue_por_scian.csv"

SALIDA = ROOT / "outputs" / "02_analisis_pares"
TABLAS = SALIDA / "tablas"
FIGURAS = SALIDA / "figuras"
INFORME = SALIDA / "informe"

CRS_MAPA = "EPSG:6372"  # México ITRF2008 / LCC, metros
DIST_MAX_KM = 3.0       # par PTAR–establecimiento aceptado solo si están a ≤ 3 km

RECEPTORES = ["Río Atoyac", "Otro río", "Barranca / arroyo / canal",
              "Infiltración / suelo", "Reúso (riego / proceso)", "No especificado"]


def clasificar_receptor(txt) -> str:
    """Agrupa CUERPO RECEPTOR O REUSO. Si el texto menciona un cuerpo de agua y también
    reúso o infiltración, gana el cuerpo de agua (es a donde descarga)."""
    if not isinstance(txt, str) or txt.strip().upper() in ("", "NE", "N/E", "NO ESPECIFICADO"):
        return "No especificado"
    t = txt.upper()
    if "ATOYAC" in t:
        return "Río Atoyac"
    if "RÍO" in t or "RIO " in t or t.startswith("RIO") or "XOCHIAC" in t or "ZAHUAPAN" in t:
        return "Otro río"
    if any(k in t for k in ("BARRANCA", "BARANCA", "ARROYO", "AROYO", "CANAL", "DREN", "ZANJA",
                            "JAGÜEY", "PRESA")):
        return "Barranca / arroyo / canal"
    if any(k in t for k in ("INFILTRA", "SUELO", "POZO")):
        return "Infiltración / suelo"
    if any(k in t for k in ("ÁREAS VERDES", "AREAS VERDES", "RIEGO", "PROCESO", "REUSO", "REÚSO")):
        return "Reúso (riego / proceso)"
    if "ALCANTARILL" in t or "COLECTOR" in t:
        return "Alcantarillado"
    return "No especificado"

# ---------------------------------------------------------------- SCIAN
NIVELES = [6, 5, 4, 3, 2]
NOMBRE_NIVEL = {6: "Clase (6 dígitos)", 5: "Subrama (5 dígitos)", 4: "Rama (4 dígitos)",
                3: "Subsector (3 dígitos)", 2: "Sector (2 dígitos)"}

SECTOR = {
    "31": "Manufacturas 31: alimentos, bebidas, textil y vestido",
    "32": "Manufacturas 32: papel, química, plástico, minerales no metálicos",
    "33": "Manufacturas 33: metales, maquinaria, equipo, transporte, otras",
}
SUBSECTOR = {
    "311": "Industria alimentaria", "312": "Bebidas y tabaco",
    "313": "Insumos y acabados textiles", "314": "Productos textiles (no prendas)",
    "315": "Prendas de vestir", "316": "Cuero y piel", "321": "Madera", "322": "Papel",
    "323": "Impresión", "324": "Derivados del petróleo", "325": "Química",
    "326": "Plástico y hule", "327": "Minerales no metálicos", "331": "Metálicas básicas",
    "332": "Productos metálicos", "333": "Maquinaria y equipo",
    "334": "Computación y electrónica", "335": "Equipo eléctrico",
    "336": "Equipo de transporte", "337": "Muebles", "339": "Otras manufacturas",
}
RAMA = {
    "3111": "Alimentos para animales",
    "3113": "Azúcares, chocolates, dulces y similares",
    "3114": "Conservación de frutas, verduras y guisos",
    "3115": "Productos lácteos",
    "3116": "Matanza y procesamiento de carne",
    "3118": "Panadería y tortillas",
    "3121": "Industria de las bebidas",
    "3131": "Preparación e hilado de fibras; hilos",
    "3132": "Fabricación de telas",
    "3133": "Acabado y recubrimiento de textiles",
    "3152": "Confección de prendas de vestir",
    "3221": "Pulpa, papel y cartón",
    "3222": "Productos de papel y cartón",
    "3251": "Químicos básicos",
    "3252": "Resinas, hules sintéticos y fibras químicas",
    "3253": "Fertilizantes, pesticidas y agroquímicos",
    "3254": "Productos farmacéuticos",
    "3256": "Jabones, limpiadores y preparaciones de tocador",
    "3259": "Otros productos químicos",
    "3261": "Productos de plástico",
    "3271": "Productos a base de arcillas y refractarios",
    "3272": "Vidrio y productos de vidrio",
    "3273": "Cemento y productos de concreto",
    "3279": "Otros productos de minerales no metálicos",
    "3311": "Industria básica del hierro y del acero",
    "3312": "Productos de hierro y acero",
    "3315": "Moldeo por fundición de piezas metálicas",
    "3322": "Herramientas de mano y utensilios metálicos",
    "3326": "Alambre, productos de alambre y resortes",
    "3328": "Recubrimientos y terminados metálicos",
    "3329": "Otros productos metálicos",
    "3334": "Aire acondicionado, calefacción y refrigeración",
    "3335": "Maquinaria para la industria metalmecánica",
    "3353": "Equipo de generación y distribución eléctrica",
    "3361": "Automóviles y camiones",
    "3363": "Partes para vehículos automotores",
    "3369": "Otro equipo de transporte",
    "3371": "Muebles (excepto oficina)",
    "3391": "Equipo y material desechable de uso médico",
    "3399": "Otras industrias manufactureras",
}

# ---------------------------------------------------------------- paleta (códigos de color)
# Categórica validada del proyecto (misma de scripts/denue/pdf_utils.py), orden fijo.
CATEGORICA = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300",
              "#6250d6", "#e34948"]
GRIS_OTROS = "#c3c2b7"
TINTA, TINTA_2, REJILLA, SUPERFICIE = "#0b0b0b", "#52514e", "#e1e0d9", "#fcfcfb"
SECUENCIAL = "Blues"

TIPOS_TRAT = ["Biológico", "Fisicoquímico", "Combinado (biológico + otro)",
              "Físico / primario", "Otro", "No especificado"]
COLOR_TRAT = {"Biológico": CATEGORICA[0], "Fisicoquímico": CATEGORICA[1],
              "Combinado (biológico + otro)": CATEGORICA[2],
              "Físico / primario": CATEGORICA[3], "Otro": CATEGORICA[4],
              "No especificado": GRIS_OTROS}
NIVELES_TRAT = ["Primario", "Secundario", "Terciario", "No especificado"]
COLOR_NIVEL = {"Primario": CATEGORICA[0], "Secundario": CATEGORICA[1],
               "Terciario": CATEGORICA[2], "No especificado": GRIS_OTROS}
COLOR_SECTOR = {"31": CATEGORICA[0], "32": CATEGORICA[1], "33": CATEGORICA[2]}
COLOR_RECEPTOR = {"Río Atoyac": "#0b2e59", "Otro río": CATEGORICA[0],
                  "Barranca / arroyo / canal": CATEGORICA[2],
                  "Infiltración / suelo": CATEGORICA[3], "Reúso (riego / proceso)": CATEGORICA[5],
                  "Alcantarillado": CATEGORICA[6], "No especificado": GRIS_OTROS}
ESTRATOS = ["0 a 5 personas", "6 a 10 personas", "11 a 30 personas", "31 a 50 personas",
            "51 a 100 personas", "101 a 250 personas", "251 y más personas"]
METODOS = ["S1 nombre", "S1 sugerido por grupo", "S2 proximidad + giro"]
COLOR_METODO = {"S1 nombre": CATEGORICA[0], "S1 sugerido por grupo": CATEGORICA[2],
                "S2 proximidad + giro": CATEGORICA[1]}

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "text.color": TINTA,
                     "axes.edgecolor": GRIS_OTROS, "axes.labelcolor": TINTA_2,
                     "xtick.color": TINTA_2, "ytick.color": TINTA_2,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "figure.facecolor": SUPERFICIE, "axes.facecolor": SUPERFICIE,
                     "savefig.facecolor": SUPERFICIE})


def clasificar_proceso(txt) -> str:
    """Agrupa el texto libre de PROCESO DE TRATAMIENTO en tipos
    (regla de scripts/denue/06_informe_validadas_pdf.py + biodiscos/biofiltros)."""
    if not isinstance(txt, str):
        return "No especificado"
    t = txt.upper()
    if "NO ESPECIFICADO" in t:
        return "No especificado"
    bio = any(k in t for k in ("BIOL", "LODOS", "ANAEROB", "BIODIGEST", "REACTOR", "SBR",
                               "PERCOLADOR", "HUMEDAL", "LAGUNA", "AEROB", "BIODISC", "BIOFILT"))
    fq = any(k in t for k in ("FISICOQU", "FLOCUL", "COAGUL", "NEUTRALIZ", "OXIDA", "CLORA",
                              "ELECTRO", "PRECIPIT", "FLOTACI", "NANOFILTR", "OSMOSIS",
                              "MEMBRAN", "DESINFEC", "FILTRACI", "QUÍMICO", "QUIMICO"))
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


def nombre_scian(codigo: str, nivel: int, nombres6: dict) -> str:
    """Nombre de un código SCIAN truncado a `nivel` dígitos."""
    c = str(codigo)[:nivel]
    if nivel == 6:
        return nombres6.get(c, "")
    if nivel == 4:
        return RAMA.get(c, "")
    if nivel == 3:
        return SUBSECTOR.get(c, "")
    if nivel == 2:
        return SECTOR.get(c, "")
    # 5 dígitos: no hay catálogo local; se nombra por sus clases presentes en el DENUE
    clases = sorted(n for k, n in nombres6.items() if k.startswith(c))
    if not clases:
        return ""
    return clases[0] if len(clases) == 1 else f"{clases[0]} y {len(clases) - 1} clase(s) más"


def cargar_base() -> pd.DataFrame:
    if not BASE_CSV.exists():
        sys.exit("Falta la base de pares: corre primero 01_base_pares.py")
    b = pd.read_csv(BASE_CSV, encoding="utf-8-sig",
                    dtype={f"scian{n}": str for n in NIVELES} | {"denue_ID": str})
    return b


def cargar_universo() -> pd.DataFrame:
    return pd.read_csv(UNIVERSO_CSV, encoding="utf-8-sig", dtype={"codigo": str})


def modo(serie: pd.Series, excluir=("No especificado",)) -> tuple[str, float]:
    """Categoría dominante (excluyendo 'No especificado') y su participación (%)
    sobre los registros especificados. Empates se reportan como 'A / B'."""
    s = serie[~serie.isin(excluir)]
    if s.empty:
        return "No especificado", np.nan
    vc = s.value_counts()
    top = vc[vc == vc.iloc[0]].index.tolist()
    return " / ".join(sorted(top)), round(100 * vc.iloc[0] / len(s), 1)


# ---------------------------------------------------------------- mapas
_capas_cache = {}


def capas_mapa():
    """Cuenca (silueta CONAGUA), municipios y ríos (orden ≥ 4) proyectados."""
    if not _capas_cache:
        cuenca = gpd.read_file(CAPAS / "caaresa_cuenca_alto_atoyac_21_reg_a.gpkg").to_crs(CRS_MAPA)
        mun = gpd.read_file(CAPAS / "caaresa_division_municipal_20_mun_a.gpkg").to_crs(CRS_MAPA)
        rios = gpd.read_file(CAPAS / "caaresa_red_hidro_digital_06_reg_l.gpkg")
        rios = rios[rios["orden"] >= 4].to_crs(CRS_MAPA)
        rios = gpd.clip(rios, cuenca)
        _capas_cache.update(cuenca=cuenca, mun=mun, rios=rios)
    return _capas_cache["cuenca"], _capas_cache["mun"], _capas_cache["rios"]


def puntos(b: pd.DataFrame, lat="ptar_lat", lon="ptar_lon") -> gpd.GeoDataFrame:
    g = gpd.GeoDataFrame(b.copy(), geometry=gpd.points_from_xy(b[lon], b[lat]), crs="EPSG:4326")
    return g.to_crs(CRS_MAPA)


def dibujar_base(ax, extension=None, municipios=True, rios=True, etiqueta_rio=False):
    cuenca, mun, rio = capas_mapa()
    if municipios:
        mun.boundary.plot(ax=ax, color="#d6d5ce", linewidth=0.35, zorder=1)
    cuenca.plot(ax=ax, color="#2a78d6", alpha=0.05, zorder=0)
    if rios:
        rio.plot(ax=ax, color="#8fb8e6", linewidth=0.6, zorder=2)
    cuenca.boundary.plot(ax=ax, color="#0b2e59", linewidth=1.3, zorder=3)
    xmin, ymin, xmax, ymax = extension if extension else cuenca.total_bounds
    if not extension:
        m = 0.03 * max(xmax - xmin, ymax - ymin)
        xmin, ymin, xmax, ymax = xmin - m, ymin - m, xmax + m, ymax + m
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    return xmin, ymin, xmax, ymax


def escala_norte(ax, ext, tam=8):
    xmin, ymin, xmax, ymax = ext
    ancho = xmax - xmin
    objetivo = ancho / 5
    base = 10 ** np.floor(np.log10(objetivo))
    largo = next((m * base for m in (5, 2, 1) if m * base <= objetivo), base)
    x0, y0 = xmax - 0.06 * ancho - largo, ymin + 0.04 * (ymax - ymin)
    alto = 0.008 * (ymax - ymin)
    for i in range(4):
        ax.add_patch(plt.Rectangle((x0 + i * largo / 4, y0), largo / 4, alto,
                                   facecolor="black" if i % 2 == 0 else "white",
                                   edgecolor="black", linewidth=0.6, zorder=10))
    ax.text(x0, y0 + 2 * alto, "0", fontsize=tam - 1, ha="center", zorder=10)
    ax.text(x0 + largo, y0 + 2 * alto, f"{largo / 1000:g} km", fontsize=tam - 1,
            ha="center", zorder=10)
    ax.annotate("N", xy=(0.96, 0.97), xytext=(0.96, 0.88), xycoords="axes fraction",
                ha="center", fontsize=tam + 2, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.5))


def etiquetar(ax, xs, ys, textos, radio_m=3000, fs=5.5, paso=7):
    """Etiquetas sin encimarse: si hay etiquetas previas a < radio_m, se desplaza hacia abajo
    con una línea guía."""
    puestos = []
    for x, y, t in sorted(zip(xs, ys, textos), key=lambda z: (-z[1], z[0])):
        k = sum(1 for (px, py) in puestos if abs(px - x) < radio_m and abs(py - y) < radio_m)
        dy = 3 - k * paso
        ax.annotate(t, (x, y), xytext=(6, dy), textcoords="offset points", fontsize=fs,
                    color=TINTA, zorder=9, va="center",
                    arrowprops=dict(arrowstyle="-", color=TINTA_2, lw=0.4) if k else None,
                    bbox=dict(boxstyle="round,pad=0.1", fc=SUPERFICIE, ec="none", alpha=0.8))
        puestos.append((x, y))


def guardar(fig, nombre: str) -> Path:
    FIGURAS.mkdir(parents=True, exist_ok=True)
    ruta = FIGURAS / f"{nombre}.png"
    fig.savefig(ruta, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"    figura -> {ruta.relative_to(ROOT)}")
    return ruta
