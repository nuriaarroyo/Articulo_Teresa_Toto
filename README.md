# Tratamiento de aguas residuales industriales en la cuenca del Alto Atoyac

Este repositorio cruza el **inventario CONAGUA 2019 de plantas de tratamiento de aguas residuales industriales (PTAR)** de la cuenca del Alto Atoyac (Puebla–Tlaxcala) con el **Directorio Estadístico Nacional de Unidades Económicas (DENUE, INEGI)**. El objetivo es saber qué industria hay detrás de cada planta y cómo trata su agua.

El inventario dice dónde está cada PTAR, qué proceso usa, cuánto gasto maneja y a dónde descarga, pero no qué actividad económica tiene su dueño. Al emparejar cada planta con su establecimiento en el DENUE se obtienen la clase SCIAN, el tamaño (personal ocupado) y la ubicación de la empresa. Con eso se analiza el tratamiento **por industria**, desde la clase SCIAN de 6 dígitos hasta el sector de 2.

## Resultados en una línea

De las **181 PTAR** del inventario dentro de la cuenca, **112** quedaron asignadas a **103 establecimientos DENUE** de manufactura, a 3 km o menos de su planta. Representan el 15 % de las manufactureras de la cuenca con 51 o más personas.

Entre los niveles SCIAN donde al menos 80 % de las plantas caen en grupos de 3 o más, el subsector (3 dígitos) es el que mejor describe el tratamiento. La industria explica el tipo y el nivel de tratamiento, pero **no** el cuerpo receptor.

El informe completo es [`outputs/02_analisis_pares/informe/informe_tratamiento_industria.pdf`](outputs/02_analisis_pares/informe/informe_tratamiento_industria.pdf).

## Flujo de trabajo

```
 data/00_raw/ (DENUE INEGI, capas CONAGUA)      data/teresa_excel/ (inventario PTAR, Libro1)
        │                                                │
        ▼                                                ▼
 ┌─────────────────────────────── 1. scripts/data_preprocessing/ ───────────────────────────────┐
 │  00_excel_to_csv: Excel → CSV       01_filtro_gepgrafico_scian: DENUE recortado a la cuenca  │
 └───────────────────────────────────────────────┬──────────────────────────────────────────────┘
                                                 ▼
 ┌─────────────────────────────────────── 2. scripts/denue/ ─────────────────────────────────────┐
 │  01 / 01b  PTAR en la cuenca, consolidadas (181)                                               │
 │  02        DENUE maestro de la cuenca (30 962 establecimientos)                                │
 │  03 → 04 → 04b   Sección 1: cruce por NOMBRE + auditoría manual (revision_coincidencias.xlsx) │
 │  03b       Sección 2: cruce por PROXIMIDAD + GIRO + validación manual (SI / NO)               │
 │  05 / 06   Reportes PDF del cruce                                                              │
 └───────────────────────────────────────────────┬──────────────────────────────────────────────┘
                                                 ▼
 ┌────────────────────────────────── 3. scripts/analisis_pares/ ─────────────────────────────────┐
 │  01 base de pares (112 PTAR)  → 02 tablas SCIAN → 03 mapas → 04 gráficas                      │
 │  → 05 EDA en el nivel SCIAN óptimo → 06 informe LaTeX → PDF                                   │
 └───────────────────────────────────────────────────────────────────────────────────────────────┘
```

Cada carpeta de scripts tiene su propio README con el inventario de scripts, sus entradas y salidas, las decisiones y el orden de ejecución:

| Etapa | README | Pregunta que responde |
|---|---|---|
| 1. Preprocesamiento | [scripts/data_preprocessing/README.md](scripts/data_preprocessing/README.md) | ¿Qué establecimientos del DENUE están dentro de la cuenca? |
| 2. Cruce PTAR–DENUE | [scripts/denue/README.md](scripts/denue/README.md) | ¿Qué establecimiento del DENUE es el usuario de cada PTAR? |
| 3. Análisis de pares | [scripts/analisis_pares/README.md](scripts/analisis_pares/README.md) | ¿Cómo tratan su agua las distintas industrias? |

El catálogo de todos los archivos de `data/` y `outputs/` está en [docs/datos_y_salidas.md](docs/datos_y_salidas.md).

## Estructura del repositorio

```
├── data/
│   ├── 00_raw/              descargas originales (DENUE por sector y estado; capas de la cuenca CONAGUA)
│   ├── teresa_excel/        libros de trabajo originales (inventario PTAR 2019, Libro1 de revisión)
│   ├── exctract_libro1/     Libro1.xlsx exportado hoja por hoja a CSV
│   ├── ptar_teresa/         hojas del inventario PTAR exportadas a CSV
│   ├── 01_porcessed/        datos intermedios: DENUE filtrado y maestro, PTAR consolidadas, cruce
│   └── 02_analisis_pares/   base final de pares PTAR–DENUE y su diccionario de datos
├── outputs/
│   ├── 00_denue_geographic_filter/   mapas y controles del recorte del DENUE
│   ├── 01_cruce_ptar_denue/          mapas, tablas, secciones 1 y 2 y reportes PDF del cruce
│   └── 02_analisis_pares/            tablas, figuras e informe LaTeX/PDF del análisis por industria
├── scripts/
│   ├── data_preprocessing/
│   ├── denue/
│   └── analisis_pares/
└── docs/                     documentación transversal
```

> Los nombres `01_porcessed`, `exctract_libro1`, `01_filtro_gepgrafico_scian.py` y `denue_servivios_de_salud` tienen erratas, pero los scripts dependen de ellos. No los cambies sin actualizar las rutas.

## Cómo reproducir todo

Requiere Python 3.11+ (probado con 3.13) y, para el informe final, una distribución LaTeX con `latexmk` o `pdflatex` (probado con MiKTeX).

```bash
pip install -r requirements.txt

# 1. Preprocesamiento (solo si cambian las descargas o el Excel)
python scripts/data_preprocessing/00_excel_to_csv.py data/teresa_excel/Libro1.xlsx -o data/exctract_libro1
python scripts/data_preprocessing/01_filtro_gepgrafico_scian.py

# 2. Cruce PTAR–DENUE
python scripts/denue/01_ptar_en_cuenca.py
python scripts/denue/01b_ptar_consolidar.py
python scripts/denue/02_denue_maestro.py
python scripts/denue/03_cruce_ptar_denue.py
python scripts/denue/04_mapas_tablas_cruce.py
python scripts/denue/04b_resultados_cruce.py
python scripts/denue/03b_cruce_proximidad_giro.py
python scripts/denue/05_reporte_pdf.py
python scripts/denue/06_informe_validadas_pdf.py

# 3. Análisis por industria
python scripts/analisis_pares/01_base_pares.py
python scripts/analisis_pares/02_tablas_scian.py
python scripts/analisis_pares/03_mapas.py
python scripts/analisis_pares/04_graficas.py
python scripts/analisis_pares/05_eda_nivel_optimo.py   # ~3 min (999 permutaciones)
python scripts/analisis_pares/06_informe_latex.py
```

En Windows conviene fijar `PYTHONIOENCODING=utf-8` para que la consola no falle con acentos. En `05_eda_nivel_optimo.py`, la variable de entorno `N_PERM` cambia el número de permutaciones; por ejemplo, `N_PERM=99` sirve para pruebas rápidas.

### Pasos manuales

El cruce no acepta ningún par de forma automática. Hay dos archivos que se editan a mano y que los scripts **conservan** al volver a correr:

1. **Sección 1 (por nombre):** `data/01_porcessed/cruce_ptar_denue/revision_coincidencias.xlsx`. Se llenan las columnas `validacion` (SI/NO), `denue_ID_correcto` y `comentario`. Después se corren `04` y `04b`.
2. **Sección 2 (proximidad + giro):** `outputs/01_cruce_ptar_denue/seccion2_proximidad_giro/postulados_proximidad_giro.csv`. Se escribe `SI` en `validacion`; cualquier otro valor cuenta como NO.

Además, `data/01_porcessed/ptar/ptar_decisiones.csv` registra a mano qué hacer con los registros repetidos de un mismo usuario: descartar, sumar a un complejo o agregar una salida adicional.

Si cambia cualquiera de estos tres archivos, se vuelve a correr desde el script que lo lee hasta `analisis_pares/06`.

## Universo y embudo de asignación

| Paso | PTAR | Nota |
|---|---|---|
| Inventario CONAGUA 2019 con coordenadas en la cuenca, consolidado | 181 | 166 usuarios distintos; 20 PTAR son de complejos y 6 de usuarios multisede |
| Sección 1, por nombre: VALIDADO | 104 | auditados en `revision_coincidencias.xlsx` |
| Sección 2, proximidad + giro: marcados SI | 14 | |
| Sugerido por grupo, aceptado por usar un establecimiento ya asignado al mismo usuario | 1 | PTAR 191 |
| **Total antes del filtro de distancia** | **119** | |
| Excluidos por estar a más de 3 km de su establecimiento | −7 | PTAR 74, 118, 134, 136, 137, 138, 143 |
| **Base final** | **112** | 105 usuarios, 103 establecimientos DENUE |

| Universo DENUE en la cuenca | Establecimientos | Con PTAR asignada | % |
|---|---|---|---|
| Maestro completo | 30 962 | 103 | 0.3 % |
| Manufactura (SCIAN 31–33) | 30 558 | 103 | 0.3 % |
| Manufactura con 51 o más personas | 568 | 83 | 14.6 % |
| Manufactura con 251 o más personas | 209 | 54 | 26 % |

El 88 % del DENUE son micronegocios de 0 a 5 personas, que casi nunca tienen PTAR propia. Por eso el denominador útil para hablar de "qué parte de la industria" es el de 51 o más personas.

## Decisiones principales

Las reglas completas y su justificación están en los READMEs de cada etapa. En resumen:

- **Universo DENUE:** sectores SCIAN completos según el giro del inventario (31–33, 11, 21, 493). Así lo fija la clasificación oficial y no una selección a mano.
- **Cruce por nombre:** el requisito de parecido del nombre aumenta con la distancia (clases ALTA / MEDIA / BAJA / SOLO_NOMBRE). Las palabras se ponderan por su rareza (IDF), y hay reglas explícitas contra falsos positivos.
- **Qué par cuenta como asignado:** S1 VALIDADO o CORREGIDO_A_MANO; S2 solo `SI`. Un sugerido por grupo se acepta solo si usa un establecimiento ya asignado a otra planta del mismo usuario (complejo).
- **Distancia máxima PTAR–establecimiento:** 3 km (`DIST_MAX_KM` en `scripts/analisis_pares/comun.py`).
- **Zona de análisis:** la silueta de la cuenca del Alto Atoyac de CONAGUA (`caaresa_cuenca_alto_atoyac_21_reg_a`).
- **Tipo de tratamiento y cuerpo receptor:** se clasifican a partir de texto libre con palabras clave (`clasificar_proceso` y `clasificar_receptor` en `comun.py`).
- **Nivel SCIAN óptimo:** el de mayor U de Theil corregido por azar entre los niveles con al menos 80 % de cobertura (PTAR en grupos de 3 o más).

## Problemas conocidos de los datos

- **Inventario:** del inventario original, 25 PTAR no tienen coordenadas y 3 tienen coordenadas absurdas (en Querétaro e Hidalgo), así que quedan fuera de las 181. El gasto de operación es igual al instalado en la mayoría de los registros, probablemente porque se copió el dato. El proceso y el receptor son texto libre con erratas.
- **DENUE:** la descarga de Tlaxcala no incluye Tocatlán ni Xaltocan. El DENUE es de 2026 y el inventario de 2019, así que algunas empresas cerraron o cambiaron de razón social.
- **Grupos pequeños:** con 112 plantas, la mayoría de las clases SCIAN de 6 dígitos tienen 1 o 2 PTAR, lo que limita la potencia estadística.

## Fuentes

- CONAGUA. *Inventario de plantas de tratamiento de aguas residuales industriales 2019, Río Alto Atoyac.*
- INEGI. *Directorio Estadístico Nacional de Unidades Económicas (DENUE)*, descargas de noviembre de 2026.
- CONAGUA / CAARESA. Capas de la cuenca del Alto Atoyac, división municipal y red hidrográfica.
- INEGI. *Sistema de Clasificación Industrial de América del Norte (SCIAN) México.*
