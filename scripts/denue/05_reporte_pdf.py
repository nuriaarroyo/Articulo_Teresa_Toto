"""
Paso 5 – Reporte PDF del cruce PTAR (CONAGUA 2019) ↔ DENUE.

Contenido: resumen, método (normalización de nombres, similitud, distancias, reglas
contra falsos positivos y cómo se exploró), mapas, y una sección por clase de
coincidencia (ALTA, MEDIA, BAJA, SOLO_NOMBRE, SIN COINCIDENCIA) con mini EDA:
pasteles de giro CONAGUA, sector de la revisión manual y subsector SCIAN, distancias y
la tabla de PTAR de esa clase.

Entradas: salidas de 01–04 (data/01_porcessed/…, outputs/01_cruce_ptar_denue/*.png)
Salida  : outputs/01_cruce_ptar_denue/reporte_cruce_ptar_denue.pdf
          outputs/01_cruce_ptar_denue/figuras_reporte/*.png  (pasteles y distancias)

Requiere: reportlab, matplotlib.
"""

#%%
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from reportlab.platypus import KeepTogether, PageBreak, Spacer  # noqa: E402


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
from nombres import palabras, variantes_nombre  # noqa: E402

CRUCE = ROOT / "data" / "01_porcessed" / "cruce_ptar_denue"
SALIDA_DIR = ROOT / "outputs" / "01_cruce_ptar_denue"
FIG = SALIDA_DIR / "figuras_reporte"
PDF = SALIDA_DIR / "reporte_cruce_ptar_denue.pdf"

COL_NOMBRE = "mejor_Nombre de la Unidad Económica"
COL_SCIAN = "mejor_Código de la clase de actividad SCIAN"
CLASES = ["ALTA", "MEDIA", "BAJA", "SOLO_NOMBRE", "SIN_COINCIDENCIA_NOMBRE"]
NOMBRE_CLASE = {"ALTA": "ALTA", "MEDIA": "MEDIA", "BAJA": "BAJA", "SOLO_NOMBRE": "SOLO NOMBRE",
                "SIN_COINCIDENCIA_NOMBRE": "SIN COINCIDENCIA DE NOMBRE"}

from pdf_utils import (CATEGORICA, GRIS_OTROS, REJILLA, ST, TINTA, TINTA_2,  # noqa: E402
                       P, construir_pdf, esc, imagen, tabla)

AZUL_CLASE = {"ALTA": "#104281", "MEDIA": "#2a78d6", "BAJA": "#86b6ef", "SOLO_NOMBRE": "#86b6ef"}
MAX_REBANADAS = 6   # el resto se agrupa en "Otros"


#%% Datos
b = pd.read_csv(CRUCE / "ptar_usuarios_denue.csv", encoding="utf-8-sig")
cand = pd.read_csv(CRUCE / "candidatos.csv", encoding="utf-8-sig")
denue = pd.read_csv(ROOT / "data" / "01_porcessed" / "denue_maestro_cuenca.csv", dtype=str,
                    encoding="utf-8-sig", usecols=["ID", "Latitud", "Longitud", "en_filtro_estudio"])
b["mejor_clase"] = b["mejor_clase"].fillna("SIN_COINCIDENCIA_NOMBRE")
b["giro"] = b["TIPO DE INDUSTRIA O GIRO"].str.replace(r"\s+", " ", regex=True).str.capitalize()
b["sector_rev"] = (b["rev_sector"].fillna("Sin revisión (195–219)")
                   .str.split(r"\s[–-]\s|\s/\s|/", regex=True).str[0].str.strip())
b["subsector"] = np.where(b["subsector_scian"].notna(),
                          b["subsector_scian"].astype("Int64").astype(str) + " " +
                          b["subsector_nombre"].fillna(""), None)
n_total = len(b)
n_con = b["mejor_clase"].isin(CLASES[:-1]).sum()

#%% Densidad del DENUE alrededor de las PTAR (justifica los radios)
ok = b["estado_coord"].eq("OK")
la = np.radians(pd.to_numeric(denue["Latitud"]).values)
lo = np.radians(pd.to_numeric(denue["Longitud"]).values)
pla, plo = np.radians(b.loc[ok, "lat"].values)[:, None], np.radians(b.loc[ok, "lon"].values)[:, None]
h = np.sin((la - pla) / 2) ** 2 + np.cos(pla) * np.cos(la) * np.sin((lo - plo) / 2) ** 2
D = 2 * 6371 * np.arcsin(np.sqrt(h))
densidad = pd.DataFrame([{
    "radio": f"{r:g} km", "DENUE por PTAR (mediana)": int(np.median((D <= r).sum(1))),
    "DENUE por PTAR (percentil 90)": int(np.percentile((D <= r).sum(1), 90)),
    "PTAR con ≥ 1 DENUE": int(((D <= r).sum(1) > 0).sum())} for r in [0.2, 1, 5, 15]])

#%% Figuras
FIG.mkdir(parents=True, exist_ok=True)


def pastel(ax, serie: pd.Series, titulo: str):
    cuenta = serie.dropna().value_counts()
    if len(cuenta) > MAX_REBANADAS:
        cuenta = pd.concat([cuenta.iloc[:MAX_REBANADAS - 1],
                            pd.Series({"Otros": cuenta.iloc[MAX_REBANADAS - 1:].sum()})])
    if cuenta.empty:
        ax.axis("off")
        ax.text(0.5, 0.5, "sin datos", ha="center", va="center", color=TINTA_2)
        ax.set_title(titulo, fontsize=9, color=TINTA)
        return
    col = [GRIS_OTROS if k == "Otros" else CATEGORICA[i % len(CATEGORICA)]
           for i, k in enumerate(cuenta.index)]
    total = cuenta.sum()
    ax.pie(cuenta.values, colors=col, startangle=90, counterclock=False,
           wedgeprops=dict(width=0.42, edgecolor="#fcfcfb", linewidth=2),
           autopct=lambda p: f"{p:.0f}%" if p >= 8 else "", pctdistance=0.79,
           textprops=dict(color="white", fontsize=7.5, fontweight="bold"))
    ax.text(0, 0, f"n = {total}", ha="center", va="center", fontsize=9, color=TINTA)
    ax.set_title(titulo, fontsize=9, color=TINTA, pad=4)
    ax.legend([f"{k} ({v})" for k, v in cuenta.items()], loc="upper center",
              bbox_to_anchor=(0.5, -0.02), fontsize=6.8, frameon=False, ncol=1,
              labelcolor=TINTA)
    ax.set_aspect("equal")


def figura_pasteles(sub: pd.DataFrame, clase: str) -> Path:
    con_scian = clase != "SIN_COINCIDENCIA_NOMBRE"
    n = 3 if con_scian else 2
    fig, axs = plt.subplots(1, n, figsize=(2.75 * n, 3.7), facecolor="#fcfcfb")
    pastel(axs[0], sub["giro"], "Giro (inventario CONAGUA)")
    pastel(axs[1], sub["sector_rev"], "Sector (revisión manual)")
    if con_scian:
        pastel(axs[2], sub["subsector"], "Subsector SCIAN del usuario DENUE")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.9, bottom=0.36, wspace=0.15)
    ruta = FIG / f"pasteles_{clase.lower()}.png"
    fig.savefig(ruta, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return ruta


def figura_distancias() -> Path:
    fig, ax = plt.subplots(figsize=(7, 2.6), facecolor="#fcfcfb")
    ax.set_facecolor("#fcfcfb")
    rng = np.random.default_rng(0)
    clases = [c for c in CLASES[:-1] if b.loc[b["mejor_clase"] == c, "mejor_dist_km"].notna().any()]
    for i, c in enumerate(clases):
        d = b.loc[b["mejor_clase"] == c, "mejor_dist_km"].dropna().clip(lower=0.002)
        ax.scatter(d, np.full(len(d), i) + rng.uniform(-0.18, 0.18, len(d)), s=16,
                   color=AZUL_CLASE[c], edgecolor="#fcfcfb", linewidth=0.6, zorder=3)
        ax.plot([d.median()] * 2, [i - 0.3, i + 0.3], color=TINTA, lw=1.5, zorder=4)
    for r, et in [(1, "1 km"), (5, "5 km"), (15, "15 km")]:
        ax.axvline(r, color="#898781", lw=0.8, ls="--", zorder=1)
        ax.text(r, len(clases) - 0.45, et, fontsize=7, color=TINTA_2, ha="left", va="bottom")
    ax.set_xscale("log")
    ax.set_yticks(range(len(clases)), [NOMBRE_CLASE[c] for c in clases])
    ax.set_xlabel("Distancia PTAR → usuario DENUE (km, escala log); raya negra = mediana")
    ax.grid(axis="x", color=REJILLA, lw=0.6, zorder=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    ruta = FIG / "distancias_por_clase.png"
    fig.savefig(ruta, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return ruta


fig_dist = figura_distancias()

#%% Ejemplos de normalización (nombres reales del inventario)
ejemplos = [
    "CIA. INDUSTRIAL PAPELERA POBLANA S.A. DE C.V.",
    "SPINTEX, S.A. DE C.V. (ANTES KERAMICA, S.A. DE C.V.)",
    "HYLSA, S.A. DE C.V. (TERNIUM)",
    "PRODUCTORA MEXICANA DE PAPEL, S.A. DE C.V. (ANTES INMOBILIARIA Y ADMINISTRADORA CAFETAL, "
    "S.A. DE C.V. Y/O PAPELERA DE TLAXCALA, S.A. DE C.V.)",
    "TALLERES MECANICOS MONTSERRAT S. A . DE C. V.",
]
tab_norm = pd.DataFrame([{
    "Nombre en el inventario": e,
    "Variantes normalizadas": " | ".join(variantes_nombre(e)),
    "Palabras que se comparan": " | ".join(" ".join(palabras(v)) for v in variantes_nombre(e)),
} for e in ejemplos])

#%% Documento
story = []
story += [P("Cruce del inventario de PTAR (CONAGUA 2019) con el DENUE", "titulo"),
          P("Cuenca del Alto Atoyac · identificación del usuario de cada planta de tratamiento",
            "centro"), Spacer(1, 10)]

# Resumen
t1 = b["mejor_clase"].value_counts().reindex(CLASES, fill_value=0)
resumen = pd.DataFrame({"Clase": [NOMBRE_CLASE[c] for c in CLASES], "PTAR": t1.values,
                        "%": (100 * t1.values / n_total).round(1)})
n_estudio = (b["mejor_clase"].isin(CLASES[:-1]) & b["en_filtro_estudio"].astype(str).eq("True")).sum()
story += [
    P("Resumen", "h1"),
    P(f"El inventario CONAGUA 2019 registra 219 PTAR con el nombre de su usuario. Dentro de la "
      f"cuenca y después de la revisión de registros del mismo usuario quedan <b>{n_total}</b> "
      f"(<b>{b['id_usuario'].nunique()}</b> usuarios distintos: algunos tienen varias plantas), "
      f"pero sin su actividad económica. Se buscó a cada usuario entre <b>{len(denue):,}</b> "
      f"establecimientos del DENUE dentro de la cuenca. <b>{n_con}</b> PTAR "
      f"({100 * n_con / n_total:.0f} %) tienen un candidato a usuario; {t1['ALTA']} con confianza "
      f"ALTA. <b>{n_estudio}</b> de ellas corresponden a actividades del estudio (alimentos, "
      f"textil, salud, residuos, agropecuario). Ningún par se acepta automáticamente: las "
      f"clases indican qué tan fuerte es la evidencia y en qué orden validar a mano."),
    tabla(resumen, [6, 2, 2]), Spacer(1, 6),
    P("Validación manual: <i>data/01_porcessed/cruce_ptar_denue/revision_coincidencias.xlsx</i> "
      "(columna <i>validacion</i> = SI / NO). Tabla resultante: "
      "<i>ptar_usuarios_denue.csv</i>.", "nota"),
]

# Método
story += [PageBreak(), P("1. Datos", "h1"),
          P("<b>PTAR.</b> Hoja <i>merge_usuarios_ptar</i> del inventario CONAGUA 2019 (219 registros): "
            "es la única fuente con el nombre del usuario y las coordenadas de la planta en la "
            "misma fila. Se usan solo las PTAR con coordenadas dentro de la cuenca (186), y sobre "
            "ellas se aplican las decisiones de <i>ptar_decisiones.csv</i>: registros duplicados "
            "que se descartan, plantas de un complejo que se integran en un registro (sumando "
            "gastos) y salidas adicionales de una misma planta. De la revisión manual (<i>Revisión_PTAR_2019.csv</i>) se toma el sector "
            "asignado a mano, que solo cubre los registros 1–194."),
          P("<b>DENUE.</b> Para no elegir actividades a criterio propio, el universo del cruce lo "
            "fija el giro del propio inventario: INDUSTRIAL → sectores SCIAN 31-33 completos; "
            "AGROPECUARIO/PECUARIO → 11; MINERÍA → 21; ALMACENAMIENTO DE PETRÓLEO → 493. Estas "
            "descargas (Puebla y Tlaxcala) se unieron con las del estudio en un DENUE maestro: "
            f"{len(denue):,} establecimientos dentro de la cuenca, sin duplicados (llave = ID del "
            "DENUE; se verificó que los IDs repetidos entre descargas tienen el mismo nombre, SCIAN y "
            "coordenadas)."),
          P("2. Normalización de nombres", "h1"),
          P("Los nombres del inventario y del DENUE se escriben distinto (formas jurídicas, "
            "abreviaturas, acentos, razones sociales anteriores). Antes de comparar, cada nombre "
            "se normaliza:"),
          P("• mayúsculas, sin acentos, «&» → «Y», sin puntuación;<br/>"
            "• se eliminan formas jurídicas: S.A. DE C.V., S. DE R.L. DE C.V., SAPI, SAB, SC, AC, "
            "SPR DE RI…;<br/>"
            "• el texto entre paréntesis y los nombres después de «ANTES», «Y/O» o «QUE A SU VEZ "
            "ANTES ERA» se separan como <b>variantes</b> (alias o razón social anterior) y se "
            "comparan por separado;<br/>"
            "• se unifican abreviaturas y variantes: CIA → COMPAÑÍA, IND/INDUSTRIAL → INDUSTRIAS, "
            "LAB → LABORATORIOS, MEXICANA → MEXICO, TEXTILES → TEXTIL…;<br/>"
            "• se quitan palabras vacías (DE, LA, Y, SIN NOMBRE…) y palabras de menos de 3 letras."),
          tabla(tab_norm, [6.2, 5.4, 6.4]), Spacer(1, 4),
          P("3. Similitud de nombres", "h1"),
          P("Cada palabra pesa según su <b>rareza</b> en los ~31 000 nombres del DENUE (IDF = "
            "log(N / nº de nombres que la contienen) + 1). Compartir «LAMOSA» o «SABORMEX» es "
            "evidencia fuerte; compartir «TEXTIL», «MEXICO» o «INDUSTRIAS» casi no aporta. Con esos "
            "pesos se calculan:"),
          P("• <b>parcial</b>: % del peso del nombre más corto que aparece en el otro "
            "(contención: «FALANX» dentro de «FALANX SA DE CV»);<br/>"
            "• <b>completa</b>: % del peso del nombre más largo que queda cubierto (distingue "
            "«HILADOS Y TEJIDOS MARIBEL» de «HILADOS Y TEJIDOS»);<br/>"
            "• <b>peso común</b>: se exige compartir al menos una palabra poco frecuente "
            "(aparece en ≤ 30 nombres), para no emparejar solo por palabras genéricas;<br/>"
            "• se toleran errores de escritura (similitud ≥ 0.85 entre palabras de ≥ 5 letras: "
            "SPINTEX ~ ESPINTEX, VOLKWAGEN ~ VOLKSWAGEN);<br/>"
            "• <b>marca</b>: palabra casi única (≤ 5 nombres del DENUE) compartida "
            "(SCHNEIDER ELECTRIC MÉXICO ~ SCHNEIDER INDUSTRIAL TLAXCALA)."),
          P(f"Para no comparar {n_total} × 31 000 pares, primero se generan candidatos con un índice "
            "invertido (palabra → establecimientos, incluidas palabras parecidas y siglas) y con "
            "todos los establecimientos a ≤ 200 m de la PTAR."),
          P("4. Distancias y clases", "h1"),
          P("La distancia es la del gran círculo (haversine) entre las coordenadas de la PTAR y "
            "las del establecimiento DENUE. Los radios se eligieron con la densidad del DENUE: "
            "dentro de 1 km hay pocos establecimientos y el nombre solo tiene que desempatar; a "
            "5–15 km hay cientos, y el nombre tiene que cargar casi toda la evidencia. Por eso el "
            "requisito de nombre <b>aumenta con la distancia</b>:"),
          tabla(densidad, [3, 5, 5, 5]), Spacer(1, 5),
          tabla(pd.DataFrame([
              ["ALTA", "≤ 1 km", "parcial ≥ 85"],
              ["MEDIA", "≤ 1 km", "parcial ≥ 70, o marca compartida"],
              ["MEDIA", "1–5 km", "parcial ≥ 85 y completa ≥ 50"],
              ["BAJA", "5–15 km", "parcial ≥ 85 y completa ≥ 75 (otra sucursal o coordenadas malas)"],
              ["SOLO NOMBRE", "> 15 km o PTAR sin coordenadas",
               "parcial y completa ≥ 90 y mismo municipio"],
              ["SOLO PROXIMIDAD", "≤ 200 m", "sin coincidencia de nombre: no cuenta como usuario"],
          ], columns=["Clase", "Distancia", "Requisito de nombre"]), [3, 4.5, 10.5]),
          Spacer(1, 6), imagen(fig_dist, 17),
          P("Las coincidencias ALTA están casi todas a menos de 300 m (la PTAR está dentro del "
            "predio); MEDIA llega a 5 km por coordenadas imprecisas del inventario.", "nota"),
          P("5. Cómo se exploró la coincidencia", "h1"),
          P("<b>Primera versión</b> (solo DENUE del estudio, 1 188 establecimientos): 21 PTAR con "
            "candidato. La mayoría de los usuarios (automotrices, químicas, papeleras) no podían "
            "aparecer porque sus sectores no estaban descargados; además salían falsos positivos "
            "por palabras genéricas («HILADOS», «LA POBLANA», «FÁBRICA TEXTIL»), que se "
            "corrigieron pidiendo cobertura del nombre largo."),
          P("<b>Segunda versión</b> (DENUE maestro, 30 962 establecimientos): 108 PTAR con "
            "candidato. La revisión a mano de las clases MEDIA, BAJA y SOLO NOMBRE mostró tres "
            "fuentes de falsos positivos, cada una con su regla:"),
          P("• <b>siglas sueltas</b> («POSCO MPC» ~ «Materiales y Prefabricados Construcción», "
            "«JAS» ~ «Javier Amador Serrano»): una sigla solo alcanza MEDIA y a ≤ 1 km;<br/>"
            "• <b>establecimientos sin nombre propio</b> («FUNDICIÓN SIN NOMBRE» ~ «Fundición de "
            "Precisión Eutectic»): nunca coinciden por nombre;<br/>"
            "• <b>contención a distancia</b> («FAMA» ⊂ «CERAS Y VELADORAS LA FAMA», «AUTOMOTIVE "
            "MÉXICO» ⊂ Draexlmaier): a más de 1 km se pide cubrir la mitad del nombre largo."),
          P("Una búsqueda dirigida de dueños conocidos (Schneider, Janssen, Fischer, Grimm, "
            "Lamosa) mostró usuarios a menos de 300 m que compartían la marca pero no el resto "
            "del nombre: de ahí la regla de <b>marca</b>, restringida a coincidencia exacta "
            "porque el parecido aproximado producía PLATA ~ PLANTA o TEÑIDOS ~ TEJIDOS. "
            f"<b>Versión actual</b>: {n_con} PTAR con candidato."),
          ]

# Mapas
story += [PageBreak(), P("6. Mapas", "h1")]
for archivo, pie in [
    ("mapa_cruce_ptar_denue.png", "Todas las PTAR con coordenadas válidas por clase de coincidencia "
     "(azul oscuro = ALTA; gris hueco = sin coincidencia) y línea a su usuario DENUE (rombo naranja)."),
    ("mapa_cruce_zoom_puebla.png", "Acercamiento a la zona metropolitana de Puebla."),
    ("mapa_por_validar.png", "Coincidencias por validar (MEDIA, BAJA, SOLO NOMBRE) con su número "
     "de PTAR (CONSECUTIVO)."),
    ("mapa_por_validar_zoom_puebla.png", "Coincidencias por validar, zona metropolitana."),
]:
    ruta = SALIDA_DIR / archivo
    if ruta.exists():
        story += [KeepTogether([imagen(ruta, 17.5), P(pie, "nota")]), Spacer(1, 6)]
story.append(P("Los mapas interactivos (.html, con detalle al pasar el cursor) están en "
               "<i>outputs/01_cruce_ptar_denue/</i>.", "nota"))

# Usuarios con varias PTAR + auditoría
grupos = (b[b["n_ptar_usuario"] > 1].sort_values("CONSECUTIVO")
          .groupby(["id_usuario", "tipo_usuario"])
          .agg(PTAR=("CONSECUTIVO", lambda s: ", ".join(map(str, s))),
               usuarios=("usuario", lambda s: " | ".join(dict.fromkeys(s))),
               denue=("final_nombre_denue", lambda s: " | ".join(dict.fromkeys(s.dropna()))),
               alertas=("alerta_grupo", lambda s: ", ".join(sorted(
                   {a for x in s.fillna("") for a in x.split("; ") if a}))))
          .reset_index())
grupos.columns = ["Usuario", "Tipo", "PTAR", "Nombre(s) en el inventario", "Usuario DENUE asignado",
                  "Alertas"]
story += [PageBreak(), P("Usuarios con varias PTAR", "h1"),
          P(f"Un mismo usuario puede tener varias plantas o varios registros en el inventario. Los "
            f"{n_total} registros corresponden a <b>{b['id_usuario'].nunique()}</b> usuarios. Se agrupan "
            f"cuando su nombre normalizado coincide sin contar los sufijos de planta («… DE MÉXICO "
            f"A/B/C», «PLANTA…», «DIVISIÓN…») y con CIA = COMPAÑÍA, o cuando comparten un alias de "
            f"empresa entre paréntesis («(BASF)», «(IDESA)»). Un grupo es <b>COMPLEJO</b> si todas "
            f"sus plantas están a ≤ 1 km entre sí (un usuario, varias plantas en el mismo predio), "
            f"<b>MULTISEDE</b> si alguna está a más de 1 km, y <b>SIN_COORD</b> si no hay "
            f"coordenadas suficientes para saberlo."),
          P("Varias PTAR del mismo usuario pueden y deben pegarse al mismo establecimiento DENUE "
            "cuando es un complejo (p. ej. Cerillera Atlas: dos PTAR y un solo registro en el "
            "DENUE). Las alertas señalan lo que no cuadra: <b>SUGERIDO_POR_GRUPO</b> (una PTAR sin "
            "coincidencia hereda el usuario de otra planta del mismo complejo), "
            "<b>…_OTRA_SEDE</b> (la sugerencia viene de otra sede: no se asigna automáticamente), "
            "<b>DENUE_COMPARTIDO_ENTRE_USUARIOS</b> (un establecimiento DENUE quedó asignado a "
            "usuarios distintos del inventario, p. ej. dos razones sociales del mismo grupo "
            "empresarial) y <b>COMPLEJO_CON_USUARIOS_DENUE_DISTINTOS</b>."),
          tabla(grupos, [1.3, 1.9, 1.8, 5.6, 4, 3.4], larga=True), Spacer(1, 8),
          P("Auditoría manual", "h2"),
          P("Todo se audita en un solo libro de Excel, <i>data/01_porcessed/cruce_ptar_denue/"
            "revision_coincidencias.xlsx</i>: una hoja por clase con los datos de la PTAR junto a los del establecimiento DENUE candidato y su evidencia; filas ordenadas por prioridad (1 = alerta "
            "de grupo, 2 = SOLO NOMBRE, 3 = BAJA, 4 = MEDIA, 5 = ALTA, 6 = sin coincidencia). "
            "Se llenan tres columnas:"),
          P("• <b>validacion</b>: SI si el usuario propuesto es correcto, NO si no lo es;<br/>"
            "• <b>denue_ID_correcto</b>: el ID del DENUE correcto cuando el propuesto está mal o "
            "falta (se puede tomar de <i>otros_candidatos</i> o de <i>denue_sugerido_por_grupo</i>, "
            "o buscarlo en el DENUE maestro);<br/>"
            "• <b>comentario</b>: libre."),
          P("Al volver a correr <i>04_mapas_tablas_cruce.py</i> y este reporte, la tabla resultante "
            "(<i>ptar_usuarios_denue.csv</i>, columnas <i>estado_final</i> y <i>final_*</i>) usa "
            "lo auditado. Lo llenado no se borra al volver a correr el cruce.", "nota")]

# Una sección por clase
explicacion = {
    "ALTA": "El nombre del usuario aparece casi completo en el DENUE y el establecimiento está a "
            "≤ 1 km de la PTAR. Es la evidencia más fuerte; aun así conviene revisar los casos con "
            "<i>completa</i> baja (filiales o plantas de un grupo: PORCEL ~ «Porcelanite Lamosa "
            "planta Porcel»).",
    "MEDIA": "Coincidencia parcial muy cerca (≤ 1 km), marca compartida, o nombre completo a 1–5 km. "
             "Son el principal grupo a validar.",
    "BAJA": "Nombre fuerte pero a 5–15 km: puede ser otra sucursal de la misma empresa o "
            "coordenadas erróneas del inventario.",
    "SOLO_NOMBRE": "La PTAR no tiene coordenadas o están fuera de rango (> 15 km): solo hay "
                   "evidencia de nombre y municipio. Útil para corregir coordenadas.",
    "SIN_COINCIDENCIA_NOMBRE": "No se encontró el usuario en el DENUE actual. No significa que no "
                               "exista: pudo cerrar o cambiar de razón social después de 2019, "
                               "estar registrado con otro nombre comercial, o caer en municipios "
                               "faltantes de la descarga (Tocatlán, Xaltocan).",
}
for i, clase in enumerate(CLASES, start=7):
    sub = b[b["mejor_clase"] == clase].sort_values("CONSECUTIVO")
    if sub.empty:
        continue
    story += [PageBreak(), P(f"{i}. Clase {NOMBRE_CLASE[clase]} — {len(sub)} PTAR "
                             f"({100 * len(sub) / n_total:.1f} %)", "h1"),
              P(explicacion[clase])]
    # mini EDA
    d = sub["mejor_dist_km"].dropna()
    lineas = []
    if len(d):
        lineas.append(f"Distancia PTAR–usuario: mediana {d.median():.3f} km, "
                      f"mínima {d.min():.3f} km, máxima {d.max():.3f} km.")
    if clase != "SIN_COINCIDENCIA_NOMBRE":
        lineas.append(f"Usuarios en actividades del estudio: "
                      f"{sub['en_filtro_estudio'].astype(str).eq('True').sum()}. "
                      f"Usuario DENUE compartido por varias PTAR (varias plantas de un mismo "
                      f"dueño): {sub['denue_compartido_con'].notna().sum()}.")
        top = sub["subsector"].value_counts().head(3)
        lineas.append("Subsectores SCIAN más frecuentes: "
                      + ", ".join(f"{k} ({v})" for k, v in top.items()) + ".")
    else:
        lineas.append("Calidad de coordenadas: " + ", ".join(
            f"{k}: {v}" for k, v in sub["estado_coord"].value_counts().items()) + ".")
    story += [P("Mini EDA", "h2"), P(" ".join(lineas)),
              imagen(figura_pasteles(sub, clase), 17.5 if clase != "SIN_COINCIDENCIA_NOMBRE" else 12),
              P("El giro CONAGUA es casi siempre «Industrial»: no distingue actividades. Por eso se "
                "muestran también el sector asignado en la revisión manual y, cuando hay usuario, "
                "el subsector SCIAN oficial del establecimiento DENUE.", "nota"),
              P("PTAR de esta clase", "h2")]
    if clase == "SIN_COINCIDENCIA_NOMBRE":
        t = sub[["CONSECUTIVO", "usuario", "MUNICIPIO", "giro", "sector_rev", "estado_coord"]]
        t.columns = ["#", "Usuario (inventario)", "Municipio", "Giro CONAGUA", "Sector (revisión)",
                     "Coordenadas"]
        story.append(tabla(t, [1, 6.4, 3.2, 2.3, 3.1, 2], larga=True))
    else:
        t = sub[["CONSECUTIVO", "usuario", COL_NOMBRE, COL_SCIAN, "subsector_nombre",
                 "mejor_dist_km", "mejor_palabras_comunes"]].copy()
        t[COL_SCIAN] = t[COL_SCIAN].astype("Int64").astype(str)
        t.columns = ["#", "Usuario (inventario)", "Establecimiento DENUE", "SCIAN", "Subsector",
                     "km", "Palabras en común"]
        story.append(tabla(t, [0.9, 4.6, 4.3, 1.4, 2.6, 1.1, 3.1], larga=True))

# Limitaciones
story += [PageBreak(), P(f"{i + 1}. Limitaciones", "h1"),
          P("• 25 PTAR no tienen coordenadas y 3 tienen coordenadas absurdas (SKF, Kimberly Clark, "
            "PEMEX TAD); 34 caen en un municipio vecino al declarado.<br/>"
            "• La descarga DENUE de Tlaxcala no incluye Tocatlán ni Xaltocan.<br/>"
            "• El DENUE es actual y el inventario es de 2019: empresas cerradas o renombradas no "
            "aparecen (p. ej. GAMESA, Chicle Adams, Ideal Standard).<br/>"
            "• Los umbrales se fijaron revisando ejemplos; falta medir la precisión con la "
            "validación manual completa.<br/>"
            "• El inventario no informa qué usuarios descargan en cada PTAR: se asume que el "
            "usuario es el dueño industrial registrado.")]


construir_pdf(PDF, story, "Cruce PTAR CONAGUA 2019 – DENUE",
              "Cruce PTAR CONAGUA 2019 ↔ DENUE · cuenca del Alto Atoyac")
print(f"PDF -> {PDF.relative_to(ROOT)}")
