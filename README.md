<!--
"""
Proyecto: Examen 2 · Gemelo digital del congelador de medicamentos (SAM 2026-2, UTP)
Autores:
    - Elias Escobar Pereira
    - Yulieth Adelaida Cortés Ortiz
    - Sara Morales Acevedo
"""
-->

# Examen 2 · Gemelo digital del congelador de medicamentos (SAM 2026-2, UTP)

**Autores:** Elias Escobar Pereira, Yulieth Adelaida Cortés Ortiz, Sara Morales Acevedo

Este repositorio implementa el gemelo digital térmico de un congelador de medicamentos siguiendo paso a paso la ruta técnica del Examen 2 y la *Separata · Modelo térmico del congelador* (Sistemas Avanzados de Medición, UTP). Integra el modelo térmico de tres estados (aire, producto y pared), la operación con termostato y perturbaciones, la cadena de medición RTD/NTC/pared con calibración en baños virtuales, la propagación de incertidumbre (analítica local y Monte Carlo), los experimentos comparativos, la validación en semillas de prueba y una interfaz gráfica interactiva para los pasos 1 a 6.

## Condiciones del caso

En la cadena de frío farmacéutica no basta con que el equipo "se sienta frío": es necesario medir, registrar e interpretar la temperatura con una incertidumbre conocida. El sistema modelado intercambia calor entre el **ambiente** (`Te`), las **paredes** (`Tw`), el **aire interior** (`Ta`) y el **medicamento** (`Tp`), mientras la refrigeración extrae calor (`qc`) del aire interior.

- **Control térmico**: consigna de aire en `-25 °C` y banda de termostato `[-26, -24] °C`.
- **Rango del producto**: evaluación de excursiones fuera de `[-50, -15] °C`.
- **Meta metrológica**: intervalo del `95 %` con ancho máximo de `2 °C` en operación estable (puerta cerrada al menos `10 min`).

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `congelador/gemelo.py` | Balances térmicos, parámetros, termostato, sello, puerta manual/aleatoria, falla y simulador RK4 |
| `congelador/medicion.py` | Modelos RTD y NTC, divisor resistivo, ADC de 16 bits, etapas, calibración en baños y sensibilidades |
| `congelador/incertidumbre.py` | Fuentes de error, propagación analítica local (`J Σ Jᵀ`), Monte Carlo e intervalos 2,5–97,5 % |
| `congelador/experimentos.py` | Experimentos de los pasos 1 a 6, generación de figuras, tablas y `resumen.json` |
| `congelador/gui.py` | Interfaz gráfica Tkinter + `sv_ttk` + Matplotlib con 6 pestañas (una por paso) |
| `tests/` | Pruebas unitarias (`unittest`) por módulo |
| `figuras/` | Figuras generadas en `.pdf` y `.png` (`f1_gemelo` a `f5_validacion`) |
| `tablas/` | Tablas generadas en `.csv` y `.tex` (`t1_pruebas_fisicas` a `t9_convergencia_u`) |
| `main.py` | Ejecuta todos los pasos y guarda figuras, tablas y `resumen.json` |
| `run_congelador_gui.py` | Lanza la interfaz gráfica interactiva |

## Cómo ejecutar

Desde la raíz del repositorio:

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python run_congelador_gui.py
python main.py
```

---

## Paso 1: Gemelo térmico básico

- **Módulos y funciones**: `congelador/gemelo.py` (`Parametros`, `Escenario`, `simular`), `congelador/experimentos.py` (`paso1`), `tests/test_gemelo.py`.
- **Flujo de ejecución**:
  1. `Parametros.nominales` carga los parámetros térmicos base del congelador.
  2. `simular` recibe esos parámetros y un `Escenario` determinista (sin sensores ni ruido) y calcula la evolución temporal de las temperaturas de aire, producto y pared.
  3. `paso1` ejecuta corridas de prueba (equilibrio, calentamiento sin extracción, enfriamiento con `250 W` y `350 W`, puerta abierta y comparación de pasos `1 s` frente a `0.5 s`).
- **Salidas**: genera `tablas/t1_pruebas_fisicas.{csv,tex}`, `figuras/f1_gemelo.{pdf,png}` y registra métricas base en `resumen.json`.

---

## Paso 2: Operación térmica

- **Módulos y funciones**: `congelador/gemelo.py` (`Parametros`, `Escenario`, `simular`), `congelador/experimentos.py` (`lote`, `paso2_5`), `tests/test_gemelo.py`.
- **Flujo de ejecución**:
  1. `Escenario` configura el termostato con histéresis (`[-26, -24] °C`, `250 W`), aperturas manuales o aleatorias de puerta y ventanas de falla sin refrigeración.
  2. `Parametros.sortear` genera conjuntos aleatorios de parámetros térmicos y temperatura ambiente por trayectoria.
  3. `simular` procesa estos escenarios en paralelo y devuelve las series de temperaturas, potencia aplicada y estado de puerta para calcular ciclo útil, excursiones del producto y tiempos de recuperación.
- **Salidas**: alimenta las simulaciones por lotes del Paso 5 y valida sus reglas en `tests/test_gemelo.py`.

---

## Paso 3: Cadena de medición y calibración

- **Módulos y funciones**: `congelador/medicion.py` (`Instrumento`, `Etapas`, `Calibracion`, `medir`, `calibrar`, `reconstruir`), `congelador/experimentos.py` (`paso3`), `tests/test_medicion.py`.
- **Flujo de ejecución**:
  1. `Instrumento.sortear` genera parámetros reales y sesgos para sensores RTD, NTC y canal de pared.
  2. `medir` convierte las temperaturas simuladas en señales crudas (códigos de ADC de 16 bits para RTD/NTC y lectura directa para pared), permitiendo activar progresivamente cuantización, tolerancias, sesgos y ruido mediante `Etapas`.
  3. `calibrar` simula lecturas en cuatro baños de calibración (`-40, -30, -20, -10 °C`) con error de referencia y devuelve un objeto `Calibracion`.
  4. `reconstruir` transforma las señales crudas de vuelta a temperaturas (°C) usando parámetros nominales o calibrados, y `paso3` las evalúa en tres baños de validación independientes (`-35, -25, -15 °C`).
- **Salidas**: genera `tablas/t2_etapas.{csv,tex}`, `tablas/t3_validacion_banos.{csv,tex}` y `figuras/f3_medicion.{pdf,png}`.

---

## Paso 4: Propagación de incertidumbre

- **Módulos y funciones**: `congelador/incertidumbre.py` (`analitico_nominal`, `mc_nominal`, `analitico_calibrado`, `mc_calibrado`, `intervalo`), `congelador/experimentos.py` (`paso4`), `tests/test_incertidumbre.py`.
- **Flujo de ejecución**:
  1. `analitico_nominal` y `analitico_calibrado` calculan la incertidumbre estándar combinada y la contribución de cada fuente sobre la cadena sin calibrar y calibrada.
  2. `mc_nominal` y `mc_calibrado` ejecutan simulaciones Monte Carlo sobre la cadena completa de `congelador/medicion.py` y obtienen los percentiles `2.5` y `97.5` con `intervalo`.
  3. `paso4` contrasta ambos métodos en temperatura fija, evalúa correlaciones entre parámetros/canales y mide la convergencia al aumentar el tamaño de muestra Monte Carlo.
- **Salidas**: genera `tablas/t5_presupuesto_rtd.{csv,tex}`, `tablas/t6_analitico_vs_mc.{csv,tex}`, `tablas/t8_correlaciones.{csv,tex}`, `tablas/t9_convergencia_u.{csv,tex}` y `figuras/f4_propagacion.{pdf,png}`.

---

## Paso 5: Experimentos comparativos y convergencia

- **Módulos y funciones**: `congelador/experimentos.py` (`lote`, `paso2_5`), `tests/test_experimentos.py`.
- **Flujo de ejecución**:
  1. `lote` ejecuta simulaciones emparejadas sobre las semillas de desarrollo (`101` a `105`, `800` trayectorias totales), separando flujos aleatorios para parámetros, puertas, instrumento, calibración y ruido.
  2. `paso2_5` corre tres condiciones sobre las mismas realizaciones base: operación nominal, fuga doble de sello y falla de refrigeración de `2 h` (horas `4` a `6`).
  3. Calcula estadísticas del producto y evalúa la convergencia del percentil 95 de temperatura máxima al variar entre `100`, `200`, `400` y `800` trayectorias.
- **Salidas**: genera `tablas/t4_experimentos.{csv,tex}` y `figuras/f2_operacion.{pdf,png}`.

---

## Paso 6: Validación y fusión de sensores

- **Módulos y funciones**: `congelador/experimentos.py` (`paso6`, `canales`, `metricas`), `tests/test_experimentos.py`.
- **Flujo de ejecución**:
  1. `paso6` genera tres lotes con semillas de prueba independientes (`201` a `205`, `800` trayectorias) para las condiciones nominal, fuga doble y falla de `2 h`.
  2. `canales` aplica `medir` y `reconstruir` sobre las trayectorias simuladas y calcula dos estimadores adicionales para el aire: una fusión ponderada `RTD + NTC` (`Mejora`) y su media móvil de 3 muestras (`Media3`).
  3. `metricas` compara cada canal contra la temperatura verdadera separando régimen estable y perturbación, y calcula sesgo, RMSE, ancho de intervalo del `95 %`, cobertura y cumplimiento de la meta de `2 °C`.
- **Salidas**: genera `tablas/t7_validacion_prueba.{csv,tex}`, `figuras/f5_validacion.{pdf,png}` y consolida todos los resultados numéricos en `resumen.json` al finalizar `ejecutar_todo` en `main.py`.

---

## Interfaz gráfica

- **Módulos y clases**: `run_congelador_gui.py`, `congelador/gui.py` (`CongeladorApp`).
- **Flujo de ejecución**: organiza los Pasos 1 a 6 en seis pestañas independientes dentro de una ventana Tkinter con gráficas Matplotlib interactivas. Al abrir, ejecuta automáticamente los Pasos 1 a 4 y deja los Pasos 5 y 6 disponibles bajo demanda.
