"""
Estilo común de los reportes PDF (05_reporte_pdf.py, 06_informe_validadas_pdf.py):
fuente DejaVu (acentos y símbolos), paleta, estilos de párrafo, tablas, imágenes y pie de página.
"""

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_CENTER  # noqa: E402
from reportlab.lib.pagesizes import letter  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import cm  # noqa: E402
from reportlab.lib.utils import ImageReader  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (Image, LongTable, Paragraph, SimpleDocTemplate,  # noqa: E402
                                Table, TableStyle)

# Paleta (referencia validada): categórica en orden fijo; "Otros" en gris neutro.
# En gráficas de dispersión/mapas usar como máximo las 3 primeras (+ "Otros").
CATEGORICA = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
GRIS_OTROS = "#c3c2b7"
TINTA, TINTA_2, REJILLA, SUPERFICIE = "#0b0b0b", "#52514e", "#e1e0d9", "#fcfcfb"

# Fuente con acentos y símbolos (DejaVu viene con matplotlib)
_ttf = Path(font_manager.findfont("DejaVu Sans"))
pdfmetrics.registerFont(TTFont("DejaVu", str(_ttf)))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(_ttf.with_name("DejaVuSans-Bold.ttf"))))
pdfmetrics.registerFont(TTFont("DejaVu-Oblique", str(_ttf.with_name("DejaVuSans-Oblique.ttf"))))
pdfmetrics.registerFont(TTFont("DejaVu-BoldOblique",
                               str(_ttf.with_name("DejaVuSans-BoldOblique.ttf"))))
# Para que <b> e <i> funcionen dentro de los párrafos
pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold",
                              italic="DejaVu-Oblique", boldItalic="DejaVu-BoldOblique")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": TINTA,
                     "axes.edgecolor": "#c3c2b7", "axes.labelcolor": TINTA_2,
                     "xtick.color": TINTA_2, "ytick.color": TINTA_2})

_base = getSampleStyleSheet()
ST = {
    "titulo": ParagraphStyle("t", parent=_base["Title"], fontName="DejaVu-Bold", fontSize=18,
                             leading=22, textColor=TINTA),
    "h1": ParagraphStyle("h1", parent=_base["Heading1"], fontName="DejaVu-Bold", fontSize=14,
                         leading=18, spaceBefore=6, spaceAfter=6, textColor=TINTA),
    "h2": ParagraphStyle("h2", parent=_base["Heading2"], fontName="DejaVu-Bold", fontSize=11,
                         leading=14, spaceBefore=8, spaceAfter=4, textColor=TINTA),
    "p": ParagraphStyle("p", parent=_base["BodyText"], fontName="DejaVu", fontSize=9,
                        leading=12.5, spaceAfter=5, textColor=TINTA),
    "nota": ParagraphStyle("n", parent=_base["BodyText"], fontName="DejaVu", fontSize=7.5,
                           leading=10, textColor=TINTA_2),
    "celda": ParagraphStyle("c", fontName="DejaVu", fontSize=6.8, leading=8.2, textColor=TINTA),
    "celda_b": ParagraphStyle("cb", fontName="DejaVu-Bold", fontSize=6.8, leading=8.2,
                              textColor=colors.white),
    "centro": ParagraphStyle("ce", fontName="DejaVu", fontSize=8, leading=10,
                             alignment=TA_CENTER, textColor=TINTA_2),
}


def P(texto, estilo="p"):
    return Paragraph(texto, ST[estilo])


def esc(s) -> str:
    if s is None or (isinstance(s, float) and math.isnan(s)) or s is pd.NA:
        return ""
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def tabla(df: pd.DataFrame, anchos_cm: list[float], larga=False):
    datos = [[Paragraph(esc(c), ST["celda_b"]) for c in df.columns]]
    datos += [[Paragraph(esc(v), ST["celda"]) for v in fila] for fila in df.itertuples(index=False)]
    T = LongTable if larga else Table
    t = T(datos, colWidths=[a * cm for a in anchos_cm], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#256abf")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f3ef")]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor(REJILLA)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def imagen(ruta: Path, ancho_cm: float):
    w, h = ImageReader(str(ruta)).getSize()
    return Image(str(ruta), width=ancho_cm * cm, height=ancho_cm * cm * h / w)


def construir_pdf(ruta: Path, story: list, titulo: str, pie: str) -> None:
    def pie_pagina(canvas, doc):
        canvas.saveState()
        canvas.setFont("DejaVu", 7)
        canvas.setFillColor(colors.HexColor(TINTA_2))
        canvas.drawString(1.8 * cm, 1.1 * cm, pie)
        canvas.drawRightString(letter[0] - 1.8 * cm, 1.1 * cm, f"p. {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(ruta), pagesize=letter, leftMargin=1.8 * cm,
                            rightMargin=1.8 * cm, topMargin=1.6 * cm, bottomMargin=1.8 * cm,
                            title=titulo, author="")
    doc.build(story, onFirstPage=pie_pagina, onLaterPages=pie_pagina)
