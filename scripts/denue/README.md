# scripts/denue — cruce del inventario de PTAR con el DENUE

Responde a la pregunta: **¿qué establecimiento del DENUE es el usuario de cada PTAR del inventario CONAGUA 2019?**

El inventario registra la planta (coordenadas, proceso, caudal) y el "NOMBRE DEL USUARIO" (la razón social del dueño), pero no su actividad SCIAN. Al emparejar a cada dueño con un establecimiento del DENUE se obtienen su clase SCIAN, su tamaño y su ubicación.

Depende de [`scripts/data_preprocessing/01_filtro_gepgrafico_scian.py`](../data_preprocessing/README.md), que tiene que correrse antes.

## Inventario

| Script | Qué hace en el proyecto | Entra (ubicación) | Sale (ubicación) |
|---|---|---|---|
| `01_ptar_en_cuenca.py` | Revisa cada PTAR: estado de sus coordenadas, si cae dentro de la cuenca y si su municipio coincide con el declarado. Le pega el sector asignado a mano en la revisión. **No descarta registros.** | `data/teresa_excel/6_INVENTARIO_PTARI_2019_-RIO_ALTO_ATOYAC.xlsx` (hoja `merge_usuarios_ptar`), `data/exctract_libro1/Revisión_PTAR_2019.csv`, capas de cuenca y municipios en `data/00_raw/cuenca_atoyac/capas_gpkg/` | `data/01_porcessed/ptar/ptar_inventario_2019.csv` |
| `02_denue_maestro.py` | Une todas las descargas ya filtradas por cuenca, tanto las del estudio como las del padrón, en una sola tabla sin duplicados. | `data/01_porcessed/filtro_geografico/denue_*.csv` | `data/01_porcessed/denue_maestro_cuenca.csv`, `data/01_porcessed/denue_maestro_reporte.csv` |
| `03_cruce_ptar_denue.py` | Busca los candidatos a usuario de cada PTAR por nombre y por proximidad, y los clasifica. | `data/01_porcessed/ptar/ptar_inventario_2019.csv`, `data/01_porcessed/denue_maestro_cuenca.csv` | `data/01_porcessed/cruce_ptar_denue/candidatos.csv`, `…/resumen_ptar.csv` |
| `nombres.py` | Módulo compartido, no se corre solo. Normaliza nombres: quita acentos y formas jurídicas, genera alias "ANTES…" o entre paréntesis, unifica sinónimos y abreviaturas, y calcula siglas. | — | — |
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

Tres reglas evitan falsos positivos que se encontraron al revisar a mano:
- Los establecimientos genéricos ("FUNDICION SIN NOMBRE") nunca coinciden por nombre.
- Las siglas sueltas solo llegan a MEDIA.
- El parecido aproximado entre palabras (SPINTEX~ESPINTEX) solo se acepta en palabras de 5 letras o más.

El archivo de candidatos incluye además columnas de evidencia para validar a mano: `mismo_municipio`, `giro_compatible` (giro CONAGUA contra sector SCIAN), `sim_direccion` (dirección del inventario contra calle, colonia y localidad del DENUE), `estrato` (personal ocupado) y `evidencias` (cuántas de esas coinciden).

Los parámetros (radios, umbrales, `DF_INFORMATIVA`, `DF_MARCA`) están al inicio de `03_cruce_ptar_denue.py`.

## Orden de ejecución

```
python scripts/data_preprocessing/01_filtro_gepgrafico_scian.py   # si cambió alguna descarga
python scripts/denue/01_ptar_en_cuenca.py
python scripts/denue/02_denue_maestro.py
python scripts/denue/03_cruce_ptar_denue.py
```

## Problemas conocidos de los datos

Hay que tenerlos en cuenta al interpretar los resultados:
- **Coordenadas del inventario.** 25 PTAR no tienen coordenadas. Otras 3 tienen coordenadas absurdas, en Querétaro e Hidalgo: SKF, Kimberly Clark y PEMEX TAD. 34 caen en un municipio vecino al declarado.
- **Revisión manual incompleta.** Faltan los registros 195–219. Además, el registro 22 dice "No identificado" pero el inventario sí trae "RESINAS Y ALMIDONES INTERNACIONALES".
- **Descargas DENUE.** La de Tlaxcala (padrón) no incluye Tocatlán ni Xaltocan. `denue_puebla_agricultura_mineria` no trae minería y es un subconjunto de `_2`.
- **Sin coincidencia ≠ no está en el DENUE.** La empresa pudo cerrar o cambiar de razón social después de 2019, o estar registrada con su nombre comercial.
