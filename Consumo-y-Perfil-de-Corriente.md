# Consumo y perfil de corriente

Investigación del calentamiento del Heltec WiFi Kit 32 y medición, a 100 muestras/s, de cuánto consume el ESP32 en cada proceso del firmware: arranque, WiFi, lectura del sensor, MQTT, ping, HTTP, OLED y ESP-NOW. Compara el firmware **3.3.4** con el **3.4.0**. Al final, [cómo queda ESP-NOW en 3.5.0](#esp-now-en-350).

## Resultado

| | 3.3.4 | 3.4.0 | Cambio |
|---|---|---|---|
| Corriente promedio en reposo (5.2 V, OLED apagada) | **0.160 A** | **0.059 A** | **−63 %** (−101 mA) |
| Lectura inicial en la pantalla del FNB58 (instante, OLED apagada) | 0.167 A · 5.175 V · 0.866 W | — | −65 % frente al promedio de 3.4.0 |
| Potencia | 0.83 W | 0.31 W | −0.52 W |
| Disipación del regulador lineal 3.3 V, (5.2 − 3.3) V × I | 0.30 W | 0.11 W | −63 % |
| Superficie del ESP32 (termopar, ambiente 21–23 °C) | 37.2 °C y subiendo | 29.1 °C estable | ΔT sobre ambiente: 16 → 6 °C |
| Memoria flash 25Q32 | 33.1 °C y subiendo | 29.6 °C | |
| CP2102 (USB-serial) | 35.0 °C y subiendo | 31.2 °C | |
| Al tacto | "quema" | tibio | |

La lectura inicial y el promedio grabado de 3.3.4 coinciden en un ~4 %: con la radio siempre encendida, la corriente de ese firmware casi no varía. En 3.4.0 una lectura en pantalla engaña: casi siempre muestra la base (~0.047 A), mientras que el promedio, que incluye los despertares de la radio, es 0.059 A.

### Temperaturas medidas

Termopar tipo K de varilla con un Fluke 179, apoyado en cada chip unos 3 minutos. La varilla es gruesa y le roba calor al chip, así que las temperaturas reales de unión son algo mayores. Lo que importa aquí es la comparación: se midió igual antes y después. Heltec con la pantalla apagada, en una caja de cartón al aire libre del cuarto.

| Punto | 3.3.4 | 3.4.0 |
|---|---|---|
| Aire junto a la placa | 21.2 °C | 22.7 °C |
| ESP32-D0WDQ6 | 37.2 °C, subiendo lentamente | 29.1 °C, subiendo muy lentamente |
| Flash Winbond 25Q32 | 33.1 °C, subiendo lentamente | 29.6 °C, subiendo muy lentamente |
| CP2102 (USB-serial) | 35.0 °C, subiendo lentamente | 31.2 °C, estable |
| Componente con manchas de flux (junto al componente marcado "A729N") | 29.7 °C, subiendo | — |
| ESP32 sobre el ambiente | **+16.0 °C** | **+6.4 °C** |
| Sensación al tacto | el ESP32 "quema" | tibio |

El componente manchado estaba más frío que el ESP32, así que no disipa de más: las manchas ámbar son residuo de flux de fábrica, no una quemadura. El sensor interno del ESP32 (`temp_c` en `/api/status`) tiene un desfase propio de cada chip; con 3.4.0 marca 30–42 °C según la actividad de la radio (el máximo, justo después de un OTA).

En la segunda unidad (la de la azotea) el desfase es mucho mayor: con 3.4.2 y la radio siempre despierta (0.121 A), `temp_c` marcaba ~74 °C, mientras que el termopar medía **36.4 °C** en el ESP32, 31.8 °C en la flash Winbond y 32.2 °C en el CP2102. Es decir, unos **+37 °C** de error. Por eso `temp_c` solo sirve para comparar una misma unidad consigo misma.

### Voltaje

| | 3.3.4 | 3.4.0 |
|---|---|---|
| Lectura inicial en pantalla (instante) | 5.175 V con 0.167 A | — |
| VBUS promedio en reposo (cargador de 5.2 V) | 5.194 V con 0.160 A | 5.223 V con 0.059 A |

La caída de 29 mV entre los dos casos, con 101 mA de diferencia, equivale a ~0.29 Ω de resistencia en el cable, los conectores y el shunt del FNB58. Es despreciable para el ESP32, pero conviene tenerla en cuenta con cables largos, como el de un tinaco en la azotea.

![Corriente promedio por estado](https://raw.githubusercontent.com/wiki/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor/images/promedios_por_estado.svg)

## De dónde sale el ahorro

| Paso | Corriente | Ahorro |
|---|---|---|
| 3.3.4: CPU a 240 MHz al 100 % + radio siempre en RX | 0.160 A | — |
| 3.4.0 con la radio despierta: CPU a 80 MHz + `loop()` que deja dormir al Core 1 | 0.125 A | −35 mA (−22 %) |
| 3.4.0 con modem sleep: la radio duerme entre beacons | 0.059 A | −66 mA más |

Las tres causas del calentamiento y sus correcciones:

1. **`loop()` terminaba con `yield()`**, que solo cede a tareas de igual o mayor prioridad.
   - El idle task (prioridad 0) nunca corría en el Core 1, así que la CPU no ejecutaba `WAITI` y giraba al 100 %.
   - Corrección: `delay(10)`.
2. **`WiFi.setSleep(false)`** mantenía el receptor encendido de forma continua.
   - Corrección: `WIFI_PS_MIN_MODEM`.
   - En 3.4.x se desactivaba con peers ESP-NOW o durante la ventana de descubrimiento. Desde 3.5.0, solo en un receptor ESP-NOW activo o al emparejar ([abajo](#esp-now-en-350)).
3. **CPU a 240 MHz** sin necesidad. Corrección: 80 MHz.

![Reposo 3.3.4 contra 3.4.0](https://raw.githubusercontent.com/wiki/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor/images/antes_vs_despues.svg)

## Modem sleep visto de cerca

Con el router de la prueba (DTIM 3), la radio despierta **cada 0.31 s** (3 × 102.4 ms) para recibir el beacon:

| Medida (14.8 s de reposo) | Valor |
|---|---|
| Base con la radio dormida | 0.048 A |
| Meseta con la radio despierta | 0.122 A |
| Duración de cada despertar | 20 ms de mediana (p90: 110 ms) |
| Fracción del tiempo despierta | 15 % |
| Promedio | 0.048 + 0.15 × (0.122 − 0.048) ≈ **0.059 A** |

Con otro router el DTIM, y por lo tanto el promedio, puede variar: un DTIM 1 despierta la radio cada ~100 ms.

![Reposo con modem sleep](https://raw.githubusercontent.com/wiki/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor/images/zoom_modem_sleep.svg)

Al cerrarse la ventana de descubrimiento ESP-NOW (3 min tras el arranque), la meseta de RX continuo baja a ese patrón:

![Fin de la ventana ESP-NOW](https://raw.githubusercontent.com/wiki/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor/images/zoom_transicion_modem_sleep.svg)

## Costo de cada proceso (3.4.0)

| Proceso | Promedio | Máximo | Comentario |
|---|---|---|---|
| Reposo con modem sleep | 0.059 A | 0.140 A | Referencia |
| Reposo con la radio despierta (ventana ESP-NOW o con peers) | 0.125 A | 0.177 A | RX continuo: **2.1 ×** el reposo |
| Lectura del sensor (20 disparos HC-SR04, radio despierta) | 0.124 A | 0.141 A | Cada disparo suma ~10–15 mA durante milisegundos: no cambia el promedio |
| Ping ×5 (5 s) | 0.065 A | 0.134 A | +8 mA frente al reposo |
| HTTP GET ×5 (5 s) | 0.068 A | 0.140 A | +10 mA |
| OLED encendida | 0.064 A | 0.151 A | +6 mA (texto blanco sobre fondo negro) |
| Escaneo ESP-NOW (3 min) | 0.123 A | 0.202 A | Apaga el modem sleep a propósito |
| Arranque (primeros 12 s) | 0.095 A | 0.217 A | ~4 s por debajo de 60 mA (boot, splash), luego conexión WiFi |

En 3.3.4, ping y HTTP casi no se notaban (0.162 A contra 0.160 A de reposo) porque la radio ya estaba encendida todo el tiempo. Un OTA (recibir 1.4 MB por WiFi) promedió 0.180 A, con picos de 0.226 A.

![Perfil completo 3.4.0](https://raw.githubusercontent.com/wiki/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor/images/perfil_completo.svg)

![Arranque](https://raw.githubusercontent.com/wiki/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor/images/zoom_arranque.svg)

![Lectura del HC-SR04](https://raw.githubusercontent.com/wiki/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor/images/zoom_lectura_sensor.svg)

![Ping, HTTP, OLED y escaneo](https://raw.githubusercontent.com/wiki/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor/images/zoom_eventos.svg)

### Consecuencias de diseño

- **Lo que cuesta es la radio, no el sensor.** Bajar el intervalo de lectura casi no cambia el consumo mientras la radio esté en modem sleep.
- **Recibir por ESP-NOW duplica el consumo**: el receptor tiene que estar despierto. En 3.4.x eso aplicaba a todas las unidades con peers; desde 3.5.0 solo al receptor (ver abajo).
- **La OLED es barata** (+6 mA), pero el auto-apagado sigue siendo útil por desgaste del panel.

## ESP-NOW en 3.5.0

En 3.4.1 y 3.4.2, cualquier peer ESP-NOW desactivaba el modem sleep. Con dos unidades emparejadas, **las dos** quedaban con la radio siempre despierta: el FNB58 marcaba 0.121 A constantes en la de la azotea, el mismo nivel que el reposo de 3.4.0 con la radio despierta (0.125 A grabados).

Desde 3.5.0 el modem sleep vuelve a ser el estado normal:

- En modo **Automático** (el predeterminado), ESP-NOW está apagado mientras hay WiFi.
- Un **emisor** con ESP-NOW encendido conserva el modem sleep, porque enviar no requiere la radio despierta. Solo el **receptor** la mantiene despierta para escuchar.

| Estado (5.2 V, OLED apagada) | Corriente | Fuente |
|---|---|---|
| Automático con WiFi, o ESP-NOW Apagado | 0.059 A | Promedio grabado de 3.4.0 en el mismo estado de radio (modem sleep) |
| Emisor con ESP-NOW encendido (Manual), enviando | ≈0.05 A | Pantalla del FNB58: la base del modem sleep. 0 envíos fallidos |
| Receptor con ESP-NOW encendido | ≈0.125 A | Promedio grabado de 3.4.0 con la radio despierta |
| Ventana de emparejamiento (3 min) | ≈0.12 A | Pantalla del FNB58 |
| 3.4.1–3.4.2 con peers, en cada unidad | 0.121 A constantes | Pantalla del FNB58 |

Las cifras de pantalla son lecturas instantáneas: con modem sleep casi siempre muestran la base, no el promedio (ver arriba). Para 3.5.0 aún no hay grabación a 100 sps.

Recomendación: el receptor debe ser la unidad conectada a un cargador y la remota, el emisor. Detalle en [[ESP-NOW]].

## Metodología

| Instrumento | Uso |
|---|---|
| **FNIRSI FNB58** en serie con la alimentación | V e I a **100 muestras/s** |
| Software oficial **FNIRSI UsbMeter V0.0.7** | Grabación a 100 sps, inicio a 0 mA, sin paro automático |
| Termopar tipo K de varilla + Fluke 179 | Temperatura de superficie (3 min de contacto por punto) |
| Script con `curl` / `ping` | Dispara los eventos y anota cada uno con marca de tiempo epoch |

Montaje: cargador 5.2 V 2.4 A → FNB58 → cable USB → Heltec WiFi Kit 32 V1 (ESP32-D0WDQ6), con el HC-SR04 alimentado del pin 5V.

**Secuencia (una sola grabación de 13 min):**

1. **3.4.0:** reinicio; 3 min de ventana ESP-NOW; reposo con modem sleep; ping ×5; HTTP ×5; OLED on/off; Escanear ESP-NOW.
2. OTA a **3.3.4**: reinicio, reposo y ping/HTTP.
3. OTA de regreso a 3.4.0.

**Alineación:** el reloj de la grabación es relativo a su inicio. Se ancló con el bajón de corriente (< 35 mA) del primer reinicio y se validó con los otros dos reinicios por API, que coinciden con su evento a ±0.5 s.

**Formato `.cfn` de UsbMeter (V0.0.7, canales VBUS, IBUS, CAP y NRG).** Lo usamos para extraer los datos:
- un encabezado que empieza con los sps (double LE), seguido de umbrales y extremos;
- luego registros de **5 doubles little-endian**: `VBUS [V], IBUS [A], CAP [Ah], NRG [Wh], t [s]`, con `t = k/sps`.

El conversor está en [`datos/cfn2csv.py`](https://raw.githubusercontent.com/wiki/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor/datos/cfn2csv.py).

> ⚠️ **No uses lectores HID no oficiales con este medidor.** Se probó un lector propio con los comandos de la comunidad (`AA 81`, `AA 82`, `AA 83`) y **congelaba el FNB58** hasta reconectarlo. El software oficial sí funciona. Además, UsbMeter puede dejar de actualizar las lecturas después de "Guardar"; se arregla cerrándolo y abriéndolo, sin desconectar el medidor.

## Datos y scripts

En la carpeta `datos/` del repositorio de la wiki:

```bash
git clone https://github.com/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor.wiki.git
```

| Archivo | Contenido |
|---|---|
| `experimento.csv` | 77 951 muestras: `t_rel_s, voltage_V, current_A` |
| `eventos.csv` | Eventos con marca de tiempo epoch |
| `estadisticas.json` | Promedios, máximos y p95 por estado |
| `cfn2csv.py` | Conversor `.cfn` → CSV |
| `charts.py`, `charts2.py` | Generación de las gráficas SVG (sin dependencias) |
| `eventos_experimento.sh` | Secuencia de eventos y OTAs usada |
