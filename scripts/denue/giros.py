"""
Compatibilidad de actividad entre el inventario de PTAR y el SCIAN del DENUE.

Lo usan 03_cruce_ptar_denue.py (columnas giro_compatible / sector_compatible) y
04b_resultados_cruce.py (sugerencias por giro + distancia y validación de giros).

Dos niveles:
  giro_compatible    giro del inventario CONAGUA (INDUSTRIAL, AGROPECUARIO…) vs sector SCIAN.
                     Es grueso: INDUSTRIAL abarca todo 31-33.
  sector_compatible  sector de la revisión manual (rev_sector, texto libre) vs subsector
                     SCIAN de 3-4 dígitos. Es el que discrimina.
"""

from nombres import sin_acentos

# Giro del inventario CONAGUA -> prefijos SCIAN compatibles
GIRO_A_SCIAN = {
    "INDUSTRIAL": ("31", "32", "33"), "AGROPECUARIO": ("11",), "PECUARIO": ("11",),
    "MINERIA": ("21", "327"), "ALMACENAMIENTO Y DISTRIBUCION DE PETROLEO Y GAS": ("49", "43", "46"),
    "SERVICIOS": ("46", "48", "49", "56", "62", "81", "33"),
}

# Sector de la revisión manual (rev_sector, texto libre) -> subsectores SCIAN compatibles.
# Se buscan las palabras clave dentro del texto; un sector puede activar varias
# ("Automotriz – plásticos" -> 336 + 326). "Por confirmar" o vacío -> sin dato.
SECTOR_A_SCIAN = {
    "TEXTIL": ("313", "314", "315"), "ALIMENTOS": ("311", "312"), "BEBIDAS": ("312",),
    "LACTEOS": ("3115",), "AUTOMOTRIZ": ("336", "3363"), "QUIMIC": ("325",),
    "PETROQUIMIC": ("325", "324"), "AGROQUIMIC": ("325",), "FARMACEUTIC": ("3254",),
    "PLASTICO": ("326",), "POLIMERO": ("325", "326"), "CERAMIC": ("327",),
    "CEMENTO": ("327",), "CONSTRUCCION": ("327",), "VIDRIO": ("327",),
    "MINERIA": ("212", "327"), "METALMECANIC": ("332", "333"), "MAQUINARIA": ("333",),
    "HERRAMIENTAS": ("332",), "METALURGIC": ("331", "332"), "SIDERURGIC": ("331",),
    "FUNDICION": ("331",), "PAPELERA": ("322",), "PAPEL": ("322",),
    "ELECTRIC": ("335", "334"), "ELECTRONIC": ("334", "335"), "BATERIAS": ("3359",),
    "ACUMULADORES": ("3359",), "EQUIPO MEDICO": ("3391",), "DISPOSITIVOS MEDICOS": ("3391",),
    "GANADERIA": ("112", "311"), "RESIDUOS": ("562",), "ENVASADO": ("322", "326", "332"),
    "LIMPIEZA": ("3256",),
}


def norm_txt(s) -> str:
    return " ".join(sin_acentos(str(s)).upper().split()) if isinstance(s, str) else ""


def prefijos_giro(giro) -> tuple[str, ...]:
    return GIRO_A_SCIAN.get(norm_txt(giro), ())


def prefijos_sector(rev_sector) -> tuple[str, ...]:
    s = norm_txt(rev_sector)
    return tuple(dict.fromkeys(p for k, ps in SECTOR_A_SCIAN.items() if k in s for p in ps))


def giro_compatible(giro, scian) -> bool | None:
    """¿El SCIAN del DENUE cae en los sectores del giro CONAGUA? None si no hay regla."""
    pre, scian = prefijos_giro(giro), str(scian or "")
    return scian.startswith(pre) if pre and scian else None


def sector_compatible(rev_sector, scian) -> bool | None:
    """¿El subsector SCIAN del DENUE corresponde al sector de la revisión manual?"""
    pre, scian = prefijos_sector(rev_sector), str(scian or "")
    return scian.startswith(pre) if pre and scian else None
