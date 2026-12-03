"""
Normalización de nombres de empresas (razón social / nombre comercial).

Lo usan 02_denue_maestro.py (duplicados) y 03_cruce_ptar_denue.py (coincidencias).

  normalizar_nombre("CIA. INDUSTRIAL PAPELERA POBLANA, S.A. DE C.V.")
      -> "COMPANIA INDUSTRIAL PAPELERA POBLANA"
  variantes_nombre("SPINTEX, S.A. DE C.V. (ANTES KERAMICA, S.A. DE C.V.)")
      -> ["SPINTEX", "KERAMICA"]
  palabras("COMPANIA INDUSTRIAL PAPELERA POBLANA")
      -> ["INDUSTRIAS", "PAPELERA", "POBLANA"]      (sin vacías, con sinónimos unificados)
  alias_corporativos("JOHNSON CONTROLS, S.A. DE C.V. (ANTES KEIPER DE MÉXICO, S.A. DE C.V.)")
      -> ["ADIENT"]        (nombres alternos guardados a mano en alias_empresas.csv)
"""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import pandas as pd

# Formas jurídicas (ya sin puntos): SA DE CV, S DE RL DE CV, SAPI DE CV, SPR DE RI, SC, AC…
FORMAS_JURIDICAS = re.compile(
    r"\b(S\s?A\s?P\s?I|S\s?A\s?B|S\s?A|S\s?DE\s?R\s?L|S\s?R\s?L|S\s?C|A\s?C|S\s?P\s?R|S\s?C\s?L"
    r"|I\s?A\s?P|A\s?R\s?I\s?C)\b(\s+DE\s+(C\s?V|R\s?L|R\s?I|I\s?P|R\s?L\s?DE\s?C\s?V))*\b"
    r"|\bDE\s+C\s?V\b|\bDE\s+R\s?[LI]\b"
)

VACIAS = {
    "DE", "DEL", "LA", "LAS", "EL", "LOS", "Y", "E", "O", "EN", "A", "AL", "CON", "POR", "PARA",
    "SIN", "NOMBRE", "NOIMBRE", "COMPANIA", "CO", "THE", "OF", "AND", "INC", "LTD", "GMBH",
}

# Abreviaturas y variantes frecuentes -> forma canónica
SINONIMOS = {
    "CIA": "COMPANIA", "FAB": "FABRICA", "FCA": "FABRICA",
    "IND": "INDUSTRIAS", "INDS": "INDUSTRIAS", "INDUSTRIA": "INDUSTRIAS",
    "INDUSTRIAL": "INDUSTRIAS", "INDUSTRIALES": "INDUSTRIAS",
    "LAB": "LABORATORIOS", "LABS": "LABORATORIOS", "LABORATORIO": "LABORATORIOS",
    "MEX": "MEXICO", "MEXICANA": "MEXICO", "MEXICANO": "MEXICO", "MEXICANOS": "MEXICO",
    "MEXICANAS": "MEXICO", "DIST": "DISTRIBUIDORA", "COMERCIALIZADORA": "COMERCIAL",
    "PROD": "PRODUCTOS", "PRODUCTO": "PRODUCTOS", "INT": "INTERNACIONAL",
    "INTL": "INTERNACIONAL", "ALIM": "ALIMENTOS", "TEXTILES": "TEXTIL", "TEXTILERA": "TEXTIL",
    "QUIMICOS": "QUIMICA", "QUIMICO": "QUIMICA", "QUIMICAS": "QUIMICA",
    "MAQUILADORA": "MAQUILA", "MAQUILAS": "MAQUILA", "EMBOTELLADORA": "EMBOTELLADORA",
}

# Calificativos geográficos: forman parte del nombre ("LUK MEXICO", "LUK PUEBLA") pero no
# identifican a la empresa. El cruce les da un peso mínimo (ver 03_cruce_ptar_denue.py)
# para que "LUK MEXICO" ~ "LUK PUEBLA" no quede en 65 % solo por el lugar.
GEOGRAFICAS = {"MEXICO", "PUEBLA", "TLAXCALA"}

# Apóstrofos y acentos sueltos: "SON´S" -> "SONS" (no "SON S")
APOSTROFOS = re.compile(r"[´'`’‘]")


def sin_acentos(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def normalizar_nombre(s) -> str:
    """Mayúsculas, sin acentos, sin forma jurídica ni puntuación."""
    if not isinstance(s, str) or not s.strip():
        return ""
    s = APOSTROFOS.sub("", s)
    s = sin_acentos(s).upper().replace("&", " Y ")
    s = s.replace(".", "")                      # S.A. -> SA ; LAB. -> LAB
    s = re.sub(r"[^A-Z0-9 ]", " ", s)           # comas, guiones, comillas…
    s = FORMAS_JURIDICAS.sub(" ", s)
    return " ".join(s.split())


def variantes_nombre(s) -> list[str]:
    """Nombre principal + alias entre paréntesis + razones sociales 'ANTES …' / 'Y/O …'."""
    if not isinstance(s, str) or not s.strip():
        return []
    crudos = [re.sub(r"\(.*?\)", " ", s)] + re.findall(r"\((.*?)\)", s)
    partes = []
    for c in crudos:
        c = re.sub(r"^\s*ANTES\s+", "", c, flags=re.I)
        partes += re.split(r"\bY/O\b|\bQUE A SU VEZ ANTES ERA\b|\bANTES\b|\bO\s+(?=[A-Z]{4,})",
                           c, flags=re.I)
    out = []
    for p in partes:
        n = normalizar_nombre(p)
        if n and n not in out:
            out.append(n)
    return out


def palabras(nombre_norm: str) -> list[str]:
    """Palabras informativas: sin vacías, con sinónimos unificados, ≥ 3 letras o dígitos."""
    out = []
    for w in nombre_norm.split():
        w = SINONIMOS.get(w, w)
        if w not in VACIAS and (len(w) >= 3 or w.isdigit()) and w not in out:
            out.append(w)
    return out


def sigla(nombre_norm: str) -> str:
    """Iniciales de las palabras informativas (≥ 3), p. ej. 'MEXICO INDUSTRIAS MARCAS' -> 'MIM'."""
    ps = [w for w in nombre_norm.split() if w not in VACIAS]
    return "".join(w[0] for w in ps) if len(ps) >= 3 else ""


# Designadores de planta/unidad: "… DE MEXICO A", "(PLANTA TEXMELUCAN)", "(DIVISION FORJAS)"
DESIGNADOR_PLANTA = re.compile(r"\b(PLANTA|DIVISION|UNIDAD|SUCURSAL|SUC|BODEGA)\b.*$")


def clave_empresa(nombre_norm: str) -> str:
    """Clave para agrupar registros del mismo usuario: palabras informativas ordenadas,
    sin designadores de planta. Las letras sueltas (A, B, C) ya se pierden en palabras().
      'DRAEXLMAIER COMPONENTS AUTOMOTIVE DE MEXICO B' -> 'AUTOMOTIVE COMPONENTS DRAEXLMAIER MEXICO'
      'CIA CERILLERA ATLAS' y 'COMPANIA CERILLERA ATLAS' -> 'ATLAS CERILLERA'"""
    n = DESIGNADOR_PLANTA.sub("", nombre_norm).strip()
    return " ".join(sorted(palabras(n)))


def alias_de_grupo(nombre_crudo) -> list[str]:
    """Claves de alias que identifican a la empresa (p. ej. '(BASF)', '(IDESA)', '(TERNIUM)').
    Excluye alias que solo nombran una planta o división ('(PLANTA TEXMELUCAN)')."""
    if not isinstance(nombre_crudo, str):
        return []
    out = []
    for a in re.findall(r"\((.*?)\)", nombre_crudo):
        n = normalizar_nombre(re.sub(r"^\s*ANTES\s+", "", a, flags=re.I))
        if not n or DESIGNADOR_PLANTA.match(n):
            continue
        k = clave_empresa(n)
        if k and any(len(w) >= 4 for w in k.split()):
            out.append(k)
    return out


def _raiz() -> Path:
    for p in Path(__file__).resolve().parents:
        if (p / "data" / "00_raw").is_dir():
            return p
    raise FileNotFoundError("No encontré data/00_raw subiendo desde nombres.py")


ALIAS_CSV = _raiz() / "data" / "01_porcessed" / "cruce_ptar_denue" / "alias_empresas.csv"


@lru_cache(maxsize=1)
def _tabla_alias() -> tuple[tuple[str, str], ...]:
    """(nombre_inventario normalizado, nombre_alterno normalizado) de alias_empresas.csv.
    Se edita a mano: una fila por nombre alterno (sucesora, grupo, marca)."""
    if not ALIAS_CSV.exists():
        return ()
    t = pd.read_csv(ALIAS_CSV, dtype=str, encoding="utf-8-sig").fillna("")
    pares = ((normalizar_nombre(a), normalizar_nombre(b))
             for a, b in zip(t["nombre_inventario"], t["nombre_alterno"]))
    return tuple((a, b) for a, b in pares if a and b)


def alias_corporativos(nombre_crudo) -> list[str]:
    """Nombres alternos de alias_empresas.csv que aplican a este nombre del inventario.
    Aplica si 'nombre_inventario' aparece como frase completa en alguna de sus variantes:
    'JOHNSON CONTROLS (ANTES KEIPER DE MEXICO)' -> ['ADIENT']."""
    out = []
    for v in variantes_nombre(nombre_crudo):
        for clave, alterno in _tabla_alias():
            if f" {clave} " in f" {v} " and alterno not in out:
                out.append(alterno)
    return out


def es_generico(nombre_crudo) -> bool:
    """DENUE: 'TALLER TEXTIL SIN NOMBRE', 'ELABORACION DE QUESO'… (sin nombre propio)."""
    return isinstance(nombre_crudo, str) and bool(
        re.search(r"SIN\s+NO[MI]?BRE|^\s*$", sin_acentos(nombre_crudo).upper()))
