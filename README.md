# Examen 2 · Gemelo digital del congelador de medicamentos (SAM 2026-2, UTP)

Gemelo térmico de tres estados (aire, producto, pared), cadena de medición RTD/NTC/pared,
calibración en baños virtuales, propagación de incertidumbre (analítica local y Monte Carlo),
experimentos comparativos e interfaz gráfica interactiva de los pasos 1 a 6.

## Ejecutar

```bash
pip install -r requirements.txt
python run_congelador_gui.py   # Interfaz gráfica por pasos (Tabs 1 a 6)
python main.py                 # ~2 min; genera figuras/, tablas/ y resumen.json
python -m unittest discover -s tests -v
```

## Estructura

| Ruta | Contenido |
|---|---|
| `congelador/gemelo.py` | Balances de la separata, termostato, sello, puerta manual/aleatoria, falla; RK4 vectorizado |
| `congelador/medicion.py` | RTD, NTC, divisor, ADC 16 bits, tolerancias, sesgos, ruido, calibración |
| `congelador/incertidumbre.py` | Tabla de fuentes, propagación J Σ Jᵀ y Monte Carlo, intervalos 2,5–97,5 % |
| `congelador/experimentos.py` | Pasos 1–6: pruebas físicas, etapas, validación, experimentos, convergencia |
| `congelador/gui.py` | Interfaz gráfica Tkinter + Matplotlib (1 pestaña por paso) |
| `tests/` | Pruebas unitarias (`unittest`) por módulo |
| `figuras/` | Figuras generadas (`.pdf` y `.png`) |
| `tablas/` | Tablas generadas (`.csv` y `.tex`) |
| `main.py` | Reproduce todos los experimentos |
| `run_congelador_gui.py` | Lanza la interfaz gráfica |
