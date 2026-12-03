# Resumen del cruce PTAR (CONAGUA 2019) ↔ DENUE

Generado por `scripts/denue/04_mapas_tablas_cruce.py`. Método y criterios en `scripts/denue/README.md`.

- PTAR en el inventario: **181**
- Con candidato a usuario en el DENUE: **108** (60 %)
- Validadas a mano: **104** · rechazadas: **4** · pendientes: **0**
- Usuarios de actividades del estudio (alimentos, textil, …): **21**

## PTAR por clase de coincidencia

| clase | n_ptar | porcentaje |
|---|---|---|
| ALTA | 76 | 42.0 |
| MEDIA | 29 | 16.0 |
| BAJA | 3 | 1.7 |
| SOLO_NOMBRE | 0 | 0.0 |
| SIN_COINCIDENCIA_NOMBRE | 73 | 40.3 |

## Clase por giro del inventario

| TIPO DE INDUSTRIA O GIRO | ALTA | MEDIA | BAJA | SIN_COINCIDENCIA_NOMBRE | Total |
|---|---|---|---|---|---|
| AGROPECUARIO | 0 | 1 | 0 | 5 | 6 |
| INDUSTRIAL | 75 | 27 | 3 | 63 | 168 |
| MINERÍA | 0 | 1 | 0 | 1 | 2 |
| PECUARIO | 0 | 0 | 0 | 2 | 2 |
| SERVICIOS | 1 | 0 | 0 | 2 | 3 |
| Total | 76 | 29 | 3 | 73 | 181 |

## Subsector SCIAN de los usuarios identificados (ALTA + MEDIA)

| subsector_scian | subsector_nombre | n_ptar |
|---|---|---|
| 325 | Química | 23 |
| 336 | Equipo de transporte | 15 |
| 313 | Insumos y acabados textiles | 14 |
| 327 | Minerales no metálicos | 12 |
| 311 | Industria alimentaria | 9 |
| 312 | Bebidas y tabaco | 5 |
| 331 | Metálicas básicas | 5 |
| 332 | Productos metálicos | 5 |
| 339 | Otras manufacturas | 4 |
|  |  | 3 |
| 322 | Papel | 3 |
| 326 | Plástico y hule | 2 |
| 333 | Maquinaria y equipo | 2 |
| 315 | Prendas de vestir | 1 |
| 335 | Equipo eléctrico | 1 |
| 337 | Muebles | 1 |

## Distancia PTAR–usuario por clase (km)

| mejor_clase | n_con_distancia | min_km | mediana_km | p90_km | max_km |
|---|---|---|---|---|---|
| ALTA | 76.0 | 0.003 | 0.054 | 0.308 | 0.852 |
| MEDIA | 29.0 | 0.005 | 0.293 | 3.038 | 4.918 |
| BAJA | 3.0 | 6.28 | 9.817 | 11.088 | 11.406 |

## Archivos

- Tabla resultante: `data/01_porcessed/cruce_ptar_denue/ptar_usuarios_denue.csv`
- Para validar: `data/01_porcessed/cruce_ptar_denue/revision_coincidencias.xlsx` (columna `validacion` = SI / NO)
- Mapas: `mapa_cruce_ptar_denue.html`, `mapa_por_validar.html` y sus acercamientos `*_zoom_puebla.html` (los .html son interactivos: zoom y detalle al pasar el cursor)
- Todas las tablas: `tablas/t1…t7`