"""
Libro de revisión del cruce PTAR ↔ DENUE (lo usa 04_mapas_tablas_cruce.py).

  data/01_porcessed/cruce_ptar_denue/revision_coincidencias.xlsx
    LEEME              instrucciones
    SOLO_NOMBRE, BAJA, MEDIA, ALTA, SIN_COINCIDENCIA
                       una fila por PTAR: datos de la PTAR | datos del establecimiento DENUE
                       candidato | evidencia de la coincidencia | columnas para auditar
                       (amarillas). Cada PTAR aparece en UNA sola hoja.
    OTROS_CANDIDATOS   todos los demás candidatos de cada PTAR, con sus datos DENUE
                       (solo consulta: si uno es el correcto, copia su ID a denue_ID_correcto)

leer_ediciones() recupera lo auditado (validacion, denue_ID_correcto, comentario) de todas
las hojas; si el libro no existe, lo toma del CSV anterior (validacion_manual.csv).
"""

from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

EDITABLES = ["validacion", "denue_ID_correcto", "comentario"]
HOJAS_CLASE = {"SOLO_NOMBRE": "SOLO_NOMBRE", "BAJA": "BAJA", "MEDIA": "MEDIA", "ALTA": "ALTA",
               "SIN_COINCIDENCIA_NOMBRE": "SIN_COINCIDENCIA"}

# Color de encabezado por bloque (prefijo de columna)
BLOQUES = {"ptar_": ("PTAR (inventario CONAGUA 2019)", "256abf"),
           "denue_": ("Establecimiento DENUE candidato", "d95926"),
           "ev_": ("Evidencia de la coincidencia", "52514e"),
           "": ("Auditoría (llenar)", "c98500")}
AMARILLO = PatternFill("solid", fgColor="fff4cc")


def leer_ediciones(xlsx: Path, csv_anterior: Path) -> pd.DataFrame:
    """CONSECUTIVO, mejor_denue_ID + columnas editables de la revisión anterior."""
    cols = ["CONSECUTIVO", "mejor_denue_ID", *EDITABLES]
    if xlsx.exists():
        # fila 1 = título de bloque, fila 2 = nombres de columna
        hojas = pd.read_excel(xlsx, sheet_name=list(HOJAS_CLASE.values()), dtype=str, header=1)
        df = pd.concat(hojas.values(), ignore_index=True).rename(
            columns={"ptar_CONSECUTIVO": "CONSECUTIVO", "denue_ID": "mejor_denue_ID"})
    elif csv_anterior.exists():
        df = pd.read_csv(csv_anterior, encoding="utf-8-sig", dtype=str)
    else:
        return pd.DataFrame(columns=cols)
    for c in cols:
        if c not in df:
            df[c] = ""
    df = df[cols].fillna("")
    df = df[df["CONSECUTIVO"].str.strip() != ""]
    df["CONSECUTIVO"] = df["CONSECUTIVO"].astype(float).astype(int)
    # Excel puede convertir IDs a número con ".0"
    for c in ("mejor_denue_ID", "denue_ID_correcto"):
        df[c] = df[c].str.replace(r"\.0$", "", regex=True).str.strip()
    return df.drop_duplicates("CONSECUTIVO", keep="last")


def _bloque(col: str) -> str:
    if col in EDITABLES:
        return ""
    for pre in ("ptar_", "denue_", "ev_"):
        if col.startswith(pre):
            return pre
    return "ev_"


def _escribir_hoja(ws, df: pd.DataFrame, editable: bool) -> None:
    cols = list(df.columns)
    if not cols:
        return
    # Fila 1: nombre del bloque; fila 2: nombre de columna
    for j, c in enumerate(cols, start=1):
        titulo, color = BLOQUES[_bloque(c)]
        relleno = PatternFill("solid", fgColor=color)
        a = ws.cell(row=1, column=j, value=titulo)
        b = ws.cell(row=2, column=j, value=c)
        for cel in (a, b):
            cel.fill = relleno
            cel.font = Font(bold=True, color="FFFFFF")
            cel.alignment = Alignment(wrap_text=True, vertical="top")
    for i, fila in enumerate(df.itertuples(index=False), start=3):
        for j, v in enumerate(fila, start=1):
            if pd.isna(v):
                v = None
            cel = ws.cell(row=i, column=j, value=v)
            cel.alignment = Alignment(wrap_text=False, vertical="top")
            if editable and cols[j - 1] in EDITABLES:
                cel.fill = AMARILLO
    # Unir celdas del encabezado de bloque
    inicio = 1
    for j in range(2, len(cols) + 2):
        if j > len(cols) or _bloque(cols[j - 1]) != _bloque(cols[inicio - 1]):
            if j - 1 > inicio:
                ws.merge_cells(start_row=1, start_column=inicio, end_row=1, end_column=j - 1)
            inicio = j
    # Anchos
    for j, c in enumerate(cols, start=1):
        largo = max([len(str(c))] + [len(str(v)) for v in df[c].head(200) if pd.notna(v)])
        ws.column_dimensions[get_column_letter(j)].width = min(max(10, largo + 2), 45)
    ws.freeze_panes = "C3"
    ws.auto_filter.ref = f"A2:{get_column_letter(len(cols))}{len(df) + 2}"
    if editable and "validacion" in cols and len(df):
        col = get_column_letter(cols.index("validacion") + 1)
        dv = DataValidation(type="list", formula1='"SI,NO"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col}3:{col}{len(df) + 2}")


def escribir_revision(xlsx: Path, por_clase: dict[str, pd.DataFrame],
                      otros: pd.DataFrame, leeme: list[str]) -> bool:
    """Escribe el libro. Devuelve False si está abierto en Excel (no se puede sobrescribir)."""
    tmp = xlsx.with_suffix(".tmp.xlsx")
    with pd.ExcelWriter(tmp, engine="openpyxl") as w:
        pd.DataFrame({"Cómo revisar": leeme}).to_excel(w, sheet_name="LEEME", index=False)
        for clase, hoja in HOJAS_CLASE.items():
            pd.DataFrame().to_excel(w, sheet_name=hoja)
        pd.DataFrame().to_excel(w, sheet_name="OTROS_CANDIDATOS")
    wb = load_workbook(tmp)
    ws = wb["LEEME"]
    ws.column_dimensions["A"].width = 130
    for fila in ws.iter_rows(min_row=2):
        fila[0].alignment = Alignment(wrap_text=True, vertical="top")
    for clase, hoja in HOJAS_CLASE.items():
        _escribir_hoja(wb[hoja], por_clase.get(clase, pd.DataFrame()), editable=True)
    _escribir_hoja(wb["OTROS_CANDIDATOS"], otros, editable=False)
    wb.save(tmp)
    try:
        tmp.replace(xlsx)
        return True
    except PermissionError:
        return False
