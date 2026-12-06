# Examen 3 — Estimación de temperatura

El objetivo es estimar la temperatura del producto en un congelador a partir de señales de operación y mediciones de temperatura. Esta rama contiene el simulador de referencia y los módulos iniciales para cargar datos y describir el modelo térmico.

## Contenido de la rama

- `simulador/`: simulador de referencia, información de uso y procedencia.
- `estimacion/datos.py`: genera y lee los CSV del simulador. Los datos de verdad se reservan para la evaluación y no deben alimentar los estimadores.
- `estimacion/modelo.py`: modelo discreto del congelador, discretización, observabilidad y funciones para caracterizar las covarianzas de medición y proceso.

Las señales incluyen temperaturas reconstruidas de RTD y NTC, temperatura de pared, potencia de refrigeración y temperatura ambiente. La puerta solo se informa en el escenario nominal. Los escenarios disponibles son `nominal`, `puerta_oculta`, `perdida` y `falla`.

## Datos y evaluación

El simulador puede ejecutarse desde la raíz del repositorio:

```bash
python3 simulador/simulador_referencia_examen_3.py --seed 101 --scenario nominal --out datos
```

Las semillas 101–105 están destinadas al desarrollo y las semillas 201–205 a prueba. Se pueden usar para los cuatro escenarios; `--dt 0.5` permite estudiar convergencia temporal respecto a `--dt 1`. El archivo de verdad contiene la temperatura real del producto y la puerta real, y debe reservarse para evaluación.

## Estado actual

Esta rama aún no contiene la implementación de los filtros ni un flujo de experimentos o pruebas automatizadas. `estimacion/modelo.py` requiere NumPy y SciPy; todavía no hay un archivo de dependencias para el Examen 3.

Consulta `simulador/LEEME_simulador_referencia.txt` y `simulador/PROCEDENCIA.md` para más información sobre el simulador.
