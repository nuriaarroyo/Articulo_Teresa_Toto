# scripts/denue — cruce del inventario de PTAR con el DENUE

Responde a la pregunta: **¿qué establecimiento del DENUE es el usuario de cada PTAR del inventario CONAGUA 2019?**

El inventario registra la planta (coordenadas, proceso, caudal) y el "NOMBRE DEL USUARIO" (la razón social del dueño), pero no su actividad SCIAN. Al emparejar a cada dueño con un establecimiento del DENUE se obtienen su clase SCIAN, su tamaño y su ubicación.

Depende de [`scripts/data_preprocessing/01_filtro_gepgrafico_scian.py`](../data_preprocessing/README.md), que tiene que correrse antes.

## Inventario

| Script | Qué hace en el proyecto | Entra (ubicación) | Sale (ubicación) |
|---|---|---|---|
| `01_ptar_en_cuenca.py` | Revisa cada PTAR: estado de sus coordenadas, si cae dentro de la cuenca y si su municipio coincide con el declarado. Le pega el sector asignado a mano en la revisión. **No descarta registros.** | `data/teresa_excel/6_INVENTARIO_PTARI_2019_-RIO_ALTO_ATOYAC.xlsx` (hoja `merge_usuarios_ptar`), `data/exctract_libro1/Revisión_PTAR_2019.csv`, capas de cuenca y municipios en `data/00_raw/cuenca_atoyac/capas_gpkg/` | `data/01_porcessed/ptar/ptar_inventario_2019.csv` |
| `01b_ptar_consolidar.py` | Deja solo las PTAR con coordenadas dentro de la cuenca (186) y aplica el registro manual de decisiones sobre los registros del mismo usuario: descarta duplicados, integra las plantas de un complejo en un registro sumando sus gastos y agrega salidas adicionales al cuerpo receptor. Trae del inventario `NO. DE PLANTAS` y `No. DE PLANTAS EN OPERACIÓN`. **Es la tabla de PTAR que usan 03, 04 y 06.** | `data/01_porcessed/ptar/ptar_inventario_2019.csv`, `data/01_porcessed/ptar/ptar_decisiones.csv` (manual), hoja `ptars` del inventario | `data/01_porcessed/ptar/ptar_cuenca_2019.csv` |
| `02_denue_maestro.py` | Une todas las descargas ya filtradas por cuenca, tanto las del estudio como las del padrón, en una sola tabla sin duplicados. | `data/01_porcessed/filtro_geografico/denue_*.csv` | `data/01_porcessed/denue_maestro_cuenca.csv`, `data/01_porcessed/denue_maestro_reporte.csv` |
| `03_cruce_ptar_denue.py` | Busca los candidatos a usuario de cada PTAR por nombre y por proximidad, y los clasifica. | `data/01_porcessed/ptar/ptar_cuenca_2019.csv`, `data/01_porcessed/denue_maestro_cuenca.csv` | `data/01_porcessed/cruce_ptar_denue/candidatos.csv`, `…/resumen_ptar.csv` |
| `04_mapas_tablas_cruce.py` | Genera los mapas del cruce, la tabla resultante (PTAR → usuario DENUE), el libro de revisión `revision_coincidencias.xlsx` y las tablas resumen. **No borra lo que ya se validó a mano**: conserva las columnas `validacion` y `comentario` al volver a correr. | `data/01_porcessed/ptar/ptar_cuenca_2019.csv`, `data/01_porcessed/cruce_ptar_denue/resumen_ptar.csv`, `…/candidatos.csv`, `…/revision_coincidencias.xlsx` (si existe), `data/01_porcessed/denue_maestro_cuenca.csv`, capas de cuenca y municipios | `data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv` (**tabla resultante**), `…/revision_coincidencias.xlsx`, `outputs/01_cruce_ptar_denue/mapa_*.html/.png`, `…/tablas/t1–t7.csv`, `…/resumen_cruce.md` |
| `04b_resultados_cruce.py` | **Sección 1 (por nombre)**: resultados limpios en `outputs/01_cruce_ptar_denue/seccion1_nombre/`. Una tabla por clase (`cruce_ALTA.csv`, `cruce_MEDIA.csv`, `cruce_BAJA.csv`) que une PTAR, establecimiento DENUE completo, evidencia de nombre, otra evidencia y estado de la auditoría; y `validacion_giro_scian.csv` + resumen (SCIAN del usuario contra giro CONAGUA y sector de la revisión). **Son de solo lectura**: la auditoría se edita en `revision_coincidencias.xlsx`. | `data/01_porcessed/ptar/ptar_cuenca_2019.csv`, `data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv`, `…/candidatos.csv`, `data/01_porcessed/denue_maestro_cuenca.csv` | `outputs/01_cruce_ptar_denue/seccion1_nombre/*.csv` |
| `03b_cruce_proximidad_giro.py` | **Sección 2 (proximidad + giro)** para las PTAR que no se emparejaron por nombre (SIN_USUARIO, RECHAZADO y SUGERIDO_POR_GRUPO). Postula hasta 3 establecimientos a ≤ 0.5 km con actividad compatible, ordenados por libres, grandes (≥ 51 personas) y cercanos, con nivel FUERTE / MEDIA / DEBIL. Agrega el establecimiento sugerido por el grupo. Se corre **después de 04** (usa la auditoría de la sección 1). `postulados_proximidad_giro.csv` es **editable** (`validacion`, `comentario`) y se conserva al volver a correr. | `data/01_porcessed/ptar/ptar_cuenca_2019.csv`, `data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv`, `data/01_porcessed/denue_maestro_cuenca.csv` | `outputs/01_cruce_ptar_denue/seccion2_proximidad_giro/postulados_proximidad_giro.csv`, `…/resumen_postulados.csv` |
| `giros.py` | Módulo compartido, no se corre solo. Tablas de compatibilidad de actividad: giro CONAGUA → sectores SCIAN y sector de la revisión manual → subsectores SCIAN. Lo usan 03, 03b y 04b. | — | — |
| `05_reporte_pdf.py` | Reporte PDF: resumen, método (normalización, similitud, distancias, reglas contra falsos positivos, cómo se exploró), mapas, y una sección por clase con mini EDA (pasteles de giro CONAGUA, sector de la revisión y subsector SCIAN; distancias) y la tabla de sus PTAR. Requiere `reportlab`. | salidas de 01–04 | `outputs/01_cruce_ptar_denue/reporte_cruce_ptar_denue.pdf`, `…/figuras_reporte/*.png` |
| `06_informe_validadas_pdf.py` | Mini informe EDA de las PTAR cuyo usuario pasó la auditoría (estado VALIDADO o CORREGIDO_A_MANO): industria (subsector SCIAN), distancia PTAR–usuario, territorio (mapa y municipios), tipo y nivel de tratamiento, y capacidad (gasto instalado contra operación), comparados con el total de PTAR de la cuenca. Con `--provisional` incluye también las coincidencias sin revisar. | `data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv`, `data/01_porcessed/ptar/ptar_cuenca_2019.csv` | `outputs/01_cruce_ptar_denue/informe_ptar_validadas.pdf` (o `…_PROVISIONAL.pdf`), `…/figuras_informe/*.png` |
| `nombres.py` | Módulo compartido, no se corre solo. Normaliza nombres: quita acentos, apóstrofos ("SON´S" → "SONS") y formas jurídicas, genera alias "ANTES…" o entre paréntesis, unifica sinónimos y abreviaturas, y calcula siglas. También lee los **nombres alternos** de `data/01_porcessed/cruce_ptar_denue/alias_empresas.csv` (`alias_corporativos`). | — | — |
| `pdf_utils.py`, `revision_excel.py` | Módulos compartidos, no se corren solos. `pdf_utils.py` tiene la fuente, la paleta, las tablas y el pie de página de los PDF (05 y 06). `revision_excel.py` genera y lee el libro de revisión (04). | — | — |
| `denue_sectors.py` | **Vacío.** | — | — |

## Decisiones y por qué

**Base de las PTAR.** Se usa la hoja `merge_usuarios_ptar`, porque es la única que tiene el nombre del usuario y las coordenadas en la misma fila.
- `PTAR_CAA_2019.csv` no trae el nombre y omite los 25 registros "Sin Dato".
- `Revisión_PTAR_2019.csv` usa el mismo `CONSECUTIVO`, pero llega solo al 194. De ella se toman las columnas `rev_*` (sector asignado a mano).

**Universo DENUE para el cruce.** Se usan los sectores SCIAN **completos** que corresponden al giro del propio inventario. Así el universo lo fija la clasificación oficial y no una hipótesis del estudio.

| Giro en el inventario | Sectores SCIAN |
|---|---|
| INDUSTRIAL | 31-33 |
| AGROPECUARIO, PECUARIO | 11 |
| MINERÍA | 21 |
| ALMACENAMIENTO DE PETRÓLEO Y GAS | 493 |

**Deduplicación del maestro.**
- La llave es el `ID` del DENUE. Si falta se usa `Clee`, y si también falta, nombre + SCIAN + coordenadas.
- Si un ID aparece en varias descargas, se comprueba que Clee, nombre, SCIAN y coordenadas sean iguales. Si no lo son, se conserva la descarga más reciente y la diferencia se anota en el reporte.
- Los establecimientos con ID distinto pero mismo nombre propio, misma clase SCIAN y a 50 m o menos **se marcan** en la columna `posible_duplicado_de`, **pero no se eliminan**: pueden ser dos unidades reales en el mismo predio.

**Cruce.** El requisito de nombre aumenta con la distancia. Ningún par se acepta automáticamente.

| Clase | Regla |
|---|---|
| ALTA | ≤ 1 km y el nombre corto está contenido en el largo (parcial ≥ 85) |
| MEDIA | ≤ 1 km y parcial ≥ 70; o ≤ 1 km y comparten una **marca** (palabra que aparece en 5 o menos nombres del DENUE); o 1–5 km, parcial ≥ 85 y completa ≥ 50 |
| BAJA | 5–15 km, parcial ≥ 85 y completa ≥ 75 (otra sucursal o coordenadas malas) |
| SOLO_NOMBRE | > 15 km o PTAR sin coordenadas: parcial y completa ≥ 90, y mismo municipio |
| SOLO_PROXIMIDAD | ≤ 0.2 km sin coincidencia de nombre. No cuenta como coincidencia; sirve para revisar a mano. |

Así se calculan los puntajes de nombre:
- Cada palabra pesa según su rareza (IDF) entre los ~31 000 nombres del DENUE. Compartir "LAMOSA" pesa mucho; compartir "TEXTIL" casi nada.
- **parcial**: qué porcentaje del nombre corto aparece en el largo.
- **completa**: qué porcentaje del nombre largo queda cubierto.
- Toda coincidencia por nombre tiene que compartir al menos una palabra poco común (que aparezca en 30 o menos nombres).

Ajustes para no perder coincidencias reales:
- Un calificativo geográfico (MEXICO, PUEBLA, TLAXCALA) que **no** coincide pesa la mitad. Así, "LUK MEXICO" y "LUK PUEBLA" no quedan por debajo del umbral solo por el lugar. Si coincide, cuenta completo.
- La regla de marca acepta palabras de 3 letras (LUK, DOW), pero solo a 200 m o menos.
- **Nombres alternos**: `alias_empresas.csv` guarda a mano la empresa sucesora, el grupo o la marca de un usuario del inventario (JOHNSON CONTROLS → ADIENT, CHICLE ADAMS → MONDELEZ). El cruce busca también esos nombres, y la columna `via_alias` marca los pares que salieron por esa vía. Columnas: `nombre_inventario` (frase que debe aparecer en el nombre del inventario), `nombre_alterno`, `relacion` (SUCESORA, GRUPO, MARCA), `comentario` (la evidencia) y `fecha`.

Tres reglas evitan falsos positivos que se encontraron al revisar a mano:
- Los establecimientos genéricos ("FUNDICION SIN NOMBRE") nunca coinciden por nombre.
- Las siglas sueltas solo llegan a MEDIA.
- El parecido aproximado entre palabras (SPINTEX~ESPINTEX) solo se acepta en palabras de 5 letras o más.

El archivo de candidatos incluye además columnas de evidencia para validar a mano: `mismo_municipio`, `giro_compatible` (giro CONAGUA contra sector SCIAN; casi siempre es verdadero porque INDUSTRIAL abarca 31-33), `sector_compatible` (sector de la revisión manual `rev_sector` contra subsector SCIAN de 3 dígitos; es más fino y, cuando existe, es el que cuenta en `evidencias`), `sim_direccion` (dirección del inventario contra calle, colonia y localidad del DENUE), `estrato` (personal ocupado) y `evidencias` (cuántas de esas coinciden).

Los parámetros (radios, umbrales, `DF_INFORMATIVA`, `DF_MARCA`) están al inicio de `03_cruce_ptar_denue.py`.

## Orden de ejecución

```bash
python scripts/data_preprocessing/01_filtro_gepgrafico_scian.py   # si cambió alguna descarga
python scripts/denue/01_ptar_en_cuenca.py
python scripts/denue/01b_ptar_consolidar.py   # aplica ptar_decisiones.csv
python scripts/denue/02_denue_maestro.py
python scripts/denue/03_cruce_ptar_denue.py
python scripts/denue/04_mapas_tablas_cruce.py
python scripts/denue/04b_resultados_cruce.py      # sección 1: resultados por nombre
python scripts/denue/03b_cruce_proximidad_giro.py  # sección 2: proximidad + giro (después de 04)
python scripts/denue/05_reporte_pdf.py
python scripts/denue/06_informe_validadas_pdf.py   # cuando haya PTAR auditadas
```

## Decisiones sobre registros del mismo usuario

El registro está en `data/01_porcessed/ptar/ptar_decisiones.csv`, con una fila por PTAR revisada. Se edita a mano y `01b_ptar_consolidar.py` lo aplica. Las PTAR que no aparecen en el archivo se mantienen tal cual.

| Columna | Contenido |
|---|---|
| `accion` | `MANTENER`, `DESCARTAR` (registro duplicado), `SUMAR_A_COMPLEJO` (planta del mismo complejo: se suman gastos y plantas) o `SALIDA_ADICIONAL` (misma planta con otro destino del agua: su receptor se agrega con " ; ") |
| `integrar_en` | El `CONSECUTIVO` que se queda, para todas las acciones menos `MANTENER` |
| `no_plantas_final` | Opcional. Fija el número de plantas del registro que se queda. |
| `comentario`, `fecha` | Por qué se tomó la decisión |

En `ptar_cuenca_2019.csv`, la columna `consecutivos_integrados` dice qué registros del inventario representa cada fila. Las columnas `decision` y `decision_comentario` copian lo que dice el registro. Las validaciones del libro de revisión que pertenecían a registros eliminados se guardan en `validacion_huerfanas.csv`.

## Validación manual

Toda la auditoría se hace en **un solo archivo**: el libro de Excel `data/01_porcessed/cruce_ptar_denue/revision_coincidencias.xlsx`. Lo genera `04` con el módulo `revision_excel.py`.

| Hoja | Contenido |
|---|---|
| `LEEME` | Instrucciones |
| `SOLO_NOMBRE`, `BAJA`, `MEDIA`, `ALTA`, `SIN_COINCIDENCIA` | Una fila por PTAR. Cada PTAR aparece en una sola hoja, según su clase. |
| `OTROS_CANDIDATOS` | Los demás candidatos de cada PTAR con sus datos DENUE completos. Es solo de consulta. |

En las hojas de clase, cada fila une cuatro bloques. El color del encabezado indica el bloque:

| Bloque | Color | Columnas |
|---|---|---|
| PTAR del inventario | Azul | `ptar_*`: nombre, usuario agrupado, municipio, localidad o dirección, giro, sector de la revisión, nivel y proceso, caudales, cuerpo receptor, coordenadas |
| Establecimiento DENUE candidato | Naranja | `denue_*`: ID, nombre, razón social, SCIAN, estrato, dirección completa, CP, teléfono, correo, web, coordenadas |
| Evidencia | Gris | `ev_*`: clase, alerta, distancia, puntajes, palabras en común, marca, municipio, giro compatible, dirección, otros candidatos |
| Auditoría | Amarillo | `validacion`, `denue_ID_correcto`, `comentario`. Son las únicas columnas que se leen al volver a correr. |

En `SIN_COINCIDENCIA`, si la PTAR tiene `ev_denue_sugerido_por_grupo`, las columnas `denue_*` muestran ese establecimiento sugerido.

1. Ordena o filtra por `prioridad_revision`:
   - 1 = alerta de grupo
   - 2 = SOLO_NOMBRE
   - 3 = BAJA
   - 4 = MEDIA
   - 5 = ALTA
   - 6 = sin coincidencia
2. Llena las columnas editables:
   - `validacion`: `SI` si el usuario propuesto es correcto, `NO` si no lo es. La celda tiene una lista desplegable.
   - `denue_ID_correcto`: el ID del DENUE correcto cuando el propuesto está mal o falta. Puedes tomarlo de la hoja `OTROS_CANDIDATOS`, de `ev_otros_candidatos`, de `ev_denue_sugerido_por_grupo` o buscarlo en `denue_maestro_cuenca.csv`. Este ID tiene prioridad sobre todo lo demás.
   - `comentario`: texto libre.
3. Guarda y **cierra** el libro. Luego vuelve a correr `04_mapas_tablas_cruce.py` y `05_reporte_pdf.py`. En `ptar_usuarios_denue.csv`, `estado_final` cambia a CORREGIDO_A_MANO, VALIDADO o RECHAZADO, y las columnas `final_*` muestran el usuario DENUE final.

Lo que llenes se conserva al volver a correr el cruce:
- `denue_ID_correcto` y `comentario` se conservan siempre.
- `validacion` solo se conserva si el candidato propuesto sigue siendo el mismo. Si cambió, el valor viejo se guarda en `validacion_huerfanas.csv`.

### Usuarios con varias PTAR

`01_ptar_en_cuenca.py` agrupa los registros del mismo usuario en la columna `id_usuario`. Dos registros quedan en el mismo grupo cuando se cumple alguna de estas condiciones:
- Su nombre normalizado coincide sin contar sufijos de planta ("… DE MÉXICO A/B/C", "PLANTA…", "DIVISIÓN…") y tratando CIA y COMPAÑÍA como iguales.
- Comparten un alias de empresa entre paréntesis, como "(BASF)" o "(IDESA)".

Cada grupo se clasifica en `tipo_usuario`:

| tipo_usuario | Significado |
|---|---|
| COMPLEJO | Todas sus plantas están a ≤ 1 km entre sí: un usuario con varias plantas en el mismo predio |
| MULTISEDE | Alguna planta está a más de 1 km |
| SIN_COORD | No hay coordenadas suficientes para saberlo |

`04` revisa la consistencia de cada grupo y marca alertas en `alerta_grupo`:

| Alerta | Qué significa | Qué hace el script |
|---|---|---|
| SUGERIDO_POR_GRUPO | Una PTAR sin coincidencia pertenece a un complejo donde otra planta sí tiene usuario DENUE | Le asigna ese usuario como sugerencia |
| SUGERIDO_POR_GRUPO_OTRA_SEDE | Igual que la anterior, pero el usuario viene de otra sede | Solo lo sugiere; no lo asigna |
| DENUE_COMPARTIDO_ENTRE_USUARIOS | Un mismo establecimiento DENUE quedó asignado a usuarios distintos del inventario (p. ej. Lamosa Revestimientos y Porcelanite Lamosa) | Solo lo marca |
| COMPLEJO_CON_USUARIOS_DENUE_DISTINTOS | Plantas del mismo complejo quedaron con establecimientos DENUE distintos | Solo lo marca |

## Salidas del paso 4 (`outputs/01_cruce_ptar_denue/`)

| Archivo | Contenido |
|---|---|
| `mapa_cruce_ptar_denue.html/.png` | Todas las PTAR por confianza (azul oscuro = ALTA, gris hueco = sin coincidencia) y una línea a su usuario DENUE (rombo naranja) |
| `mapa_cruce_zoom_puebla.html/.png` | Acercamiento a la zona metropolitana de Puebla |
| `mapa_por_validar.html/.png`, `mapa_por_validar_zoom_puebla.html/.png` | Solo MEDIA, BAJA y SOLO_NOMBRE, etiquetadas con el CONSECUTIVO. Las PTAR a ≤ 600 m comparten etiqueta. |
| `tablas/t1_clases.csv` | PTAR por clase de coincidencia |
| `tablas/t2_clase_por_giro.csv` | Clase × giro del inventario CONAGUA |
| `tablas/t3_clase_por_sector_revision.csv` | Clase × sector de la revisión manual |
| `tablas/t4_subsector_scian_usuarios.csv` | Subsector SCIAN de los usuarios identificados (ALTA + MEDIA) |
| `tablas/t5_clase_por_coordenadas.csv` | Clase × calidad de las coordenadas de la PTAR |
| `tablas/t6_ptar_sectores_estudio.csv` | PTAR cuyo usuario es de las actividades del estudio (alimentos, textil, …) |
| `tablas/t7_distancias.csv` | Distancia PTAR–usuario por clase |
| `resumen_cruce.md` | Resumen legible con las tablas principales |

Los `.html` son interactivos: se puede hacer zoom y, al pasar el cursor sobre una PTAR, se ve el usuario, el proceso, el SCIAN y la distancia.

## Problemas conocidos de los datos

Hay que tenerlos en cuenta al interpretar los resultados:
- **Coordenadas del inventario.** 25 PTAR no tienen coordenadas. Otras 3 tienen coordenadas absurdas, en Querétaro e Hidalgo: SKF, Kimberly Clark y PEMEX TAD. 34 caen en un municipio vecino al declarado.
- **Revisión manual incompleta.** Faltan los registros 195–219. Además, el registro 22 dice "No identificado" pero el inventario sí trae "RESINAS Y ALMIDONES INTERNACIONALES".
- **Descargas DENUE.** La de Tlaxcala (padrón) no incluye Tocatlán ni Xaltocan. `denue_puebla_agricultura_mineria` no trae minería y es un subconjunto de `_2`.
- **Sin coincidencia ≠ no está en el DENUE.** La empresa pudo cerrar o cambiar de razón social después de 2019, o estar registrada con su nombre comercial.
