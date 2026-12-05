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

## Contexto y condiciones del caso académico

En la cadena de frío farmacéutica no basta con que el equipo "se sienta frío": es necesario medir, registrar e interpretar la temperatura con una incertidumbre conocida. El sistema modelado intercambia calor entre el **ambiente** (`Te`), las **paredes** (`Tw`), el **aire interior** (`Ta`) y el **medicamento** (`Tp`), mientras la refrigeración extrae calor (`qc`) del aire interior.

En todo el proyecto se distinguen tres criterios que no deben confundirse:
- **Consigna y banda de control del termostato**: consigna de aire en `-25 °C` con histéresis en `[-26, -24] °C`.
- **Intervalo de almacenamiento del producto**: `[-50, -15] °C` para `Tp`.
- **Meta metrológica**: intervalo nominal del `95 %` para la temperatura de aire reconstruida con **ancho total máximo de `2 °C`** (semiancho máximo de `1 °C`), evaluado en operación estable (puerta cerrada al menos `10 min`).

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `congelador/gemelo.py` | Balances térmicos de la separata, parámetros nominales/sorteados, termostato, sello, puerta manual/aleatoria, falla y simulador RK4 vectorizado |
| `congelador/medicion.py` | Modelos físicos RTD y NTC, divisor resistivo, ADC de 16 bits, construcción por etapas, calibración en baños virtuales y sensibilidades |
| `congelador/incertidumbre.py` | Tabla de fuentes, propagación analítica local (`J Σ Jᵀ`) y Monte Carlo (sin calibrar y calibrado), intervalos 2,5–97,5 % |
| `congelador/experimentos.py` | Orquestación de los pasos 1 a 6: pruebas físicas, etapas, validación, correlaciones, convergencia y métricas |
| `congelador/gui.py` | Interfaz gráfica Tkinter + `sv_ttk` + Matplotlib con 6 pestañas (una por paso) y leyendas interactivas |
| `tests/` | Pruebas unitarias (`unittest`) organizadas por módulo (`test_gemelo.py`, `test_medicion.py`, `test_incertidumbre.py`, `test_experimentos.py`) |
| `figuras/` | Figuras generadas en `.pdf` y `.png` (`f1_gemelo` a `f5_validacion`) |
| `tablas/` | Tablas generadas en `.csv` y `.tex` (`t1_pruebas_fisicas` a `t9_convergencia_u`) |
| `main.py` | Punto de entrada que ejecuta `ejecutar_todo()` y genera `figuras/`, `tablas/` y `resumen.json` |
| `run_congelador_gui.py` | Punto de entrada de la interfaz gráfica interactiva |

## Cómo ejecutar las comprobaciones y el proyecto

Desde la raíz del repositorio:

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python run_congelador_gui.py   # Interfaz gráfica por pasos (Tabs 1 a 6)
python main.py                 # Reproduce todos los pasos; genera figuras/, tablas/ y resumen.json
```

---

# Paso 1 implementado: gemelo térmico básico

## Alcance conservado

El primer paso construye la base física determinista del congelador sin sensores, tolerancias, ruido ni Monte Carlo. Se trabaja con los parámetros nominales (`NOMINAL` en `congelador/gemelo.py`): capacidades térmicas `Ca = 6000.0 J/K`, `Cp = 60000.0 J/K` y `Cw = 30000.0 J/K`; conductancias `Gaw = 8.0 W/K`, `Gap = 3 W/K`, `Gwe = 0.8 W/K`, `Gs = 0.15 W/K` y `Gd = 12 W/K`; temperatura exterior nominal `TE_NOM = 25 °C`; y estado inicial `X0 = [-25, -25, -20.45] °C`.

## Correspondencia con la separata

El modelo representa tres temperaturas concentradas en el vector de estado `x = [Ta, Tp, Tw]` (°C) y dos entradas en `u = [qc, Te]` (vatios térmicos y °C), junto con el indicador de puerta `d(t) ∈ {0, 1}`.
- `matrices(p, d)` construye las matrices `A(d)` y `B(d)` de la formulación en espacio de estados (ec. 4 de la separata) de forma vectorizada para `N` trayectorias simultáneas.
- `derivada(x, p, q, d)` transcribe directamente los tres balances de energía, que están dadas por las ecuaciones 1 -3 de la separata. La extracción `-qc` actúa únicamente sobre el balance del aire `Ta`; como las capacidades están en J/K y las conductancias en W/K, las derivadas se obtienen en °C/s.

## Método numérico elegido

En `simular()` se utiliza integración **Runge-Kutta de orden 4 (RK4) vectorizada** con paso por defecto `dt = 1.0 s`, horizonte de `12 * 3600 s` y muestreo cada `ts = 10 s`, manteniendo constantes la puerta y la extracción dentro de cada paso. Para verificar la estabilidad numérica, `paso1()` compara las trayectorias con `dt = 1.0 s` frente a `dt = 0.5 s` tanto con extracción fija (`250 W`) como con termostato.

## Verificación y lectura de resultados

`paso1()` genera `tablas/t1_pruebas_fisicas.{csv,tex}` y `figuras/f1_gemelo.{pdf,png}` comprobando las propiedades físicas mínimas exigidas:
- **Equilibrio térmico**: si `Ta = Tp = Tw = Te` y `qc = 0`, todas las diferencias de temperatura son nulas y las derivadas valen cero.
- **Calentamiento y enfriamiento**: sin extracción (`qc = 0 W`) y con ambiente a `25 °C`, el congelador se calienta; al activar `qc = 250 W` se enfría, y con `350 W` alcanza una temperatura final aún menor.
- **Retraso del producto**: gracias a su mayor capacidad térmica (`Cp = 10 * Ca`), el producto responde más lento que el aire; si ambos parten a igual temperatura (`Ta - Tp = 0`), `dTp/dt = 0` en el instante inicial.
- **Puerta abierta**: abrir la puerta (`d = 1`) incrementa la infiltración de calor desde `Gs` hasta `Gs + Gd`, elevando rápidamente `Ta`.

Las pruebas unitarias de esta etapa están en `tests/test_gemelo.py` (`test_equilibrio_termico`, `test_calentamiento_y_enfriamiento`, `test_retraso_producto`).

---

# Paso 2 implementado: operación térmica

## Alcance y modelado operativo

Una vez comprobada la física básica, se añade la operación realista del congelador en lazo cerrado mediante `Escenario`, `Parametros.sortear` y `aperturas_aleatorias` en `congelador/gemelo.py`, manteniendo todavía fuera los sensores y el ruido de medición:
- **Termostato ideal con histéresis**: cuando `termostato=True`, la extracción se enciende a `Q_ON = 250 W` si `Ta >= -24 °C` (`T_ON`) y se apaga a `0 W` si `Ta <= -26 °C` (`T_OFF`), conservando su estado dentro de la banda.
- **Fuga de sello y aperturas de puerta**: con puerta cerrada la infiltración es `Gs = 0.15 W/K` (y se evalúa también el caso degradado a fuga doble `factor_gs = 2.0`). El modelo admite tanto una apertura manual determinista (`puerta_manual=(7200, 7260)`, es decir, `60 s` a la hora 2) como aperturas aleatorias por trayectoria (`aperturas_aleatorias` con esperas exponenciales a tasa `0.5 aperturas/h` y duración uniforme entre `20` y `90 s`, contando la siguiente espera al cerrar para evitar solapamientos).
- **Falla de refrigeración e incertidumbre paramétrica**: `Escenario.falla` permite anular la extracción (`qc = 0`) en una ventana temporal (como la falla de `2 h` entre las horas 4 y 6). Por su parte, `Parametros.sortear` sortea una vez por trayectoria las capacidades y conductancias con distribución uniforme `±10 %` y la temperatura ambiente en `[23, 27] °C`.
- **Operación estable**: `estable(d, ts=10.0, minutos=10.0)` identifica los instantes en que la puerta ha permanecido cerrada al menos `10 min`.

## Indicadores evaluados

`resumen_producto()` calcula el ciclo útil del compresor (`duty`), los percentiles P50 y P95 de la temperatura máxima del producto, la probabilidad y tiempo fuera de `RANGO_PRODUCTO = (-50, -15) °C`, y los tiempos de recuperación del aire y del producto tras una falla. Las pruebas unitarias correspondientes están en `tests/test_gemelo.py` (`test_termostato_y_puerta_manual`, `test_aperturas_aleatorias_sin_solapamiento`, `test_estable_mascara`).

---

# Paso 3 implementado: cadena de medición y calibración

## Modelos físicos y adquisición

`congelador/medicion.py` incorpora la instrumentación virtual completa (`sensor → acondicionamiento → ADC → reconstrucción de temperatura`):
- **RTD** (`r_rtd`, `t_rtd`): relación lineal `R(T) = R0 * (1 + α * T)` con `R0 = 100 Ω`, `α = 0.00385 K⁻¹` y resistencia limitadora `RLIM_RTD = 100 Ω`.
- **NTC** (`r_ntc`, `t_ntc`): relación exponencial `R(T) = R25 * exp(β * (1 / (T + 273.15) - 1 / 298.15))` con `R25 = 10 kΩ`, `β = 3950 K` y `RLIM_NTC = 100e3 Ω`.
- **Divisor resistivo y ADC de 16 bits** (`divisor`, `adc`, `codigo_a_v`, `v_a_r`): `V = Vref * R / (Rlim + R)` con `VREF = 3.3 V` y cuantización entera en `[0, 65535]` (`LSB = 3.3 / 65535 V`), incluyendo saturación. Como el divisor y el ADC comparten exactamente la misma referencia `VREF`, su error se cancela idealmente.
- **Canal de pared**: lectura directa `zw = Tw + bw + vw`.

## Construcción por etapas, calibración y validación

- **Construcción incremental (`Etapas`)**: `medir()` permite activar de uno en uno el ADC de 16 bits, las tolerancias de fabricación (`R0`, `R25` uniforme `±0.1 %`; `α`, `β` uniforme `±0.5 %`), los sesgos por canal (`SESGO_MAX = 0.3 °C` uniforme) y el ruido normal por muestra (`0.15 °C` RTD, `0.35 °C` NTC y `0.20 °C` pared, aplicado antes de la conversión eléctrica en los sensores resistivos). `paso3()` reporta el error RMS por etapa en `tablas/t2_etapas.{csv,tex}`, junto con la resolución en mK/LSB y los límites de saturación.
- **Calibración y validación independiente**: `calibrar()` ajusta cada instrumento en 4 baños virtuales `BANOS_CAL = (-40, -30, -20, -10) °C` (`n_lect = 30` lecturas por baño) incluyendo un error común del termómetro de referencia (`σ_ref = 0.05 °C`). Luego se valida sobre baños distintos `BANOS_VAL = (-35, -25, -15) °C` que no intervienen en el ajuste, generando `tablas/t3_validacion_banos.{csv,tex}` y `figuras/f3_medicion.{pdf,png}`.

Las pruebas unitarias están en `tests/test_medicion.py` (`test_inversion_exacta_ideal`, `test_adc_rango_16_bits`, `test_calibracion_reduce_rmse`).

---

# Paso 4 implementado: propagación de incertidumbre

## Propagación analítica local (`J Σ Jᵀ`) vs. Monte Carlo

`congelador/incertidumbre.py` contrasta la aproximación linealizada local `Σy ≈ J Σθ Jᵀ` contra simulaciones Monte Carlo de la cadena completa (sin linealizar):
- **Cadena sin calibrar** (`analitico_nominal`, `mc_nominal`): cuantifica el peso de cada fuente (sesgo del canal, ruido por muestra, tolerancias de `R0`/`α` o `R25`/`β` y cuantización `LSB² / 12`), resumiendo el presupuesto de la RTD a `-25 °C` en `tablas/t5_presupuesto_rtd.{csv,tex}`.
- **Cadena calibrada** (`analitico_calibrado`, `mc_calibrado`): al calibrar, el sesgo fijo queda absorbido y la incertidumbre combina el ruido por muestra, la cuantización y la covarianza de los parámetros estimados (incluido `σ_ref`).
- **Validez de la aproximación local**: en operación estable, alrededor de `-25 °C`, las perturbaciones de entrada son pequeñas respecto a la curvatura de la NTC y la RTD es lineal, por lo que la linealización local reproduce con precisión la dispersión e intervalos obtenidos por Monte Carlo (`tablas/t6_analitico_vs_mc.{csv,tex}` y `figuras/f4_propagacion.{pdf,png}`).

## Correlaciones y convergencia

`correlaciones_y_convergencia()` analiza en `tablas/t8_correlaciones.{csv,tex}` cuatro correlaciones fundamentales: (1) entre los parámetros ajustados de un mismo sensor (`R0`–`α` y `ln(R25)`–`β`), (2) entre RTD y NTC al compartir el patrón de referencia en los baños, (3) correlación temporal de sesgos y tolerancias que no desaparecen al promediar muestras, y (4) cancelación exacta (`ρ = +1`) de `Vref` común. Además, estudia la convergencia del error Monte Carlo para `M ∈ {1000, 4000, 16000, 64000, 256000}` en `tablas/t9_convergencia_u.{csv,tex}`. Las pruebas unitarias están en `tests/test_incertidumbre.py`.

---

# Paso 5 implementado: experimentos comparativos y convergencia

En `congelador/experimentos.py`, `lote()` genera lotes emparejados sobre las semillas de desarrollo `SEM_DES = (101, 102, 103, 104, 105)` con `160` trayectorias por semilla (`800` en total). Usando `SeedSequence.spawn(5)`, separa corrientes aleatorias independientes para parámetros, puertas, instrumento, calibración y ruido, garantizando que las tres condiciones comparadas (**nominal**, **fuga doble** con `factor_gs = 2.0` y **falla de 2 h** entre las horas 4 y 6) compartan exactamente las mismas realizaciones base.

`paso2_5()` estudia la convergencia del percentil P95 de `max(Tp)` y la probabilidad de excursión al duplicar trayectorias (`N = 100, 200, 400, 800`, con error estándar *bootstrap*), generando `tablas/t4_experimentos.{csv,tex}` y `figuras/f2_operacion.{pdf,png}`.

---

# Paso 6 implementado: validación fuera de muestra y fusión de sensores

## Validación en semillas de prueba y mejora propuesta

Para evitar sobreajustes, `paso6()` evalúa las tres condiciones sobre un conjunto independiente de semillas de prueba `SEM_PRU = (201, 202, 203, 204, 205)` (`800` trayectorias). Sobre las señales calibradas de `RTD`, `NTC` y `Pared`, `canales()` implementa la mejora propuesta para estimar `Ta`:
- **`Mejora` (fusión RTD + NTC)**: combina ambos sensores ponderándolos por el inverso de su varianza calibrada, reduciendo el ruido instantáneo frente a cada sensor por separado.
- **`Media3`**: aplica una media móvil causal de 3 muestras sobre la señal fusionada (reduciendo el ruido en un factor `1/3`, manteniendo intacto el término sistemático de calibración).

## Cobertura, cumplimiento de meta y decisión

`metricas()` separa las muestras en régimen `estable` (puerta cerrada `>= 10 min`) y `perturbación`, reportando sesgo, RMSE, ancho del intervalo del `95 %` (`2 * 1.96 * u`), cobertura empírica y cumplimiento de la meta de `<= 2 °C` en `tablas/t7_validacion_prueba.{csv,tex}` y `figuras/f5_validacion.{pdf,png}`. Asimismo, reporta la ausencia o presencia de excursiones fuera de `[-50, -15] °C` y los tiempos de recuperación tras la falla. Las pruebas unitarias de los pasos 5 y 6 están en `tests/test_experimentos.py`.

---

# Interfaz gráfica interactiva

`La aplicación de escritorio (`congelador/gui.py`, lanzada con `python run_congelador_gui.py`) integra Tkinter, el tema `sv_ttk` y Matplotlib en **6 pestañas** (`Paso 1 · Gemelo básico` a `Paso 6 · Validación`). Todas las gráficas permiten mostrar u ocultar señales haciendo clic en la leyenda (`_vincular_leyenda_interactiva`). Al iniciar se ejecutan los pasos 1 a 4, mientras que los pasos 5 y 6 se ejecutan bajo demanda desde su pestaña.

