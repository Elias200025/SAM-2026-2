# Examen 2 · Gemelo digital del congelador de medicamentos (SAM 2026-2, UTP)

Gemelo térmico de tres estados (aire, producto, pared), cadena de medición RTD/NTC/pared,
calibración en baños virtuales, propagación de incertidumbre (analítica local y Monte Carlo)
y experimentos de los pasos 1 a 6 del enunciado.

## Ejecutar
```bash
pip install -r requirements.txt
python ejecutar_todo.py        # ~2 min; escribe resultados/figuras, resultados/tablas y resultados/resumen.json
```

## Estructura
| Archivo | Contenido |
|---|---|
| `congelador/gemelo.py` | Balances de la separata, termostato, sello, puerta manual/aleatoria, falla; RK4 vectorizado |
| `congelador/medicion.py` | RTD, NTC, divisor, ADC 16 bits con saturación, tolerancias, sesgos, ruido, calibración |
| `congelador/incertidumbre.py` | Tabla de fuentes, propagación J Σ Jᵀ y Monte Carlo, intervalos 2,5–97,5 % |
| `congelador/experimentos.py` | Pasos 1–6: pruebas físicas, etapas, validación, experimentos, convergencia |
| `ejecutar_todo.py` | Reproduce todo |

## Semillas
- Desarrollo: 101–105 (160 trayectorias por semilla = 800).
- Prueba: 201–205 (800 trayectorias), usadas solo en el paso 6.
- Cada semilla se divide (`SeedSequence.spawn`) en corrientes independientes para parámetros,
  puertas, instrumento, calibración y ruido: todas las condiciones usan las mismas realizaciones.
- Semillas fijas de pasos 3 y 4: 301, 302, 401.

## Parámetros
Los de la separata (`NOMINAL` en `gemelo.py`; constantes en `medicion.py`). dt = 1 s (comprobado con 0,5 s),
muestreo 10 s, horizonte 12 h.
