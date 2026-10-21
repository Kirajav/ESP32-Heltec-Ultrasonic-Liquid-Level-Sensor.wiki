# ESP32 Heltec Ultrasonic Liquid Level Sensor — Wiki

Firmware para medir el nivel de tinacos, cisternas y contenedores con un **Heltec WiFi Kit 32** y un sensor ultrasónico. Tiene dashboard web, portal cautivo, integración local con **Home Assistant** (MQTT con Auto-Discovery), comunicación **ESP-NOW** entre unidades y actualizaciones **OTA**.

Versión documentada: **3.5.0**. Cambios por versión en el [CHANGELOG](https://github.com/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor/blob/main/CHANGELOG.md).

## Contenido

| Página | Para qué |
|---|---|
| [[Instalación y Hardware|Instalacion-y-Hardware]] | Conexión del sensor, compilación, primera configuración, OTA |
| [[Configuración|Configuracion]] | Portal cautivo, parámetros del sensor, zona horaria, comandos de WebSerial |
| [[API REST|API-REST]] | Todos los endpoints HTTP con parámetros y respuestas |
| [[MQTT y Home Assistant|MQTT-y-Home-Assistant]] | Entidades, topics, payloads, comando de la bomba |
| [[ESP-NOW]] | Modos, emisor/receptor, emparejamiento con clave, respaldo sin WiFi, costo energético |
| [[Sensor y filtro sigma|Sensor-y-Filtro-Sigma]] | Algoritmo de medición, ecos falsos, estabilidad, litros, detección de flujo |
| [[Consumo y perfil de corriente|Consumo-y-Perfil-de-Corriente]] | Mediciones con FNIRSI FNB58 por proceso, antes y después de 3.4.0, y ESP-NOW en 3.5.0 |
| [[Arquitectura y módulos|Arquitectura-y-Modulos]] | Clases, responsabilidades y funciones públicas |
| [[Desarrollo]] | Build, pipeline web, tests, OTA desde línea de comandos |

## Resumen técnico

| | |
|---|---|
| MCU | ESP32-D0WDQ6 (Heltec WiFi Kit 32 V1), CPU a 80 MHz |
| Sensor | HC-SR04 (recomendado) o JSN-SR04T / AJ-SR04M / US-100 / A02YYUW |
| Pines | TRIG GPIO12, ECHO GPIO13 (divisor 1 kΩ/2 kΩ), OLED I²C SDA4/SCL15/RST16, botón PRG GPIO0, LED GPIO25 |
| Consumo típico | 0.059 A a 5.2 V (0.31 W) en reposo con modem sleep; 0.160 A en 3.3.4 ([[medición|Consumo-y-Perfil-de-Corriente]]) |
| Framework | Arduino-ESP32 2.0.9 (ESP-IDF 4.4), PlatformIO `espressif32@6.3.2` |
| Almacenamiento | LittleFS de 1 MB (web + configuración), OTA con dos particiones de app |
