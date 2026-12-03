# scripts/analisis_pares — panorama del tratamiento por industria

Responde a la pregunta: **para las PTAR con usuario DENUE aceptado, ¿qué industrias son, cómo tratan su agua (tipo, nivel, capacidad), qué parte de su industria representan, qué tan lejos está la PTAR del establecimiento y si se concentran en alguna parte de la cuenca?**

El análisis va de la clase SCIAN completa (6 dígitos) al sector (2 dígitos). Depende de los resultados de [`scripts/denue/`](../denue/README.md): la auditoría de la sección 1 y la validación de la sección 2.

## Orden de ejecución

```bash
python scripts/analisis_pares/01_base_pares.py     # base de datos de pares
python scripts/analisis_pares/02_tablas_scian.py   # tablas por nivel SCIAN y concentración
python scripts/analisis_pares/03_mapas.py          # mapas (PNG)
python scripts/analisis_pares/04_graficas.py       # pasteles, heatmaps, barras (PNG)
python scripts/analisis_pares/05_eda_nivel_optimo.py  # elige el nivel SCIAN y hace el EDA a fondo (~3 min)
python scripts/analisis_pares/06_informe_latex.py  # .tex + PDF (latexmk o pdflatex)
```

Si cambia alguna validación (en `revision_coincidencias.xlsx` → `04_mapas_tablas_cruce.py`, o en `postulados_proximidad_giro.csv`), vuelve a correr los seis. Los números del texto del informe se recalculan solos.

## Inventario

| Script | Qué hace | Entra | Sale |
|---|---|---|---|
| `comun.py` | Módulo compartido, no se corre solo. Rutas, nombres SCIAN (rama, subsector, sector), clasificación del proceso de tratamiento, paleta fija y utilidades de mapas (cuenca CONAGUA, municipios, ríos de orden ≥ 4). | — | — |
| `01_base_pares.py` | Junta los pares aceptados y les pega **todas** las columnas del inventario (`ptar_*`) y del DENUE maestro (`denue_*`), más columnas derivadas: SCIAN a 6/5/4/3/2 dígitos con nombre, tipo y nivel de tratamiento, gastos, uso de capacidad con bandera, distancia PTAR–establecimiento, estrato y municipio. | `data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv`, `outputs/01_cruce_ptar_denue/seccion2_proximidad_giro/postulados_proximidad_giro.csv`, `data/01_porcessed/ptar/ptar_cuenca_2019.csv`, `data/01_porcessed/denue_maestro_cuenca.csv` | `data/02_analisis_pares/base_pares_ptar_denue.csv` (+ `.xlsx`), `…/universo_denue_por_scian.csv`, `…/diccionario_datos.csv` |
| `02_tablas_scian.py` | Una tabla resumen por nivel SCIAN. Cruces SCIAN × tipo y SCIAN × nivel. Concentración espacial de las clases de 6 dígitos con 3+ PTAR. Fichas por clase y resumen general. | base de pares, universo, DENUE maestro | `outputs/02_analisis_pares/tablas/*.csv` |
| `03_mapas.py` | Mapas `m01`–`m09`: pares en toda la cuenca y dos acercamientos, subsector, un mapa por sector, tipo y nivel de tratamiento (general, por sector y por subsector), capacidad, distancia y concentración por clase. | base de pares, tablas, capas de `data/00_raw/cuenca_atoyac/capas_gpkg/` | `outputs/02_analisis_pares/figuras/m*.png`, `tablas/codigo_color_subsector.csv` |
| `04_graficas.py` | Gráficas `g01`–`g15`: códigos de color, pasteles (sector, subsector, rama, clase), heatmaps (subsector, rama y clase × tipo; subsector × nivel; tipo × nivel; subsector × municipio), % de la industria, distancias, capacidad y gasto por tipo. | base de pares, tablas | `outputs/02_analisis_pares/figuras/g*.png` |
| `05_eda_nivel_optimo.py` | Elige el nivel SCIAN que mejor describe el tratamiento y hace un EDA a fondo en ese nivel. Para elegirlo usa tres medidas sobre el tipo, el nivel y el cuerpo receptor: el U corregido por azar (999 permutaciones), el acierto al predecir cada PTAR con su grupo (dejando esa PTAR fuera) y la cobertura (% de PTAR en grupos de 3 o más). Después explora el receptor, el tamaño, el gasto y la distancia al Atoyac; calcula la V de Cramér entre todas las variables, con p por permutación; y hace un perfil de una página por cada grupo con 3 o más PTAR. | base de pares, capas de la cuenca | `tablas/eda_*.csv`, `figuras/e*.png` |
| `06_informe_latex.py` | Escribe el informe en LaTeX (texto con números calculados, tablas `longtable` generadas desde los CSV y figuras con `\graphicspath{../figuras/}`) y lo compila. Con `--sin-compilar` solo escribe el `.tex`. | todo lo anterior | `outputs/02_analisis_pares/informe/informe_tratamiento_industria.tex` / `.pdf`, `…/tablas_tex/*.tex` |

## Decisiones

**Qué par entra a la base** (`metodo_asignacion`):

| Método | Regla |
|---|---|
| S1 nombre | `estado_final` VALIDADO o CORREGIDO_A_MANO en la sección 1 |
| S2 proximidad + giro | `validacion` = SI (sin importar mayúsculas ni espacios) en `postulados_proximidad_giro.csv`. Lo que no dice SI cuenta como NO. |
| S1 sugerido por grupo | `estado_final` SUGERIDO_POR_GRUPO…, **solo** si el establecimiento sugerido ya es el usuario aceptado de otra PTAR del mismo `id_usuario` (complejo). Se junta con un registro existente; no se crea uno nuevo. |

Si una PTAR entra por más de una vía, gana la primera de la tabla.

**Distancia máxima.** Se excluyen los pares a más de 3 km entre la PTAR y su establecimiento: a esa distancia se trata de otra sede o de coordenadas malas. El límite es `DIST_MAX_KM` en `comun.py`. Los pares excluidos (7 al 2026-12-03) se guardan en `data/02_analisis_pares/pares_excluidos_por_distancia.csv`.

**Cuerpo receptor.** El texto libre `CUERPO RECEPTOR O REUSO` (58 variantes) se agrupa con `comun.clasificar_receptor` en: Río Atoyac, otro río, barranca/arroyo/canal, infiltración/suelo, reúso y no especificado. Si el texto menciona un cuerpo de agua y también reúso, cuenta como cuerpo de agua, porque ahí es donde descarga.

**Nivel SCIAN óptimo.** Es el de mayor U corregido promedio entre los niveles donde al menos 80 % de las PTAR quedan en grupos de 3 o más. Con los datos actuales sale el subsector (3 dígitos). A 6 dígitos el U corregido es más alto, pero solo ~38 % de las PTAR caen en clases con 3 o más plantas.

**Tipo de tratamiento.** El texto libre `PROCESO DE TRATAMIENTO` se agrupa por palabras clave en Biológico, Fisicoquímico, Combinado (biológico + otro, o "dual"), Físico / primario, Otro y No especificado. La regla está en `comun.clasificar_proceso`: es la de `scripts/denue/06_informe_validadas_pdf.py` más biodiscos y biofiltros.

**Dominante.** Es la categoría más frecuente entre las PTAR del grupo con dato especificado. Los empates se muestran como "A / B".

**Uso de capacidad.** Se calcula como `100 × operación / instalado`. La columna `bandera_capacidad` marca `OPERACION_IGUAL_A_INSTALADO` (85 de 119 PTAR: probable copia del dato) y `OPERACION_MAYOR_A_INSTALADO` (error de captura).

**% de la industria.** Es el número de establecimientos con PTAR entre los establecimientos DENUE del mismo código en la cuenca. Se calcula de dos formas: contra todos los establecimientos y contra los de 51 o más personas.

**Concentración** (solo para las clases de 6 dígitos con 3+ PTAR):
- Se compara la distancia estándar de las PTAR alrededor de su centro medio con la de todos los establecimientos DENUE de esa clase dentro de la cuenca (silueta CONAGUA).
- La razón se lee así: < 0.5, concentrada; 0.5–1, parecida a su industria; > 1, más dispersa.

**Códigos de color.**
- **Industria:** forma = sector (círculo 31, cuadrado 32, triángulo 33) y color = subsector dentro de su sector. Así no se usan más de 8 colores.
- **Tipo y nivel de tratamiento:** cada uno tiene su color fijo, y "No especificado" siempre es gris.
- **Heatmaps:** escala secuencial azul.
