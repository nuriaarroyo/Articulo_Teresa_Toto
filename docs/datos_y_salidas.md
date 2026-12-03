# Catálogo de datos y salidas

Qué es cada archivo de `data/` y `outputs/`, quién lo genera y si se edita a mano. Para el detalle de columnas y reglas, ve el README de la etapa correspondiente.

**Leyenda:**
- ✍️ = se edita a mano; los scripts lo conservan al volver a correr.
- 🔒 = fuente original; no se modifica.
- ⚙️ = generado por un script; se sobrescribe.

Todos los CSV están en UTF-8 con BOM (`utf-8-sig`), para que Excel muestre bien los acentos.

## data/00_raw: fuentes originales 🔒

| Carpeta | Contenido |
|---|---|
| `cuenca_atoyac/capas_gpkg/` | Capas CONAGUA/CAARESA en GeoPackage: silueta de la cuenca (`caaresa_cuenca_alto_atoyac_21_reg_a`), municipios (`…division_municipal_20_mun_a`) y red hidrográfica (`…red_hidro_digital_06_reg_l`). Son las que usan los scripts. |
| `cuenca_atoyac/capas_geojson/` | Las mismas capas en GeoJSON |
| `cuenca_atoyac/metadatos_txt/` | Metadatos de las capas |
| `cuenca_atoyac/tablas_csv_xlsx/` | Tablas de atributos de las capas |
| `denue_alimentos/`, `denue_textil/`, `denue_servivios_de_salud/`, `denue_manejo_de_residuos/`, `denue_agricultura_ganaderia/` | Descargas DENUE del **estudio**: actividades con respaldo en la literatura, filtradas por la lista SCIAN del estudio (descarga del 05/11/2026) |
| `denue_puebla_*`, `denue_tlaxcala_*` | Descargas DENUE del **padrón**: sectores SCIAN completos (31–33, 11, 21, 493) por estado (descarga del 20/11/2026) |

Cada descarga DENUE trae el CSV de INEGI y el shapefile (`.shp/.dbf/.shx/.prj/.qix/.fix`).

## data/teresa_excel: libros de trabajo originales 🔒

| Archivo | Contenido |
|---|---|
| `6_INVENTARIO_PTARI_2019_-RIO_ALTO_ATOYAC.xlsx` | Inventario CONAGUA 2019 de PTAR industriales. La hoja `merge_usuarios_ptar` es la base del cruce. |
| `Libro1.xlsx` | Libro de revisión del proyecto: literatura, actividades contaminantes, revisión manual de las PTAR (`Revisión_PTAR_2019`) y filtro SCIAN |
| `puebla_actividades_economicas.xlsx`, `tlaxcala_actividades_economicas.xlsx` | Catálogos de actividades económicas por estado |

## data/exctract_libro1 y data/ptar_teresa: hojas exportadas ⚙️

Las genera `scripts/data_preprocessing/00_excel_to_csv.py`, una por hoja. Las versiones `(filtered)` respetan el filtro que tenía la hoja, y `_filters.txt` describe ese filtro. De aquí, `Revisión_PTAR_2019.csv` aporta las columnas `rev_*` (sector asignado a mano).

## data/01_porcessed: datos intermedios

### filtro_geografico/ ⚙️
Lo genera `data_preprocessing/01_filtro_gepgrafico_scian.py`. Es cada descarga DENUE recortada a la cuenca, con las columnas `archivo_denue`, `carpeta_denue` y `modo_filtro` (`estudio` / `padron`).

### Maestro DENUE ⚙️
| Archivo | Script | Contenido |
|---|---|---|
| `denue_maestro_cuenca.csv` | `denue/02_denue_maestro.py` | **30 962 establecimientos** únicos de la cuenca: todas las descargas juntas, deduplicadas por ID. La columna `posible_duplicado_de` marca posibles repetidos sin eliminarlos. |
| `denue_maestro_reporte.csv` | `denue/02_denue_maestro.py` | Conteos por descarga y conflictos encontrados al deduplicar |

### ptar/
| Archivo | Tipo | Contenido |
|---|---|---|
| `ptar_inventario_2019.csv` | ⚙️ `denue/01_ptar_en_cuenca.py` | Todo el inventario, con el estado de las coordenadas, si cae en la cuenca, el municipio espacial y la agrupación por usuario (`id_usuario`, `tipo_usuario`) |
| `ptar_decisiones.csv` | ✍️ | Una fila por PTAR repetida o de complejo: `accion` (MANTENER / DESCARTAR / SUMAR_A_COMPLEJO / SALIDA_ADICIONAL), `integrar_en`, `no_plantas_final`, `comentario`, `fecha` |
| `ptar_cuenca_2019.csv` | ⚙️ `denue/01b_ptar_consolidar.py` | **181 PTAR** en la cuenca, después de aplicar las decisiones. Es la tabla de PTAR que usa el resto del proyecto. |

### cruce_ptar_denue/
| Archivo | Tipo | Contenido |
|---|---|---|
| `alias_empresas.csv` | ✍️ | Nombres alternos de empresas: sucesora, grupo o marca. Por ejemplo, JOHNSON CONTROLS → ADIENT. |
| `candidatos.csv` | ⚙️ `03` | Todos los candidatos DENUE de cada PTAR, con puntajes y evidencias |
| `resumen_ptar.csv` | ⚙️ `03` | Mejor candidato por PTAR y su clase |
| `revision_coincidencias.xlsx` | ✍️ / ⚙️ `04` | **Libro de auditoría de la sección 1.** Solo se leen las columnas amarillas: `validacion`, `denue_ID_correcto` y `comentario`. |
| `ptar_usuarios_denue.csv` | ⚙️ `04` | **Tabla resultante del cruce:** una fila por PTAR, con `estado_final` (VALIDADO, CORREGIDO_A_MANO, RECHAZADO, SUGERIDO_POR_GRUPO, SIN_USUARIO) y el usuario DENUE final (`final_*`) |
| `validacion_huerfanas.csv` | ⚙️ `04` | Validaciones cuyo candidato cambió al volver a correr el cruce, o que pertenecían a registros eliminados |
| `*_respaldo_2026-11-26*`, `respaldo_revision_manual_2026-11-26/` | 🔒 | Respaldos de la auditoría manual. No los lee ningún script. |

## data/02_analisis_pares: base final ⚙️

Los genera `analisis_pares/01_base_pares.py`.

| Archivo | Contenido |
|---|---|
| `base_pares_ptar_denue.csv` / `.xlsx` | **Base de análisis: 112 PTAR × 119 columnas.** Une los pares aceptados con todas las columnas del inventario (`ptar_*`) y del DENUE (`denue_*`), más columnas derivadas: SCIAN de 6 a 2 dígitos con nombre, tipo y nivel de tratamiento, gastos en l/s, uso de capacidad con bandera, distancia PTAR–establecimiento, tipo de receptor, estrato y municipio. |
| `diccionario_datos.csv` | Origen y descripción de cada columna de la base |
| `pares_excluidos_por_distancia.csv` | Los 7 pares a más de 3 km, con su distancia |
| `universo_denue_por_scian.csv` | Establecimientos DENUE en la cuenca por código SCIAN de cada nivel, todos y de 51 o más personas. Es el denominador del "% de la industria". |

## outputs/00_denue_geographic_filter ⚙️

| Archivo | Contenido |
|---|---|
| `<carpeta>.html` / `.png` | Mapa de cada descarga DENUE recortada a la cuenca |
| `verificacion_scian.csv` | Revisa que cada SCIAN del estudio aparezca en las descargas |
| `cobertura_municipios.csv` | Municipios sin registros en cada descarga; `omision_probable` marca los que probablemente se omitieron al descargar |

## outputs/01_cruce_ptar_denue ⚙️

| Archivo / carpeta | Script | Contenido |
|---|---|---|
| `mapa_cruce_ptar_denue.*`, `mapa_cruce_zoom_puebla.*` | `04` | PTAR por clase de coincidencia, con una línea a su usuario DENUE |
| `mapa_por_validar*.*` | `04` | Solo las coincidencias MEDIA, BAJA y SOLO_NOMBRE, etiquetadas para revisarlas |
| `resumen_cruce.md` | `04` | Resumen legible del cruce |
| `seccion1_nombre/cruce_{ALTA,MEDIA,BAJA}.csv` | `04b` | Resultados de la sección 1 por clase: PTAR, establecimiento completo, evidencia y estado de la auditoría (solo lectura) |
| `seccion1_nombre/validacion_giro_scian*.csv` | `04b` | SCIAN del usuario comparado con el giro CONAGUA y con el sector de la revisión |
| `seccion2_proximidad_giro/postulados_proximidad_giro.csv` | ✍️ / ⚙️ `03b` | **Validación de la sección 2:** hasta 3 postulados por PTAR a 0.5 km o menos, con giro compatible. Solo cuenta `SI` en `validacion`. |
| `seccion2_proximidad_giro/resumen_postulados.csv` | `03b` | Conteos por nivel de postulación |
| `seccion2_proximidad_giro/tablas/t1–t8.csv` | `04` | Tablas resumen: clases, clase por giro, por sector, subsector SCIAN, coordenadas, sectores del estudio, distancias y usuarios con varias PTAR |
| `reporte_cruce_ptar_denue.pdf` (+ `figuras_reporte/`) | `05` | Reporte del método y los resultados del cruce |
| `informe_ptar_validadas.pdf` (+ `figuras_informe/`) | `06` | Mini EDA de las PTAR con usuario validado |

## outputs/02_analisis_pares ⚙️

### tablas/
| Archivo | Script | Contenido |
|---|---|---|
| `resumen_scian{6,5,4,3,2}.csv` | `02` | Por código SCIAN: PTAR, usuarios, establecimientos, actividades, tipo y nivel dominantes, gasto, uso de capacidad, distancia, % de la industria (todos y 51 o más personas) |
| `cruce_tratamiento_scian{6,4,3,2}.csv`, `cruce_nivel_scian{…}.csv` | `02` | Tablas de contingencia SCIAN × tipo y SCIAN × nivel |
| `concentracion_clase6.csv` | `02` | Para las clases de 6 dígitos con 3 o más PTAR: distancia estándar de las PTAR comparada con la de su industria, vecino más cercano, municipio principal y lectura |
| `pares_por_clase6.csv`, `resumen_general.csv` | `02` | Fichas por clase y cifras generales |
| `codigo_color_subsector.csv` | `03` | Código de color y forma de cada subsector, para usarlo fuera del informe |
| `eda_nivel_optimo.csv` / `.json`, `eda_nivel_optimo_promedios.csv` | `05` | U corregido, p por permutación, acierto dejando una fuera y cobertura por nivel SCIAN; nivel elegido |
| `eda_variables_ptar.csv` | `05` | Variables del EDA por PTAR: grupo, tipo, nivel, receptor, tamaño, terciles de gasto, distancia al río mayor y al Atoyac |
| `eda_asociaciones.csv` | `05` | V de Cramér corregida por sesgo entre todas las variables, con p por permutación |
| `eda_perfiles_grupo.csv`, `eda_variacion_dentro_grupo.csv` | `05` | Perfil de cada grupo con 3 o más PTAR y qué tan homogéneo es por dentro |

### figuras/
Todas son PNG a 200 dpi.

| Prefijo | Script | Contenido |
|---|---|---|
| `m01*` | `03` | Pares PTAR–establecimiento: toda la cuenca y dos acercamientos |
| `m02*` | `03` | Industria: subsector y un mapa por sector |
| `m03`–`m06b` | `03` | Tipo y nivel de tratamiento: general, por sector y por subsector |
| `m07`–`m09` | `03` | Uso de capacidad, distancia PTAR–establecimiento y concentración por clase |
| `g01` | `04` | Código de color de la industria |
| `g02`–`g06` | `04` | Pasteles por sector, subsector, rama y clase |
| `g07`–`g11` | `04` | Heatmaps: SCIAN × tipo, SCIAN × nivel, tipo × nivel, subsector × municipio |
| `g12`–`g15` | `04` | % de la industria, distancias, capacidad y gasto por tipo |
| `g16`–`g22` | `04` | Barras del resumen del informe |
| `e01`–`e09` | `05` | EDA: elección del nivel, asociaciones y cruces con receptor, tamaño, gasto y distancia al Atoyac |
| `e10_perfil_<código>` | `05` | Perfil de una página de cada subsector con 3 o más PTAR |

### informe/
| Archivo | Contenido |
|---|---|
| `informe_tratamiento_industria.pdf` | **Informe final** (69 páginas) |
| `informe_tratamiento_industria.tex` | Fuente LaTeX, generada por `06`. Busca las imágenes con `\graphicspath{{../figuras/}}`. |
| `tablas_tex/*.tex` | Tablas `longtable` generadas desde los CSV |

Los auxiliares de LaTeX (`.aux`, `.log`, `.toc`, …) no se versionan.
