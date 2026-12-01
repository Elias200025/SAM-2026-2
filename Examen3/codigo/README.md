# Examen 3 · Kalman lineal y filtro de partículas (SAM 2026-2, UTP)

Estimación de la temperatura del producto con el **Simulador de referencia para el examen 3**
(carpeta `simulador/`, copiado sin modificaciones del material del curso, ver `simulador/PROCEDENCIA.md`).

## Ejecutar
```bash
pip install -r requirements.txt
python experimentos.py      # ~3,5 min: genera datos, ajusta Q con desarrollo, evalúa prueba
```
Los CSV se generan en `datos/` llamando al simulador como proceso aparte (no se versionan:
se regeneran exactamente con las semillas).

## Separación exigida
| Módulo | Archivo | Ve la verdad |
|---|---|---|
| Simulación | `simulador/simulador_referencia_examen_3.py` | genera |
| Adquisición | `estimacion/datos.py` (`mediciones`) | no |
| Modelo, Q, R | `estimacion/modelo.py` | no |
| Filtros | `estimacion/filtros.py` (`kalman`, `particulas`) | no |
| Evaluación | `experimentos.py` (usa `datos.verdad`) | sí, solo para métricas |

## Configuración cerrada
`config.json` se escribe a partir de las semillas de desarrollo 101–105 antes de evaluar
las semillas de prueba 201–205. Escenarios: nominal, puerta_oculta, perdida, falla.

## Salidas
`resultados/tablas` (R, ajuste, comparación única, alarmas), `resultados/figuras`, `resultados/resumen.json`.
