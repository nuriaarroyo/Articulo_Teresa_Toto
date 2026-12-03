"""
Paso 1 – Base de datos de pares PTAR–usuario DENUE.

Junta las PTAR con usuario DENUE aceptado y les pega TODAS las columnas del inventario de
PTAR (prefijo ptar_) y TODAS las del DENUE maestro (prefijo denue_), más columnas derivadas
para el análisis (SCIAN por nivel, tipo de tratamiento, uso de capacidad, distancia).

Qué cuenta como par aceptado (columna metodo_asignacion):
  S1 nombre              estado_final VALIDADO o CORREGIDO_A_MANO en la sección 1 (por nombre).
  S2 proximidad + giro   validacion = SI en postulados_proximidad_giro.csv (sección 2).
  S1 sugerido por grupo  estado_final SUGERIDO_POR_GRUPO… SOLO si el establecimiento sugerido ya
                         es el usuario aceptado de otra PTAR del mismo id_usuario (complejo):
                         se junta con un registro que ya existe, no se crea uno nuevo.
Si una PTAR entra por más de una vía, gana la primera de la lista anterior.
Después se excluyen los pares a más de DIST_MAX_KM (3 km, en comun.py) entre la PTAR y el
establecimiento: se guardan en data/02_analisis_pares/pares_excluidos_por_distancia.csv.

Entradas: data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv
          outputs/01_cruce_ptar_denue/seccion2_proximidad_giro/postulados_proximidad_giro.csv
          data/01_porcessed/ptar/ptar_cuenca_2019.csv
          data/01_porcessed/denue_maestro_cuenca.csv
Salidas : data/02_analisis_pares/base_pares_ptar_denue.csv (+ .xlsx)
          data/02_analisis_pares/universo_denue_por_scian.csv
          data/02_analisis_pares/diccionario_datos.csv
"""

#%%
import numpy as np
import pandas as pd

from comun import (BASE_CSV, CRUCE_S1, CRUCE_S2, DATOS, DIST_MAX_KM, MAESTRO_CSV, NIVELES,
                   PTAR_CSV, ROOT, UNIVERSO_CSV, clasificar_proceso, clasificar_receptor,
                   nombre_scian)

EXCLUIDOS_CSV = DATOS / "pares_excluidos_por_distancia.csv"

COL_SCIAN = "Código de la clase de actividad SCIAN"
COL_CLASE = "Nombre de clase de la actividad"
COL_ESTRATO = "Descripcion estrato personal ocupado"
GRANDES = ["51 a 100 personas", "101 a 250 personas", "251 y más personas"]

#%% Pares aceptados
s1 = pd.read_csv(CRUCE_S1, encoding="utf-8-sig", dtype=str)
s2 = pd.read_csv(CRUCE_S2, encoding="utf-8-sig", dtype=str)

p1 = s1[s1["estado_final"].isin(["VALIDADO", "CORREGIDO_A_MANO"]) & s1["final_denue_ID"].notna()]
p1 = p1.assign(metodo_asignacion="S1 nombre", clase_coincidencia=p1["mejor_clase"],
               comentario_asignacion=p1["comentario_revision"])
p1 = p1[["CONSECUTIVO", "final_denue_ID", "metodo_asignacion", "clase_coincidencia",
         "comentario_asignacion"]].rename(columns={"final_denue_ID": "denue_ID"})

si = s2["validacion"].fillna("").str.strip().str.upper().isin(["SI", "SÍ"])
p2 = s2[si].assign(metodo_asignacion="S2 proximidad + giro",
                   clase_coincidencia="PROX_GIRO_" + s2.loc[si, "nivel"].fillna(""),
                   comentario_asignacion=s2.loc[si, "comentario"])
p2 = p2[["CONSECUTIVO", "denue_ID", "metodo_asignacion", "clase_coincidencia",
         "comentario_asignacion"]]

aceptados = pd.concat([p1, p2]).drop_duplicates("CONSECUTIVO")
usuario_de = s1.set_index("CONSECUTIVO")["id_usuario"]
aceptados["id_usuario"] = aceptados["CONSECUTIVO"].map(usuario_de)
ids_por_usuario = aceptados.groupby("id_usuario")["denue_ID"].agg(set)

sug = s1[s1["estado_final"].fillna("").str.startswith("SUGERIDO")].copy()
sug["denue_ID"] = sug["final_denue_ID"].fillna(sug["denue_sugerido_por_grupo"])
ok = [r.denue_ID in ids_por_usuario.get(r.id_usuario, set()) for r in sug.itertuples()]
p3 = sug[ok].assign(metodo_asignacion="S1 sugerido por grupo",
                    clase_coincidencia=sug.loc[ok, "alerta_grupo"],
                    comentario_asignacion="Mismo usuario y mismo establecimiento DENUE que otra PTAR aceptada")
p3 = p3[["CONSECUTIVO", "denue_ID", "metodo_asignacion", "clase_coincidencia",
         "comentario_asignacion"]]
nuevos = sorted(set(p3["CONSECUTIVO"]) - set(aceptados["CONSECUTIVO"]), key=int)
print(f"Sugeridos por grupo: {len(sug)}; cumplen la regla: {len(p3)}; "
      f"agregan PTAR nueva: {len(nuevos)} ({', '.join(nuevos)}); el resto ya entró por S1/S2")

pares = pd.concat([p1, p2, p3]).drop_duplicates("CONSECUTIVO", keep="first")
print("Pares por método:", pares["metodo_asignacion"].value_counts().to_dict())

#%% Merge con PTAR y DENUE completos
ptar = pd.read_csv(PTAR_CSV, encoding="utf-8-sig", dtype=str)
maestro = pd.read_csv(MAESTRO_CSV, encoding="utf-8-sig", dtype=str)

b = (pares.merge(ptar.add_prefix("ptar_"), left_on="CONSECUTIVO",
                 right_on="ptar_CONSECUTIVO", how="left")
          .merge(maestro.add_prefix("denue_"), left_on="denue_ID", right_on="denue_ID",
                 how="left"))
faltan = b["ptar_usuario"].isna().sum() + b[f"denue_{COL_SCIAN}"].isna().sum()
assert faltan == 0, f"{faltan} pares sin PTAR o sin DENUE en el maestro"

#%% Columnas derivadas
nombres6 = (maestro.dropna(subset=[COL_SCIAN]).groupby(COL_SCIAN)[COL_CLASE].first()
            .str.strip().to_dict())
codigo = b[f"denue_{COL_SCIAN}"].str.strip()
for n in NIVELES:
    b[f"scian{n}"] = codigo.str[:n]
    b[f"scian{n}_nombre"] = b[f"scian{n}"].map(lambda c, n=n: nombre_scian(c, n, nombres6))

b["usuario"] = b["ptar_usuario"]
b["id_usuario"] = b["ptar_id_usuario"]
b["tipo_tratamiento"] = b["ptar_PROCESO DE TRATAMIENTO"].map(clasificar_proceso)
niv = b["ptar_NIVEL DE TRATAMIENTO"].fillna("NO ESPECIFICADO").str.strip().str.capitalize()
b["nivel_tratamiento"] = niv.where(niv.isin(["Primario", "Secundario", "Terciario"]),
                                   "No especificado")
b["q_instalado_ls"] = pd.to_numeric(b["ptar_GASTO INSTALADO (l/s)"], errors="coerce")
b["q_operacion_ls"] = pd.to_numeric(b["ptar_GASTO DE OPERACIÓN (l/s)"], errors="coerce")
b["uso_capacidad_pct"] = (100 * b["q_operacion_ls"] / b["q_instalado_ls"]).round(1)
b["bandera_capacidad"] = np.select(
    [b["uso_capacidad_pct"].isna(),
     np.isclose(b["q_operacion_ls"], b["q_instalado_ls"]),
     b["uso_capacidad_pct"] > 100],
    ["SIN_DATO", "OPERACION_IGUAL_A_INSTALADO", "OPERACION_MAYOR_A_INSTALADO"],
    "OK")
b["ptar_lat"] = pd.to_numeric(b["ptar_lat"], errors="coerce")
b["ptar_lon"] = pd.to_numeric(b["ptar_lon"], errors="coerce")
b["denue_lat"] = pd.to_numeric(b["denue_Latitud"], errors="coerce")
b["denue_lon"] = pd.to_numeric(b["denue_Longitud"], errors="coerce")
la1, lo1, la2, lo2 = map(np.radians, [b.ptar_lat, b.ptar_lon, b.denue_lat, b.denue_lon])
h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
b["dist_ptar_denue_km"] = (2 * 6371.0088 * np.arcsin(np.sqrt(h))).round(3)

# Filtro de distancia: un par a más de DIST_MAX_KM es otra sede o coordenadas malas
lejos = b[b["dist_ptar_denue_km"] > DIST_MAX_KM]
lejos[["CONSECUTIVO", "usuario", "denue_ID", "denue_Nombre de la Unidad Económica",
       "dist_ptar_denue_km", "metodo_asignacion", "comentario_asignacion"]].to_csv(
    EXCLUIDOS_CSV, index=False, encoding="utf-8-sig")
print(f"Excluidos por distancia > {DIST_MAX_KM:g} km: {len(lejos)} "
      f"({', '.join(lejos['CONSECUTIVO'].astype(str))}) -> {EXCLUIDOS_CSV.name}")
b = b[b["dist_ptar_denue_km"] <= DIST_MAX_KM].copy()

b["receptor_tipo"] = b["ptar_CUERPO RECEPTOR O REUSO"].map(clasificar_receptor)
b["descarga_a_cuerpo_de_agua"] = b["receptor_tipo"].isin(
    ["Río Atoyac", "Otro río", "Barranca / arroyo / canal"])
b["estrato"] = b[f"denue_{COL_ESTRATO}"]
b["establecimiento_grande"] = b["estrato"].isin(GRANDES)
b["municipio_ptar"] = b["ptar_mun_espacial"].fillna(b["ptar_MUNICIPIO"])
b["actividad_denue"] = b[f"denue_{COL_CLASE}"].str.strip()
b["actividad_inventario"] = b["ptar_rev_actividad_especifica"].fillna(b["ptar_rev_tipo_industria"])
b["n_ptar_del_usuario_en_base"] = b.groupby("id_usuario")["CONSECUTIVO"].transform("count")
b["denue_compartido_por_n_ptar"] = b.groupby("denue_ID")["CONSECUTIVO"].transform("count")

b["CONSECUTIVO"] = b["CONSECUTIVO"].astype(int)
b = b.drop(columns=["ptar_CONSECUTIVO"]).sort_values("CONSECUTIVO")
derivadas = ["CONSECUTIVO", "denue_ID", "usuario", "id_usuario", "metodo_asignacion",
             "clase_coincidencia", "comentario_asignacion",
             *[c for n in NIVELES for c in (f"scian{n}", f"scian{n}_nombre")],
             "actividad_denue", "actividad_inventario", "tipo_tratamiento", "nivel_tratamiento",
             "q_instalado_ls", "q_operacion_ls", "uso_capacidad_pct", "bandera_capacidad",
             "dist_ptar_denue_km", "receptor_tipo", "descarga_a_cuerpo_de_agua", "estrato", "establecimiento_grande", "municipio_ptar",
             "ptar_lat", "ptar_lon", "denue_lat", "denue_lon", "n_ptar_del_usuario_en_base",
             "denue_compartido_por_n_ptar"]
b = b[derivadas + [c for c in b.columns if c not in derivadas]]

#%% Universo DENUE (denominador de "% de la industria")
m = maestro.dropna(subset=[COL_SCIAN]).copy()
m["grande"] = m[COL_ESTRATO].isin(GRANDES)
filas = []
for n in NIVELES:
    pref = m[COL_SCIAN].str[:n]
    g = m.groupby(pref).agg(n_denue=("ID", "nunique"), n_denue_grandes=("grande", "sum"))
    for cod, r in g.iterrows():
        filas.append({"nivel": n, "codigo": cod, "n_denue_cuenca": int(r.n_denue),
                      "n_denue_cuenca_51mas": int(r.n_denue_grandes)})
universo = pd.DataFrame(filas)

#%% Guardar
DATOS.mkdir(parents=True, exist_ok=True)
b.to_csv(BASE_CSV, index=False, encoding="utf-8-sig")
b.to_excel(BASE_CSV.with_suffix(".xlsx"), index=False)
universo.to_csv(UNIVERSO_CSV, index=False, encoding="utf-8-sig")

DESCR = {
    "CONSECUTIVO": "Identificador de la PTAR en el inventario CONAGUA 2019",
    "denue_ID": "ID del establecimiento DENUE asignado como usuario",
    "usuario": "Nombre del usuario en el inventario CONAGUA",
    "id_usuario": "Agrupador de registros del mismo usuario (01_ptar_en_cuenca.py)",
    "metodo_asignacion": "Cómo se aceptó el par: S1 nombre / S2 proximidad + giro / S1 sugerido por grupo",
    "clase_coincidencia": "Clase de la coincidencia (ALTA, MEDIA, BAJA…; PROX_GIRO_<nivel>; alerta de grupo)",
    "comentario_asignacion": "Comentario de la revisión manual",
    "actividad_denue": "Nombre de la clase SCIAN del establecimiento DENUE",
    "actividad_inventario": "Actividad específica / tipo de industria de la revisión manual del inventario",
    "tipo_tratamiento": "PROCESO DE TRATAMIENTO agrupado (Biológico, Fisicoquímico, Combinado, Físico/primario, Otro, No especificado)",
    "nivel_tratamiento": "NIVEL DE TRATAMIENTO normalizado",
    "q_instalado_ls": "Gasto instalado (l/s)",
    "q_operacion_ls": "Gasto de operación (l/s)",
    "uso_capacidad_pct": "100 × gasto de operación / gasto instalado",
    "bandera_capacidad": "OK; OPERACION_IGUAL_A_INSTALADO (probable copia del dato); OPERACION_MAYOR_A_INSTALADO (error); SIN_DATO",
    "dist_ptar_denue_km": "Distancia en línea recta entre la PTAR y el establecimiento DENUE (km)",
    "receptor_tipo": "CUERPO RECEPTOR O REUSO agrupado (Río Atoyac, otro río, barranca/arroyo/canal, infiltración/suelo, reúso, no especificado)",
    "descarga_a_cuerpo_de_agua": "Verdadero si descarga a un río, barranca, arroyo o canal",
    "estrato": "Personal ocupado del establecimiento DENUE",
    "establecimiento_grande": "Verdadero si el estrato es de 51 personas o más",
    "municipio_ptar": "Municipio donde cae la PTAR (espacial; si falta, el declarado)",
    "ptar_lat": "Latitud de la PTAR", "ptar_lon": "Longitud de la PTAR",
    "denue_lat": "Latitud del establecimiento DENUE", "denue_lon": "Longitud del establecimiento DENUE",
    "n_ptar_del_usuario_en_base": "Cuántas PTAR del mismo usuario hay en la base",
    "denue_compartido_por_n_ptar": "Cuántas PTAR de la base apuntan al mismo establecimiento DENUE",
}
for n in NIVELES:
    DESCR[f"scian{n}"] = f"Código SCIAN a {n} dígitos"
    DESCR[f"scian{n}_nombre"] = f"Nombre del código SCIAN a {n} dígitos" + (
        " (no hay catálogo local: se nombra por sus clases presentes)" if n == 5 else "")
dic = pd.DataFrame({"columna": b.columns})
dic["origen"] = np.where(dic.columna.str.startswith("ptar_") & ~dic.columna.isin(DESCR),
                         "Inventario CONAGUA 2019 (ptar_cuenca_2019.csv)",
                         np.where(dic.columna.str.startswith("denue_") & ~dic.columna.isin(DESCR),
                                  "DENUE maestro de la cuenca (denue_maestro_cuenca.csv)",
                                  "Derivada / cruce"))
dic["descripcion"] = dic.columna.map(DESCR).fillna("Columna original de la fuente")
dic.to_csv(DATOS / "diccionario_datos.csv", index=False, encoding="utf-8-sig")

print(f"\nBase de pares: {len(b)} PTAR | {b.id_usuario.nunique()} usuarios | "
      f"{b.denue_ID.nunique()} establecimientos DENUE | {b.shape[1]} columnas")
print(f"  -> {BASE_CSV.relative_to(ROOT)} (+ .xlsx)")
print(f"  -> {UNIVERSO_CSV.relative_to(ROOT)}")
print(f"  -> {(DATOS / 'diccionario_datos.csv').relative_to(ROOT)}")
