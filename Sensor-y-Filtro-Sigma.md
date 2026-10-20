# Sensor y filtro sigma

Implementado en `lib/SensorFramework/LiquidLevelSensor.cpp`. Cada lectura combina **N muestras** del ultrasónico y descarta los ecos falsos antes de promediar.

## Medición de una muestra

`UltraSonicDistanceSensor::measureDistanceCm()` (librería HCSR04):
1. Envía un pulso de 10 µs en TRIG.
2. Mide con `pulseIn()` el ancho del pulso en ECHO, con un timeout de 2.5 × 400 cm / v_sonido ≈ 29 ms.
3. Calcula `d = t/2 × (331.3 + 0.606·T)` con T = 19.3 °C (≈ 343 m/s).

Sin eco o con d > 400 cm devuelve `-1`.

**Reintento (3.4.0):** si una muestra no tiene eco, se repite una vez tras 60 ms. `rt` y `rr` en `/api/last-readings` cuentan los reintentos y las recuperaciones.

## Filtro por lectura (`measureSigmaFiltered`)

```text
 N muestras (sigma_samples=20) separadas sigma_delay_ms=300 ms  ≈ 6 s por lectura
        │
        ├─ fuera de 0–400 cm ............................ 'E' descartada
        ├─ spike guard: |x − última válida| > 30 cm ..... 'S' descartada
        ▼
 μ, σ de las válidas
        ├─ fuera de μ ± k·σ (sigma_threshold=1.5) ....... 'X' descartada
        ▼
 promedio de supervivientes  (≥ sigma_min_valid=10)
   fallback: si hay pocos supervivientes → μ de las válidas; si quedan < 2 → error
```

**Spike guard con protección contra bloqueo:** si en 3 lecturas seguidas el guard rechaza la mayoría de las muestras, el nivel cambió de verdad (por ejemplo, se llenó mientras el equipo estaba apagado). En ese caso se olvida la referencia y se vuelve a medir.

### Ecos múltiples en tinacos cerrados

Con el agua a pocos centímetros del sensor (tinaco casi lleno), el sonido rebota entre el agua, la tapa y las paredes. Un caso real con el agua a 12 cm:

```text
raw: -1, 11.9, -1, 12.3, 111.1, 115.8, 114.0, 112.4, -1, 12.2, 111.5, ...
f  :  E    O    E    O     S      S      S      S    E    O     S
```

Las distancias de 111–130 cm son mayores que la altura del tinaco (98 cm), así que son ecos múltiples. El spike guard las elimina y el resultado (12.1 cm) es correcto.

## Estabilidad y failsafe

Se guardan las últimas 10 lecturas aceptadas. Con 5 o más en el historial se calculan el rango (máx − mín) y las oscilaciones (cambios de dirección mayores de 2 cm).

| Condición | Efecto |
|---|---|
| (rango > 8 cm y ≥ 4 oscilaciones) o (≥ 4 oscilaciones y rango > 5 cm) | `Inestable`; se suspende la detección de flujo |
| 10 lecturas inestables seguidas | **Failsafe**: se asume LLENO (`min_distance`) para no desbordar |
| 5 lecturas estables seguidas | Se limpia el estado inestable (histéresis) |
| Sin eco y la última válida ≤ 1.5 × `min_distance` | `Lleno (min)`: el agua está en la zona ciega |

## Litros y porcentaje

Una sola fórmula para OLED, dashboard, MQTT, historial y ESP-NOW (`LiquidLevelSensor::getLitros()`):

```text
porcentaje = clamp( (maxH − d) / (maxH − minD) × 100 , 0, 100 )     (d ≤ minD → 100 %)
litros     = capacidad × porcentaje / 100
```

- `maxH` es la distancia del sensor al fondo; se calibra con el contenedor vacío (`POST /api/calibrate-bottom` o el comando `calibrar`).
- `minD` es la distancia con el contenedor lleno, o la zona ciega del sensor.

La fórmula supone **sección constante** (tinaco cilíndrico vertical, IBC). Para cisternas horizontales o conos haría falta una tabla de calibración.

## Intervalos y detección de flujo

| Estado | Intervalo |
|---|---|
| Normal | `normal_interval` (por defecto 120 s) |
| Llenando | `filling_interval` |
| Vaciando | `draining_interval` |
| Monitor de WebSerial | 5 s |
| Modo instalación | ~1 s: distancia **cruda** (mediana de 5 muestras a 60 ms, sin filtro). Al salir se borra el estado del filtro y se lee de inmediato |

La primera lectura se hace **al arrancar** (desde 3.4.0).

Con `adaptive_interval` activo, `detectFlowState()` revisa las últimas 10 lecturas de litros:
- **Rápido:** ventana de `filling_threshold` lecturas con delta ≥ 5 L por lectura y mayoría monótona.
- **Lento:** con 5 o más lecturas, delta total ≥ 15 L y mayoría monótona.

Si el sensor está inestable no se detecta flujo. El comando `FILLING_ON` de Home Assistant (o `llenar` en WebSerial) fuerza el modo llenado, con auto-desactivación a los 2 min si el nivel no sube.

## Modelos soportados

| id | Modelo | Mín | Máx | Impermeable |
|---|---|---|---|---|
| 0 | JSN-SR04T | 20 cm | 600 cm | sí |
| 1 | **HC-SR04** | 2 cm | 400 cm | no |
| 2 | AJ-SR04M | 20 cm | 800 cm | sí |
| 3 | US-100 | 2 cm | 450 cm | no |
| 4 | A02YYUW | 30 cm | 450 cm | sí |
| 5 | DYP-ME007 | 30 cm | 350 cm | sí |
| 6 | Personalizado | — | — | — |

En pruebas de campo el **HC-SR04** dio lecturas más estables y su zona ciega pequeña permite ver el llenado completo. El JSN-SR04T es impermeable, pero en un tinaco cerrado genera mucho más ruido y no mide los últimos ~20 cm. Un tubo o cono alrededor del transductor (por ejemplo, un vaso con paredes forradas de papel) reduce los rebotes laterales.
