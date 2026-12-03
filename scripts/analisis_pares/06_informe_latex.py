"""
Paso 6 – Informe en LaTeX (y su PDF) del panorama de tratamiento por industria.

Escribe outputs/02_analisis_pares/informe/informe_tratamiento_industria.tex, que llama a las
figuras de outputs/02_analisis_pares/figuras/ (\\graphicspath) y a las tablas que este script
genera en outputs/02_analisis_pares/informe/tablas_tex/ a partir de los CSV del paso 2.
Los números del texto se calculan aquí, así que el informe se actualiza al volver a correr 01–06.

Compila con latexmk (o pdflatex dos veces) si están instalados. Con --sin-compilar solo
escribe el .tex.

Entradas: data/02_analisis_pares/*.csv, outputs/02_analisis_pares/tablas/*.csv, figuras/*.png
Salida  : outputs/02_analisis_pares/informe/informe_tratamiento_industria.tex / .pdf
"""

#%%
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd

import json

from comun import (DATOS, DIST_MAX_KM, FIGURAS, INFORME, NIVELES, NOMBRE_NIVEL, ROOT, SECTOR,
                   SUBSECTOR, TABLAS, TIPOS_TRAT, cargar_base)

TEX = INFORME / "informe_tratamiento_industria.tex"
TT = INFORME / "tablas_tex"
TT.mkdir(parents=True, exist_ok=True)

b = cargar_base()
leer = lambda n: pd.read_csv(TABLAS / n, encoding="utf-8-sig", dtype={"codigo": str})  # noqa: E731
res = {n: leer(f"resumen_scian{n}.csv") for n in NIVELES}
conc = leer("concentracion_clase6.csv")

#%% utilidades LaTeX
REEMPLAZOS = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
              "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
              "^": r"\textasciicircum{}", "≤": r"$\le$", "≥": r"$\ge$", "×": r"$\times$",
              "→": r"$\to$", "↔": r"$\leftrightarrow$", "…": r"\ldots{}", "´": "'",
              "°": r"\textdegree{}", "“": "``", "”": "''", "\u00a0": " "}


def esc(x) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "--"
    s = str(x)
    return "".join(REEMPLAZOS.get(c, c) for c in s)


def num(x, dec=1):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "--"
    return f"{x:,.{dec}f}".replace(",", " ") if dec else f"{int(round(x)):,}".replace(",", " ")


def corta(s, n):
    s = str(s)
    return s if len(s) <= n else s[: n - 1] + "…"


def figura(nombre, caption, ancho=r"\textwidth", alto=None, pagina=False):
    tam = f"width={ancho}" + (f",height={alto},keepaspectratio" if alto else "")
    pos = "p" if pagina else "H"
    return (f"\\begin{{figure}}[{pos}]\\centering\n\\includegraphics[{tam}]{{{nombre}}}\n"
            f"\\caption{{{caption}}}\\label{{fig:{nombre}}}\n\\end{{figure}}\n")


def longtable(df, cols, cabeceras, formato, archivo, caption, tam=r"\scriptsize", label=None):
    if label:
        caption += f"\\label{{{label}}}"
    filas = []
    for _, r in df.iterrows():
        filas.append(" & ".join(f(r) for f in cols) + r" \\")
    cab = " & ".join(f"\\textbf{{{c}}}" for c in cabeceras) + r" \\"
    t = (f"{{{tam}\\setlength{{\\tabcolsep}}{{3pt}}\n\\begin{{longtable}}{{{formato}}}\n"
         f"\\caption{{{caption}}}\\\\\n\\toprule\n{cab}\n\\midrule\n\\endfirsthead\n"
         f"\\toprule\n{cab}\n\\midrule\n\\endhead\n\\bottomrule\n\\endfoot\n"
         + "\n".join(filas) + "\n\\end{longtable}}\n")
    (TT / archivo).write_text(t, encoding="utf-8")
    return f"\\input{{tablas_tex/{archivo[:-4]}}}\n"


def pct_trat(r):
    if r["tratamiento_dominante"] == "No especificado":
        return "No especificado"
    return f"{esc(r['tratamiento_dominante'].replace('Combinado (biológico + otro)', 'Combinado'))} ({num(r['pct_tratamiento_dominante'], 0)}\\%)"


def tabla_resumen(n, ancho_nombre="4.2cm"):
    t = res[n]
    cols = [lambda r: esc(r["codigo"]), lambda r: esc(corta(r["nombre"], 70)),
            lambda r: num(r["n_ptar"], 0), lambda r: num(r["n_usuarios"], 0),
            lambda r: num(r["n_establecimientos"], 0), pct_trat,
            lambda r: esc(r["nivel_dominante"]),
            lambda r: num(r["q_instalado_total_ls"], 2),
            lambda r: num(r["uso_capacidad_agregado_pct"], 0),
            lambda r: f"{num(r['n_operacion_igual_instalado'], 0)}/{num(r['n_ptar'], 0)}",
            lambda r: num(r["dist_mediana_km"], 2),
            lambda r: num(r["pct_industria"], 2), lambda r: num(r["pct_industria_51mas"], 1)]
    cab = ["Código", "Nombre", "PTAR", "Usu.", "Est.", "Tratamiento dominante", "Nivel dom.",
           "Q inst. (l/s)", "Uso (\\%)", "Op.=Inst.", "Dist. med. (km)", "\\% ind.",
           "\\% ind. 51+"]
    fmt = (f"l p{{{ancho_nombre}}} r r r p{{3cm}} l r r r r r r")
    return longtable(t, cols, cab, fmt, f"resumen_scian{n}.tex",
                     f"Resumen por {NOMBRE_NIVEL[n].lower()}. Usu. = usuarios; Est. = "
                     "establecimientos DENUE distintos; Uso = operación/instalado agregado; "
                     "Op.=Inst. = PTAR cuyo gasto de operación es igual al instalado; "
                     "\\% ind. = establecimientos con PTAR / establecimientos DENUE del código "
                     "en la cuenca (todos y de 51+ personas).")


#%% números para el texto
n_ptar, n_us, n_est = len(b), b.id_usuario.nunique(), b.denue_ID.nunique()
met = b.metodo_asignacion.value_counts()
tt = b.tipo_tratamiento.value_counts()
nv = b.nivel_tratamiento.value_counts()
n_igual = int((b.bandera_capacidad == "OPERACION_IGUAL_A_INSTALADO").sum())
lejos = b[b.dist_ptar_denue_km > 1].sort_values("dist_ptar_denue_km", ascending=False)
s3 = res[3].sort_values("n_ptar", ascending=False)
grandes = s3[s3.n_ptar >= 5]
dom_txt = "; ".join(f"{esc(r.nombre)} ({r.codigo}): {esc(r.tratamiento_dominante.replace('Combinado (biológico + otro)', 'combinado').lower())} en {num(r.pct_tratamiento_dominante, 0)}\\% de sus PTAR con proceso especificado"
                    for r in grandes.itertuples())
conc_c = conc[conc.razon_vs_industria < 0.5]
q_tot = b.q_instalado_ls.sum()
q_sub = b.groupby("scian3").q_instalado_ls.sum().sort_values(ascending=False)
top_q = q_sub.index[0]
uso_ok = b[b.bandera_capacidad == "OK"].uso_capacidad_pct
dic = pd.read_csv(DATOS / "diccionario_datos.csv", encoding="utf-8-sig")
excl = pd.read_csv(DATOS / "pares_excluidos_por_distancia.csv", encoding="utf-8-sig")
# EDA (paso 5)
N_OPT = json.loads((TABLAS / "eda_nivel_optimo.json").read_text(encoding="utf-8"))["nivel"]
niv = leer("eda_nivel_optimo.csv")
prom_n = pd.read_csv(TABLAS / "eda_nivel_optimo_promedios.csv", encoding="utf-8-sig")
asoc = leer("eda_asociaciones.csv")
perf = leer("eda_perfiles_grupo.csv")
dentro = leer("eda_variacion_dentro_grupo.csv")
u_opt = niv[niv.nivel == N_OPT].set_index("variable")
u6 = niv[niv.nivel == 6].set_index("variable")
sig = asoc[asoc.p_perm < 0.05].sort_values("V_cramer", ascending=False)
grupo_txt = f"scian{N_OPT}"

#%% tablas
tab = {n: "\\begin{landscape}\n" + tabla_resumen(n, {6: "3.3cm", 5: "3.3cm", 4: "3.3cm"}.get(n, "4.5cm"))
          + "\\end{landscape}\n" for n in NIVELES}

tab_conc = longtable(
    conc,
    [lambda r: esc(r["codigo"]), lambda r: esc(corta(r["nombre"], 60)),
     lambda r: num(r["n_ptar"], 0), lambda r: num(r["n_denue_clase_cuenca"], 0),
     lambda r: num(r["pct_de_la_clase_con_ptar"], 1),
     lambda r: num(r["dist_estandar_ptar_km"], 1), lambda r: num(r["dist_estandar_industria_km"], 1),
     lambda r: num(r["razon_vs_industria"], 2), lambda r: num(r["vecino_mas_cercano_medio_km"], 1),
     lambda r: f"{esc(r['municipio_principal'])} ({num(r['pct_en_municipio_principal'], 0)}\\%)",
     lambda r: esc(r["lectura"])],
    ["Código", "Clase", "PTAR", "DENUE", "\\% clase", "DE PTAR", "DE ind.", "Razón", "Vecino",
     "Municipio principal", "Lectura"],
    "l p{5.5cm} r r r r r r r p{3.2cm} p{3.5cm}", "concentracion.tex",
    "Concentración espacial de las clases con 3 o más PTAR. DE = distancia estándar (km) "
    "alrededor del centro medio; Razón = DE PTAR / DE de todos los establecimientos DENUE de "
    "la clase en la cuenca; Vecino = distancia media (km) de cada PTAR a la PTAR más cercana "
    "de su clase.")

# fichas por clase (página horizontal)
filas = []
for cod, g in b.sort_values(["scian6", "CONSECUTIVO"]).groupby("scian6", sort=True):
    nom = g.scian6_nombre.iloc[0]
    r6 = res[6].set_index("codigo").loc[cod]
    filas.append(
        f"\\multicolumn{{11}}{{p{{23cm}}}}{{\\cellcolor{{gray!15}}\\textbf{{{cod} {esc(nom)}}} -- "
        f"{len(g)} PTAR; {num(r6.pct_industria, 2)}\\% de los {num(r6.n_denue_cuenca, 0)} "
        f"establecimientos de la clase en la cuenca; tratamiento dominante: "
        f"{esc(r6.tratamiento_dominante)}}} \\\\")
    for r in g.itertuples():
        filas.append(" & ".join([
            str(r.CONSECUTIVO), esc(corta(r.usuario, 55)),
            esc(corta(b.loc[r.Index, "denue_Nombre de la Unidad Económica"], 40)),
            esc(corta(r.actividad_inventario if isinstance(r.actividad_inventario, str) else "--", 60)),
            esc(corta(b.loc[r.Index, "ptar_PROCESO DE TRATAMIENTO"], 40)),
            esc(r.tipo_tratamiento.replace("Combinado (biológico + otro)", "Combinado")),
            esc(r.nivel_tratamiento), num(r.q_instalado_ls, 2),
            num(r.uso_capacidad_pct, 0) + ("*" if r.bandera_capacidad == "OPERACION_IGUAL_A_INSTALADO" else ""),
            num(r.dist_ptar_denue_km, 2), esc(r.municipio_ptar)]) + r" \\")
cab = " & ".join(f"\\textbf{{{c}}}" for c in [
    "Cons.", "Usuario (inventario)", "Establecimiento DENUE", "Actividad (revisión)",
    "Proceso (inventario)", "Tipo", "Nivel", "Q inst.", "Uso \\%", "Dist. km", "Municipio"]) + r" \\"
(TT / "fichas_clase.tex").write_text(
    "{\\tiny\\setlength{\\tabcolsep}{2.5pt}\n\\begin{longtable}{r p{2.8cm} p{2.2cm} p{2.6cm} "
    "p{2.2cm} p{1.4cm} p{1.2cm} r r r p{1.8cm}}\n\\caption{Fichas por clase SCIAN: cada PTAR con su "
    "usuario, lo que produce y cómo trata. * = gasto de operación igual al instalado "
    "(uso no informativo).}\\\\\n\\toprule\n" + cab + "\n\\midrule\n\\endfirsthead\n\\toprule\n"
    + cab + "\n\\midrule\n\\endhead\n\\bottomrule\n\\endfoot\n" + "\n".join(filas)
    + "\n\\end{longtable}}\n", encoding="utf-8")

tab_dic = longtable(
    dic[dic.origen == "Derivada / cruce"], [lambda r: f"\\texttt{{{esc(r['columna'])}}}",
                                            lambda r: esc(r["descripcion"])],
    ["Columna", "Descripción"], "p{4.5cm} p{11cm}", "diccionario.tex",
    "Columnas derivadas de la base de pares. Las demás columnas son las originales del "
    "inventario (prefijo \\texttt{ptar\\_}) y del DENUE (prefijo \\texttt{denue\\_}).")

tab_lejos = longtable(
    lejos, [lambda r: str(r["CONSECUTIVO"]), lambda r: esc(corta(r["usuario"], 50)),
            lambda r: esc(corta(r["denue_Nombre de la Unidad Económica"], 35)),
            lambda r: num(r["dist_ptar_denue_km"], 2), lambda r: esc(r["metodo_asignacion"]),
            lambda r: esc(r["scian6"])],
    ["Cons.", "Usuario", "Establecimiento DENUE", "km", "Método", "SCIAN"],
    "r p{5.5cm} p{4cm} r p{3cm} l", "lejos.tex",
    "Pares con más de 1 km entre la PTAR y el establecimiento DENUE.", label="tab:lejos")

tab_excl = longtable(
    excl, [lambda r: str(r["CONSECUTIVO"]), lambda r: esc(corta(r["usuario"], 55)),
           lambda r: esc(corta(r["denue_Nombre de la Unidad Económica"], 40)),
           lambda r: num(r["dist_ptar_denue_km"], 1), lambda r: esc(r["metodo_asignacion"])],
    ["Cons.", "Usuario", "Establecimiento DENUE", "km", "Método"],
    "r p{6cm} p{4.5cm} r p{3cm}", "excluidos.tex",
    f"Pares excluidos por estar a más de {DIST_MAX_KM:g} km de su establecimiento.",
    label="tab:excl")

tab_niv = longtable(
    niv, [lambda r: esc(r["variable"]), lambda r: str(r["nivel"]), lambda r: str(r["n_grupos"]),
          lambda r: num(r["pct_ptar_en_grupos_3mas"], 0), lambda r: num(r["U"], 3),
          lambda r: num(r["U_azar"], 3), lambda r: f"\\textbf{{{num(r['U_corregido'], 3)}}}",
          lambda r: num(r["p_permutacion"], 3), lambda r: num(r["acierto_loo"], 2),
          lambda r: num(r["acierto_base"], 2)],
    ["Variable", "Díg.", "Grupos", "\\% en 3+", "U", "U azar", "U corr.", "p", "Acierto",
     "Sin SCIAN"], "l r r r r r r r r r", "eda_nivel.tex",
    "Qué tanto explica cada nivel SCIAN el tipo, el nivel y el receptor. U corr. = (U $-$ U azar)"
    " / (1 $-$ U azar), con U azar = media de 999 permutaciones; p = probabilidad de un U igual "
    "o mayor al azar; Acierto = predicción dejando una PTAR fuera; Sin SCIAN = acierto "
    "prediciendo siempre la categoría más común.", label="tab:eda_nivel")

tab_asoc = longtable(
    asoc.sort_values("V_cramer", ascending=False),
    [lambda r: esc(r["var_1"]), lambda r: esc(r["var_2"]), lambda r: num(r["V_cramer"], 2),
     lambda r: num(r["p_perm"], 3) + ("*" if r["p_perm"] < 0.05 else "")],
    ["Variable 1", "Variable 2", "V de Cramér", "p"], "l l r r", "eda_asoc.tex",
    "Asociación entre pares de variables (V de Cramér con corrección de sesgo; p por 999 "
    "permutaciones; * p $<$ 0.05). Se excluye ``No especificado''.")

tab_perf = longtable(
    perf,
    [lambda r: esc(r["grupo"]), lambda r: str(r["n_ptar"]),
     lambda r: f"{esc(str(r['tipo_dominante']).replace('Combinado (biológico + otro)', 'Combinado'))} ({num(r['pct_tipo'], 0)}\\%)",
     lambda r: num(r["pct_secundario"], 0), lambda r: esc(r["receptor_dominante"]),
     lambda r: num(r["pct_descarga_a_cuerpo_de_agua"], 0),
     lambda r: num(r["pct_251mas_personas"], 0), lambda r: num(r["q_instalado_total_ls"], 1),
     lambda r: num(r["q_mediana_ls"], 2), lambda r: num(r["dist_atoyac_mediana_km"], 1)],
    ["Grupo", "PTAR", "Tipo dominante", "\\% sec.", "Receptor dominante", "\\% a cuerpo de agua",
     "\\% 251+ pers.", "Q total (l/s)", "Q mediana", "km al Atoyac"],
    "p{3.4cm} r p{3cm} r p{3cm} r r r r r", "eda_perfiles.tex",
    f"Perfil de los grupos de {N_OPT} dígitos con 3 o más PTAR. \\% sec. = PTAR con nivel "
    "secundario; \\% a cuerpo de agua = descarga a río, barranca, arroyo o canal; km al Atoyac "
    "= distancia mediana de la PTAR al río Atoyac.")

tab_dentro = longtable(
    dentro, [lambda r: esc(r["grupo"]), lambda r: str(r["n_clases"]),
             lambda r: num(r["U_tipo_por_clase"], 2)],
    ["Grupo", "Clases (6 díg.)", "U del tipo por clase"], "p{6cm} r r", "eda_dentro.tex",
    "Variación dentro de cada grupo: cuánto del tipo de tratamiento explica la clase de 6 "
    "dígitos (0 = todas las clases tratan igual; 1 = cada clase trata distinto). Con 1--2 PTAR "
    "por clase, valores altos son esperables por azar.")

perfiles_figs = "".join(
    figura(f"e10_perfil_{str(r.grupo).split()[0]}",
           f"Perfil de {esc(r.grupo)}: ubicación, tipo, nivel, receptor, tamaño, clases y cada PTAR.",
           alto=r"0.85\textheight", pagina=True)
    for r in perf.itertuples())

#%% documento
FIG = {p.stem for p in FIGURAS.glob("*.png")}
faltan = {"m01_pares_cuenca", "g01_codigos_color", "g07_heatmap_tipo_subsector"} - FIG
if faltan:
    sys.exit(f"Faltan figuras {faltan}: corre 03_mapas.py y 04_graficas.py")

doc = rf"""\documentclass[10pt,letterpaper]{{article}}
\usepackage[utf8]{{inputenc}}
\usepackage[T1]{{fontenc}}
\usepackage{{lmodern}}
\usepackage[spanish,es-tabla,es-noshorthands,es-nodecimaldot]{{babel}}
\usepackage[margin=2cm]{{geometry}}
\usepackage{{graphicx,booktabs,longtable,array,float,pdflscape,xcolor,colortbl}}
\usepackage[font=small,labelfont=bf]{{caption}}
\usepackage[hidelinks]{{hyperref}}
\graphicspath{{{{../figuras/}}}}
\setlength{{\parskip}}{{4pt}}
\setlength{{\parindent}}{{0pt}}
\sloppy
\title{{Panorama del tratamiento de aguas residuales por industria\\[2pt]
\large PTAR del inventario CONAGUA 2019 con usuario identificado en el DENUE\\
Cuenca del Alto Atoyac}}
\date{{Generado automáticamente por \texttt{{scripts/analisis\_pares/06\_informe\_latex.py}}}}
\begin{{document}}
\maketitle

\section*{{Resumen}}
Se analizan las \textbf{{{n_ptar} PTAR}} del inventario CONAGUA 2019 dentro de la cuenca a las que
se pudo asignar un usuario del DENUE: \textbf{{{n_us} usuarios}} y \textbf{{{n_est} establecimientos
DENUE}} distintos, clasificados en {b.scian6.nunique()} clases SCIAN de 6 dígitos,
{b.scian4.nunique()} ramas, {b.scian3.nunique()} subsectores y {b.scian2.nunique()} sectores
(todos manufactureros: 31, 32 y 33).

\begin{{itemize}}
\item \textbf{{Tipo de tratamiento.}} {tt.get('Fisicoquímico', 0)} PTAR usan tratamiento
fisicoquímico, {tt.get('Biológico', 0)} biológico, {tt.get('Combinado (biológico + otro)', 0)}
combinado, {tt.get('Físico / primario', 0)} solo físico/primario, {tt.get('Otro', 0)} otro y
{tt.get('No especificado', 0)} no lo especifican.
\item \textbf{{Nivel.}} {nv.get('Secundario', 0)} secundario, {nv.get('Primario', 0)} primario y
{nv.get('No especificado', 0)} sin especificar; ninguna reporta nivel terciario.
\item \textbf{{Qué domina en cada industria}} (subsectores con 5+ PTAR): {dom_txt}.
\item \textbf{{Cuánta agua.}} El gasto instalado suma {num(q_tot, 1)} l/s; el subsector con más
capacidad es {esc(SUBSECTOR.get(top_q, top_q))} ({top_q}) con {num(q_sub.iloc[0], 1)} l/s
({num(100 * q_sub.iloc[0] / q_tot, 0)}\%).
\item \textbf{{Uso de capacidad: dato poco confiable.}} En {n_igual} de {n_ptar} PTAR el gasto de
operación es exactamente igual al instalado. Solo {len(uso_ok)} PTAR permiten calcular un uso
real (mediana {num(uso_ok.median(), 0)}\%).
\item \textbf{{Filtro de distancia.}} Se excluyeron {len(excl)} pares a más de
{DIST_MAX_KM:g} km entre la PTAR y su establecimiento (tabla~\ref{{tab:excl}}).
\item \textbf{{Nivel SCIAN que mejor describe.}} El {NOMBRE_NIVEL[N_OPT].lower()}: es el de mayor
poder explicativo corregido por azar entre los niveles donde al menos 80\% de las PTAR
quedan en grupos de 3 o más (sección~\ref{{sec:eda}}). El cuerpo receptor no depende de la
industria en ningún nivel.
\item \textbf{{Distancia.}} La mediana entre la PTAR y su establecimiento es
{num(b.dist_ptar_denue_km.median() * 1000, 0)} m; {len(lejos)} pares están a más de 1 km
(cuadro~\ref{{tab:lejos}}).
\item \textbf{{Concentración.}} De las {len(conc)} clases con 3+ PTAR, {len(conc_c)} están
claramente concentradas respecto a su propia industria (razón $<0.5$):
{esc(', '.join(f'{r.codigo} {r.nombre}' for r in conc_c.itertuples()))}.
\end{{itemize}}

\subsection*{{El resumen en gráficas de barras}}
{figura('g16_barras_tipo_nivel', 'Tipo y nivel de tratamiento de todas las PTAR.')}
{figura('g17_barras_tipo_subsector', 'Tipo de tratamiento por subsector: conteo (izquierda) y proporción (derecha).')}
{figura('g18_barras_nivel_subsector', 'Nivel de tratamiento por subsector: conteo y proporción.')}
{figura('g19_barras_gasto_subsector', 'Gasto instalado y número de PTAR por subsector.')}
{figura('g20_barras_uso_capacidad', 'Uso de capacidad: la mayoría de las PTAR reporta operación igual al instalado.', ancho=r'0.8\textwidth')}
{figura('g21_barras_distancia', 'Distancia PTAR--establecimiento por rangos y método de asignación.', ancho=r'0.8\textwidth')}
{figura('g22_barras_concentracion', 'Concentración espacial de las clases con 3+ PTAR (razón $<0.5$ = concentrada respecto a su industria).')}
\clearpage
\tableofcontents
\newpage

%% ======================================================================
\section{{Datos y método}}
\subsection{{Base de pares PTAR--usuario}}
La base \texttt{{data/02\_analisis\_pares/base\_pares\_ptar\_denue.csv}} (también en
\texttt{{.xlsx}}) tiene una fila por PTAR y {b.shape[1]} columnas: todas las del inventario
(\texttt{{ptar\_*}}, de \texttt{{ptar\_cuenca\_2019.csv}}), todas las del DENUE maestro de la
cuenca (\texttt{{denue\_*}}) y las columnas derivadas del anexo~\ref{{anexo:dic}}. Un par entra
a la base por una de tres vías:
\begin{{enumerate}}
\item \textbf{{Sección 1, por nombre}} ({met.get('S1 nombre', 0)} PTAR): estado final
\emph{{VALIDADO}} o \emph{{CORREGIDO\_A\_MANO}} en la auditoría de
\texttt{{revision\_coincidencias.xlsx}}.
\item \textbf{{Sección 2, proximidad + giro}} ({met.get('S2 proximidad + giro', 0)} PTAR):
\texttt{{validacion = SI}} en \texttt{{postulados\_proximidad\_giro.csv}}; lo no marcado se toma
como NO.
\item \textbf{{Sugerido por grupo}} ({met.get('S1 sugerido por grupo', 0)} PTAR nueva): una PTAR
sin coincidencia de nombre cuyo establecimiento sugerido \emph{{ya es}} el usuario aceptado de
otra PTAR del mismo usuario (complejo). Se junta con el registro existente; no se crea un
establecimiento nuevo.
\end{{enumerate}}
Al final se excluyen los pares con más de {DIST_MAX_KM:g} km entre la PTAR y el
establecimiento ({len(excl)} pares; tabla~\ref{{tab:excl}}): a esa distancia el
establecimiento es otra sede o las coordenadas del inventario están mal.
{tab_excl}
Unidades de conteo: \emph{{PTAR}} (filas), \emph{{usuarios}} (\texttt{{id\_usuario}}, agrupa
registros del mismo dueño) y \emph{{establecimientos}} (\texttt{{denue\_ID}} distintos;
{n_ptar - n_est} PTAR comparten establecimiento con otra).

\subsection{{Variables del análisis}}
\begin{{description}}
\item[SCIAN por nivel.] Código de la clase del establecimiento DENUE truncado a 6, 5, 4, 3 y 2
dígitos. Los nombres de 4, 3 y 2 dígitos son los del SCIAN; para 5 dígitos no hay catálogo local
y se nombran por sus clases presentes.
\item[Tipo de tratamiento.] El texto libre \texttt{{PROCESO DE TRATAMIENTO}}
({b['ptar_PROCESO DE TRATAMIENTO'].nunique()} variantes) se agrupa por palabras clave:
biológico (lodos activados, anaerobio, reactor, biodiscos, biofiltros\ldots), fisicoquímico
(floculación, coagulación, neutralización, oxidación, filtración\ldots), combinado (biológico +
otro proceso, o ``dual''), físico/primario (sedimentación, cribado, fosa séptica, trampa de
grasas) y otro.
\item[Tratamiento dominante.] Categoría más frecuente entre las PTAR del grupo con proceso
especificado; el porcentaje es sobre esas PTAR. Los empates se muestran como ``A / B''.
\item[Uso de capacidad.] $100\times$ gasto de operación / gasto instalado. Se marca cuando ambos
gastos son iguales (probable copia del dato) o cuando operación $>$ instalado (error).
\item[Distancia.] Línea recta (haversine) entre la PTAR y el establecimiento DENUE.
\item[Porcentaje de la industria.] Establecimientos con PTAR en la base / establecimientos
DENUE del mismo código en la cuenca. Se da también contra los establecimientos de 51 o más
personas, porque casi todos los del DENUE son micro (0--5 personas) y el porcentaje contra el
total sale muy bajo.
\item[Concentración espacial] (solo clase de 6 dígitos con 3+ PTAR). Distancia estándar de sus
PTAR alrededor del centro medio comparada con la de todos los establecimientos DENUE de la misma
clase en la cuenca (silueta CONAGUA). Razón $<0.5$: concentrada respecto a su industria;
$0.5$--$1$: dispersión parecida; $>1$: más dispersa.
\end{{description}}

\subsection{{Códigos de color}}
Los colores son fijos en todo el informe. La industria se codifica con dos canales para no pasar
de 8 colores: \textbf{{forma = sector}} (círculo 31, cuadrado 32, triángulo 33) y \textbf{{color =
subsector dentro de su sector}}. ``No especificado'' siempre es gris.
{figura('g01_codigos_color', 'Códigos de color y forma.')}

\subsection{{Reproducibilidad}}
Scripts en \texttt{{scripts/analisis\_pares/}}, en orden: \texttt{{01\_base\_pares.py}} (base),
\texttt{{02\_tablas\_scian.py}} (tablas en \texttt{{outputs/02\_analisis\_pares/tablas/}}),
\texttt{{03\_mapas.py}} y \texttt{{04\_graficas.py}} (figuras en
\texttt{{outputs/02\_analisis\_pares/figuras/}}), \texttt{{05\_eda\_nivel\_optimo.py}} (EDA de
la sección~\ref{{sec:eda}}) y \texttt{{06\_informe\_latex.py}} (este documento). Si cambia la
validación de las secciones 1 o 2, basta con volver a correr los seis.

%% ======================================================================
\section{{Panorama general}}
{figura('m01_pares_cuenca', f'Las {n_ptar} PTAR y su usuario DENUE en toda la cuenca. Forma = sector, color = subsector; línea = par PTAR--usuario.', alto=r'0.86\textheight', pagina=True)}
{figura('m01b_pares_zoom', 'Acercamiento a la zona con más PTAR (9 km).', alto=r'0.42\textheight')}
{figura('m01c_pares_zoom_nucleo', 'Núcleo más denso (2 km). Las líneas que salen del cuadro van a usuarios lejanos.', alto=r'0.42\textheight')}
{figura('m03_tratamiento', 'Tipo de tratamiento de cada PTAR.', alto=r'0.8\textheight', pagina=True)}
{figura('m06_nivel', 'Nivel de tratamiento de cada PTAR.', alto=r'0.8\textheight', pagina=True)}
{figura('g10_heatmap_tipo_nivel', 'Tipo contra nivel de tratamiento.', ancho=r'0.6\textwidth')}
\subsection{{Capacidad: cuánta agua tratan}}
{figura('g15_gasto_tipo_subsector', 'Gasto instalado por subsector y tipo de tratamiento.')}
{figura('m07_capacidad', 'Gasto instalado (tamaño) y uso de capacidad (color).', alto=r'0.8\textheight', pagina=True)}
{figura('g14_capacidad', f'Gasto instalado contra gasto de operación. {n_igual} de {n_ptar} PTAR reportan el mismo valor en ambos.')}
\subsection{{Distancia PTAR--establecimiento}}
{figura('m08_distancia', 'Pares por método de asignación; grosor de línea proporcional a la distancia (tope 10 km).', alto=r'0.8\textheight', pagina=True)}
{figura('g13_distancia_subsector', '¿Qué tan lejos está cada PTAR del establecimiento que potencialmente trata?')}
{tab_lejos}

%% ======================================================================
\section{{Sector SCIAN (2 dígitos)}}
Los tres sectores son manufactura (el SCIAN la divide en 31, 32 y 33); por eso este nivel es
sobre todo un agregado. La comparación útil está en los subsectores.
{tab[2]}
{figura('g02_pasteles_sector', 'Tipo y nivel de tratamiento por sector.', ancho=r'0.85\textwidth')}
{figura('m04_tratamiento_por_sector', 'Tipo de tratamiento en el mapa, un panel por sector.')}
{figura('m06b_nivel_por_sector', 'Nivel de tratamiento en el mapa, un panel por sector.')}
""" + "".join(figura(f"m02b_sector_{s}", f"Sector {s}: {esc(SECTOR[s])}. Etiqueta = clase SCIAN.",
                      alto=r"0.82\textheight", pagina=True) for s in sorted(SECTOR)) + rf"""

%% ======================================================================
\section{{Subsector SCIAN (3 dígitos)}}
{tab[3]}
{figura('m02_subsector', 'PTAR por subsector de su usuario.', alto=r'0.8\textheight', pagina=True)}
{figura('g07_heatmap_tipo_subsector', 'PTAR por subsector y tipo de tratamiento.')}
{figura('g07b_heatmap_nivel_subsector', 'PTAR por subsector y nivel de tratamiento.', ancho=r'0.75\textwidth')}
{figura('g03_pasteles_tipo_subsector', 'Tipo de tratamiento por subsector.')}
{figura('g04_pasteles_nivel_subsector', 'Nivel de tratamiento por subsector.')}
{figura('m05_tratamiento_por_subsector', 'Tipo de tratamiento en el mapa, un panel por subsector.', alto=r'0.85\textheight', pagina=True)}
{figura('g12_pct_industria', 'Parte de cada industria de la cuenca que representan los usuarios con PTAR.')}
{figura('g11_heatmap_subsector_municipio', 'Dónde están: PTAR por subsector y municipio.')}

%% ======================================================================
\section{{Rama SCIAN (4 dígitos)}}
{tab[4]}
{figura('g08_heatmap_tipo_rama', 'PTAR por rama y tipo de tratamiento.', alto=r'0.8\textheight')}
{figura('g05_pasteles_tipo_rama', 'Tipo de tratamiento por rama (ramas con 2+ PTAR).')}

%% ======================================================================
\section{{Subrama SCIAN (5 dígitos)}}
{tab[5]}

%% ======================================================================
\section{{Clase SCIAN (6 dígitos)}}
A este nivel {int((res[6].n_ptar == 1).sum())} de las {len(res[6])} clases tienen una sola
PTAR, así que se describe cada planta (fichas) y solo se miden dominancia y concentración donde
hay al menos 2 o 3 PTAR.
{tab[6]}
{figura('g09_heatmap_tipo_clase', 'PTAR por clase SCIAN y tipo de tratamiento (todas las clases).', alto=r'0.88\textheight', pagina=True)}
{figura('g06_pasteles_tipo_clase', 'Tipo de tratamiento por clase (clases con 2+ PTAR).')}
\begin{{landscape}}
\subsection{{Concentración espacial en la cuenca}}
{tab_conc}\end{{landscape}}
{figura('m09_concentracion_clase6', 'Clases con 3+ PTAR: sus PTAR, los establecimientos DENUE de la clase y las distancias estándar.', alto=r'0.85\textheight', pagina=True)}
\begin{{landscape}}
\subsection{{Fichas por clase}}
\input{{tablas_tex/fichas_clase}}
\end{{landscape}}

%% ======================================================================
\section{{EDA a fondo en el nivel que mejor describe}}\label{{sec:eda}}
\subsection{{¿Qué nivel SCIAN describe mejor el tratamiento?}}
Un nivel más fino siempre ``explica'' más, porque con grupos de una sola PTAR cada grupo es
perfectamente homogéneo. Para comparar niveles de forma justa se usan tres medidas para el tipo
de tratamiento, el nivel de tratamiento y el cuerpo receptor (cuadro~\ref{{tab:eda_nivel}}):
\begin{{description}}
\item[U corregido.] Coeficiente de incertidumbre $U(Y|\mathrm{{SCIAN}})$ (fracción de la entropía de $Y$
que explica el código) menos el que daría un agrupamiento al azar con los mismos tamaños de grupo
(999 permutaciones), escalado: $(U-U_{{azar}})/(1-U_{{azar}})$.
\item[Acierto dejando una fuera.] Se predice cada PTAR con la categoría más común de las
\emph{{otras}} PTAR de su grupo (si está sola, con el nivel superior) y se compara con predecir
siempre la categoría más común.
\item[Cobertura.] Porcentaje de PTAR en grupos de 3 o más; sin eso no hay grupos que describir.
\end{{description}}
\textbf{{Regla:}} el nivel óptimo es el de mayor U corregido promedio entre los niveles con
cobertura $\ge$ 80\%. Resultado: \textbf{{{NOMBRE_NIVEL[N_OPT].lower()}}}. A este nivel el
SCIAN explica el tipo (U corr. {num(u_opt.loc['Tipo de tratamiento', 'U_corregido'], 2)},
p = {num(u_opt.loc['Tipo de tratamiento', 'p_permutacion'], 3)}) y el nivel de tratamiento
(U corr. {num(u_opt.loc['Nivel de tratamiento', 'U_corregido'], 2)},
p = {num(u_opt.loc['Nivel de tratamiento', 'p_permutacion'], 3)}) más allá del azar, con
{num(u_opt.loc['Tipo de tratamiento', 'pct_ptar_en_grupos_3mas'], 0)}\% de las PTAR en grupos
describibles. A 6 dígitos el U corregido es más alto
({num(u6.loc['Tipo de tratamiento', 'U_corregido'], 2)} para el tipo): las PTAR de la misma
clase exacta sí tratan parecido, pero solo
{num(u6.loc['Tipo de tratamiento', 'pct_ptar_en_grupos_3mas'], 0)}\% de las PTAR están en
clases con 3+ plantas. El \textbf{{cuerpo receptor no depende de la industria}} en ningún nivel
(p $\ge$ {num(niv[niv.variable == 'Cuerpo receptor'].p_permutacion.min(), 2)}): a dónde descarga
una planta depende de dónde está, no de qué produce.
{figura('e01_nivel_optimo', 'Comparación de niveles SCIAN. Sombreado: nivel elegido.')}
{tab_niv}

\subsection{{Qué variables van juntas}}
Asociaciones significativas (p $<$ 0.05), de mayor a menor:
{esc('; '.join(f'{r.var_1} -- {r.var_2} (V = {r.V_cramer:.2f})' for r in sig.itertuples()))}.
{figura('e02_asociaciones', 'Matriz de asociación entre variables.', ancho=r'0.75\textwidth')}
{tab_asoc}

\subsection{{Cruces en el nivel óptimo}}
{figura('e03_grupo_receptor', 'A dónde descarga cada industria.')}
{figura('e04_grupo_tamano', 'Tamaño de los establecimientos por industria.', ancho=r'0.8\textwidth')}
{figura('e05_tipo_receptor', 'A dónde descarga cada tipo de tratamiento.', ancho=r'0.85\textwidth')}
{figura('e06_tipo_tamano', 'Tipo de tratamiento según tamaño del establecimiento.', ancho=r'0.7\textwidth')}
{figura('e07_nivel_receptor', 'Nivel de tratamiento según cuerpo receptor.', ancho=r'0.85\textwidth')}
{figura('e08_gasto_y_atoyac_grupo', 'Gasto instalado y distancia al río Atoyac por industria.')}
{figura('e09_gasto_tipo_nivel', 'Gasto instalado según tipo y nivel de tratamiento.')}

\begin{{landscape}}
\subsection{{Perfil de cada industria}}
{tab_perf}
\end{{landscape}}
{tab_dentro}
{perfiles_figs}

\section{{Problemas y limitaciones}}
\begin{{itemize}}
\item \textbf{{Granularidad.}} A 6 dígitos casi todas las clases tienen 1 PTAR: los porcentajes y
el ``dominante'' de una clase con 1 o 2 plantas no son estadística, solo describen esas plantas.
\item \textbf{{Uso de capacidad.}} {n_igual} de {n_ptar} PTAR tienen operación = instalado
(probable copia del dato en el inventario); el uso agregado de las tablas está inflado por eso.
\item \textbf{{Proceso no especificado.}} {tt.get('No especificado', 0)} PTAR no dicen su proceso
y {nv.get('No especificado', 0)} no dicen su nivel.
\item \textbf{{Pares lejanos.}} Se excluyeron {len(excl)} pares a más de {DIST_MAX_KM:g} km; aun
así {len(lejos)} pares quedan entre 1 y {DIST_MAX_KM:g} km (otra entrada del predio o
coordenadas imprecisas).
\item \textbf{{Pocas PTAR por grupo.}} Con {n_ptar} PTAR, las pruebas por permutación tienen
poca potencia: una asociación no significativa no prueba que no exista.
\item \textbf{{Establecimientos compartidos.}} {n_ptar - n_est} PTAR comparten establecimiento DENUE
con otra (complejos y multisedes); por eso los conteos de PTAR y de establecimientos difieren.
\item \textbf{{Denominador de la industria.}} El DENUE cuenta unidades económicas, no plantas
que descargan; el porcentaje contra establecimientos de 51+ personas es el más comparable.
\item \textbf{{Inventario 2019 contra DENUE actual.}} Algunos usuarios pudieron cambiar de
actividad o razón social.
\end{{itemize}}

\appendix
\section{{Diccionario de la base de pares}}\label{{anexo:dic}}
{tab_dic}
\end{{document}}
"""
TEX.write_text(doc, encoding="utf-8")
print(f"LaTeX -> {TEX.relative_to(ROOT)}")

#%% compilar
if "--sin-compilar" in sys.argv:
    sys.exit(0)
if shutil.which("latexmk"):
    cmd = ["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error", TEX.name]
    corridas = [cmd]
elif shutil.which("pdflatex"):
    corridas = [["pdflatex", "-interaction=nonstopmode", TEX.name]] * 2
else:
    sys.exit("No encontré latexmk ni pdflatex: compila el .tex a mano.")
for c in corridas:
    r = subprocess.run(c, cwd=INFORME, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if r.returncode != 0:
        print(r.stdout[-3000:])
        sys.exit(f"Falló la compilación ({' '.join(c)}). Revisa {TEX.with_suffix('.log').name}")
print(f"PDF   -> {TEX.with_suffix('.pdf').relative_to(ROOT)}")
