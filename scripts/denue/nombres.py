"""
Normalización de nombres de empresas (razón social / nombre comercial).

Lo usan 02_denue_maestro.py (duplicados) y 03_cruce_ptar_denue.py (coincidencias).

  normalizar_nombre("CIA. INDUSTRIAL PAPELERA POBLANA, S.A. DE C.V.")
      -> "COMPANIA INDUSTRIAL PAPELERA POBLANA"
  variantes_nombre("SPINTEX, S.A. DE C.V. (ANTES KERAMICA, S.A. DE C.V.)")
      -> ["SPINTEX", "KERAMICA"]
  palabras("COMPANIA INDUSTRIAL PAPELERA POBLANA")
      -> ["INDUSTRIAS", "PAPELERA", "POBLANA"]      (sin vacías, con sinónimos unificados)
"""

import re
import unicodedata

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


def sin_acentos(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def normalizar_nombre(s) -> str:
    """Mayúsculas, sin acentos, sin forma jurídica ni puntuación."""
    if not isinstance(s, str) or not s.strip():
        return ""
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


def es_generico(nombre_crudo) -> bool:
    """DENUE: 'TALLER TEXTIL SIN NOMBRE', 'ELABORACION DE QUESO'… (sin nombre propio)."""
    return isinstance(nombre_crudo, str) and bool(
        re.search(r"SIN\s+NO[MI]?BRE|^\s*$", sin_acentos(nombre_crudo).upper()))
