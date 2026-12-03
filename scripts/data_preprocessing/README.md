# scripts/data_preprocessing

Preparación de los datos crudos: convierte el Excel de trabajo a CSV y recorta las descargas del DENUE a la cuenca del Alto Atoyac. Sus salidas alimentan a [`scripts/denue/`](../denue/README.md), donde se hace el cruce con las PTAR.

Todos los scripts encuentran la raíz del proyecto por sí solos (buscan `data/00_raw`), así que se pueden correr desde cualquier carpeta.

## Inventario

| Script | Qué hace en el proyecto | Entra (ubicación) | Sale (ubicación) |
|---|---|---|---|
| `00_excel_to_csv.py` | Exporta cada hoja de un Excel a su propio CSV. Si una hoja tiene filtro, guarda también la versión `(filtered)` y describe el filtro en `_filters.txt`. | `data/teresa_excel/Libro1.xlsx` (o el Excel que se le pase como argumento) | `data/exctract_libro1/*.csv`, `data/exctract_libro1/_filters.txt` |
| `01_filtro_gepgrafico_scian.py` | Filtra cada descarga del DENUE a la cuenca y, según el tipo de carpeta, por los SCIAN del estudio. Además revisa que las descargas estén completas. | `data/00_raw/denue_*/*.csv`, `data/00_raw/cuenca_atoyac/capas_gpkg/caaresa_cuenca_alto_atoyac_21_reg_a.gpkg`, `…/caaresa_division_municipal_20_mun_a.gpkg` | `data/01_porcessed/filtro_geografico/<carpeta>.csv`, `outputs/00_denue_geographic_filter/<carpeta>.html` (mapa), `…/verificacion_scian.csv`, `…/cobertura_municipios.csv` |
| `02_mapas_filtro_geo_y_scian.py` | **Vacío.** Los mapas los genera el 01. | — | — |
| `mapas_utils.py` | Módulo compartido, no se corre solo. Dibuja la base de los mapas (cuenca y municipios), la barra de escala y la flecha de norte, y guarda en HTML y PNG. También lo usa `scripts/denue/04_mapas_tablas_cruce.py`. | — | — |

## 01_filtro_gepgrafico_scian.py en detalle

El modo de filtro depende del nombre de la carpeta en `data/00_raw/`:

| Carpeta | Modo | Por qué |
|---|---|---|
| `denue_alimentos`, `denue_textil`, `denue_servivios_de_salud`, `denue_manejo_de_residuos`, `denue_agricultura_ganaderia` | **estudio**: cuenca y lista `CODIGOS_SCIAN` | Son las actividades con respaldo en la literatura para el análisis de contaminantes (hoja `Filtro_DENUE`). |
| `denue_puebla_*`, `denue_tlaxcala_*` | **padrón**: solo cuenca | Son los sectores SCIAN completos que corresponden al giro del inventario CONAGUA (31-33, 11, 21, 493). Sirven para identificar a los usuarios de las PTAR sin escoger actividades a mano. |

Cada CSV de salida agrega tres columnas:
- `archivo_denue`: el archivo de origen, que trae la fecha de descarga en el nombre.
- `carpeta_denue`: la carpeta de origen.
- `modo_filtro`: `estudio` o `padron`.

El maestro del DENUE ([scripts/denue/02_denue_maestro.py](../denue/02_denue_maestro.py)) usa estas columnas.

### Controles que imprime

1. **SCIAN del estudio.** Revisa que cada código de la lista aparezca en las descargas del estudio (`verificacion_scian.csv`).
2. **Cobertura municipal.** Para cada descarga, detecta los municipios de la cuenca sin registros. Marca `omision_probable = True` cuando otra descarga sí tiene esas mismas clases SCIAN en ese municipio; eso indica que probablemente no se marcó el municipio al descargar (`cobertura_municipios.csv`).
3. **Sectores de la carpeta.** En las carpetas padrón, avisa si el nombre promete un sector que no viene en los datos. Por ejemplo, una carpeta que dice "mineria" sin ningún SCIAN 21.

### Cómo agregar una descarga nueva

Se guarda en `data/00_raw/denue_<estado>_<sectores>/`, con el CSV de INEGI dentro, y se vuelve a correr el 01. Si el nombre empieza con `denue_puebla_` o `denue_tlaxcala_`, se trata como padrón. Para cambiar esa regla se edita `PREFIJOS_SOLO_CUENCA`.

## Orden de ejecución

```bash
python scripts/data_preprocessing/00_excel_to_csv.py data/teresa_excel/Libro1.xlsx -o data/exctract_libro1
python scripts/data_preprocessing/01_filtro_gepgrafico_scian.py
# continúa en scripts/denue/
```

Requiere `pandas`, `geopandas`, `pyogrio`, `plotly` y `openpyxl`. `kaleido` es opcional y solo hace falta para exportar los mapas a PNG.
