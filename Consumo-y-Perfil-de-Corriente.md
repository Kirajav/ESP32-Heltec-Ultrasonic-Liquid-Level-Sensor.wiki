# Consumo y perfil de corriente

Esta página documenta cómo se investigó el calentamiento del Heltec WiFi Kit 32 y qué hace el ESP32, en corriente, durante cada proceso del firmware.

## Instrumentación

| Instrumento | Uso |
|---|---|
| **FNIRSI FNB58** (USB, en serie con la alimentación) | V, I y W; leído desde la PC por HID a **100 muestras/s** |
| Termopar tipo K de varilla + multímetro Fluke 179 | Temperatura de superficie de los chips (3 min de contacto por punto) |
| Sensor interno del ESP32 (`temp_c` en `/api/status`) | Solo tendencias: el valor absoluto tiene un desfase propio de cada chip |
| `curl` / `ping` con marca de tiempo | Disparar eventos (reinicio, HTTP, OLED, ESP-NOW) alineados con la captura |

Montaje: cargador 5.2 V 2.4 A → FNB58 → cable USB → Heltec WiFi Kit 32 V1 (ESP32-D0WDQ6) + HC-SR04 alimentado del pin 5V. OLED apagada salvo que se indique.

## Resultado: antes y después de 3.4.0

| | 3.3.4 | 3.4.0 | Cambio |
|---|---|---|---|
| Corriente en reposo (5.2 V) | 0.167 A | ~0.045 A | **−72 %** |
| Potencia | 0.87 W | ~0.24 W | −0.63 W |
| Superficie del ESP32 (ambiente 21–23 °C) | 37.2 °C y subiendo | 29.1 °C estable | ΔT sobre ambiente: 16 °C → 6 °C |
| Memoria flash 25Q32 | 33.1 °C y subiendo | 29.6 °C | |
| CP2102 (USB-serial) | 35.0 °C y subiendo | 31.2 °C | |
| Al tacto | "quema" | tibio | |

La varilla del termopar es gruesa y roba calor, así que las temperaturas reales de unión son algo mayores. Lo que importa aquí es la comparación, porque se midió igual antes y después.

## Por qué se calentaba

Tres causas, cada una con su corrección:

1. **El loop nunca dejaba dormir a la CPU.**
   - `loop()` terminaba con `yield()`, que solo cede a tareas de **igual o mayor prioridad**.
   - El idle task (prioridad 0) no corría nunca en el Core 1, así que la CPU nunca ejecutaba `WAITI` y giraba al 100 % de forma permanente.
   - Corrección: `delay(10)` (`vTaskDelay`).
2. **La radio WiFi estaba siempre despierta.**
   - `WiFi.setSleep(false)` desactivaba el modem sleep para bajar la latencia del ping.
   - El receptor quedaba encendido de forma continua: en el ESP32 son ~95–100 mA solo de radio en RX.
   - Corrección: `WIFI_PS_MIN_MODEM`. La radio despierta en cada beacon del router (DTIM) y duerme entre ellos.
3. **La CPU iba a 240 MHz** sin necesidad. Corrección: 80 MHz. WiFi, el servidor web asíncrono y MQTT funcionan sin problema.

El calor se reparte entre el ESP32 y el **regulador lineal de 3.3 V**: este disipa (5 V − 3.3 V) × I, es decir, ~0.28 W a 0.167 A y ~0.08 W a 0.045 A.

## Costo de cada proceso

> 📈 **Pendiente:** perfiles de corriente a 100 muestras/s, tanto del firmware 3.4.0 completo como de 3.3.4 contra 3.4.0. Se publicarán aquí con sus datos.

| Proceso | Comportamiento esperado |
|---|---|
| Reposo con modem sleep | Base ~40 mA con picos cortos en cada beacon (cada ~100–300 ms según el DTIM del router) |
| Radio despierta (ventana ESP-NOW, peers) | Meseta de ~100+ mA mientras dure |
| Lectura del sensor | 20 disparos del HC-SR04 cada 300 ms (~6 s) más la publicación MQTT al final |
| HTTP / ping | La radio despierta para responder: picos de TX |
| OLED encendida | Escalón constante mientras está prendida |
| Arranque | Pico de conexión WiFi, splash de OLED, NTP, primera lectura |

## Contrapartidas

| Ajuste | Ventaja | Costo |
|---|---|---|
| Modem sleep | −~70 mA | Ping de ~150 ms en promedio (antes ~5 ms). Sin efecto práctico en un sensor de nivel |
| Modem sleep + ESP-NOW | — | Incompatibles: con peers la radio vuelve a quedar despierta (ver [[ESP-NOW]]) |
| CPU a 80 MHz | Menos consumo dinámico | Las páginas web pesadas tardan un poco más en servirse |

## Reproducir las mediciones

El FNB58 se lee por HID sin instalar nada: Python + `ctypes` sobre la API HID de Windows.

1. Se envían `AA 81` y `AA 82` para iniciar; luego `AA 83` cada segundo como keepalive.
2. Cada reporte de 64 bytes de tipo `0x04` trae 4 muestras de 10 ms.
3. En cada muestra, V e I ocupan 4 bytes little-endian cada una, escalados por 1e5.

> No abras el software oficial (UsbMeter) al mismo tiempo: dos programas hablándole al medidor hacen que se desconecte del USB.
