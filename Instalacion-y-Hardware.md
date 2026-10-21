# Instalación y Hardware

## Materiales

| Componente | Notas |
|---|---|
| Heltec WiFi Kit 32 (V1) | ESP32 + OLED SSD1306 128×64 integrado |
| Sensor ultrasónico | **HC-SR04** recomendado (mínimo ~2–5 cm, poco ruido); JSN-SR04T si necesitas impermeable (zona ciega ~20 cm) |
| 2 resistencias | 1 kΩ y 2 kΩ para el divisor de ECHO |
| Fuente | Cargador USB 5 V ≥ 1 A (las pruebas usan uno de 5.2 V) |

## Conexión

| Sensor | Heltec | Notas |
|---|---|---|
| VCC | 5V | El sensor necesita 5 V |
| GND | GND | |
| TRIG | GPIO 12 | Directo: 3.3 V basta para disparar |
| ECHO | GPIO 13 | **Divisor obligatorio**: el ECHO sale a 5 V y el GPIO tolera 3.3 V |

```text
                 1 kΩ
ECHO (5 V) ──/\/\/\──┬──────── GPIO 13  (5 V × 2/3 = 3.33 V)
                     │
                    ┌┴┐
                    │ │ 2 kΩ
                    └┬┘
GND ─────────────────┴──────── GND
```

Notas de hardware:

- **El divisor tiene orientación.** La resistencia **chica en serie** (Echo → 1 kΩ → GPIO 13) y la **grande a GND** (GPIO 13 → 2–2.2 kΩ → GND), para que lleguen 3.3–3.4 V. Al revés solo llegan ~1.6 V: el ESP32 lo detecta a veces sí y a veces no, y se pierden ecos.
- **AJ-SR04M:** su orden de pines está impreso en la cara de soldaduras (`5V · RX/Trig · TX/Echo · GND`). Verifícalo siempre en la placa: invertir 5V y GND calienta el módulo. Con R19 sin soldar trabaja en modo 1 (trigger/echo).

- **GPIO 12 es un pin de arranque (MTDI)**: si algo lo mantiene en alto durante el reset, el ESP32 configura la flash a 1.8 V y no arranca. El TRIG del HC-SR04 no lo hace, pero tenlo presente si cambias de sensor.
- El HC-SR04 **no es impermeable**: en un tinaco cerrado la condensación corroe su placa. Barnízala (sin tapar la malla de los transductores) o déjala fuera del tinaco con solo los transductores dentro.
- En tinacos cerrados aparecen **ecos múltiples** (rebotes agua ↔ tapa ↔ paredes) cuando el agua está a pocos centímetros del sensor. El firmware los filtra; ver [[Sensor y filtro sigma|Sensor-y-Filtro-Sigma]].

## Compilar e instalar

Requiere [PlatformIO](https://platformio.org/) (extensión de VS Code o CLI).

```bash
git clone https://github.com/Kirajav/ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor.git
cd ESP32-Heltec-Ultrasonic-Liquid-Level-Sensor

pio run -e heltec_wifi_kit_32 --target upload     # firmware
pio run -e heltec_wifi_kit_32 --target uploadfs   # archivos web (LittleFS)
```

`platformio.ini` no fija el puerto: PlatformIO lo detecta. Si tienes varios dispositivos, descomenta `upload_port`.

## Primera configuración

1. Al arrancar sin redes guardadas, el ESP32 crea el AP **`ESP32: Sensor de nivel de liquido`** (contraseña `12345678`).
2. Conéctate y abre `http://192.168.1.1` (el portal cautivo suele abrirse solo).
3. Agrega tu red WiFi, el broker MQTT y los datos del contenedor. Cambia la contraseña del AP.
4. El ESP32 se reinicia, se conecta a tu red y muestra su IP en la pantalla.

Para volver al portal: **doble reset** (dos pulsaciones de RST en menos de 10 s). Si el portal queda 5 minutos sin clientes y hay redes guardadas, el ESP32 se reinicia para reintentar la conexión (útil tras un corte de luz).

## Páginas

| Página | URL |
|---|---|
| Dashboard | `http://[IP]/` |
| Actualización OTA | `http://[IP]/update` |
| WebSerial (consola) | `http://[IP]/webserial` |
| ESP-NOW: modo, rol, clave, emparejar | `http://[IP]/espnow` (`/espnow-manager` redirige aquí) |
| Dashboard multi-sensor | `http://[IP]/espnow_dashboard` |
| Instalación (distancia cruda ~1/s) | `http://[IP]/instalacion` |

El hostname mDNS también funciona: `http://[hostname].local`.

## Montaje en el contenedor

1. Abre `http://[IP]/instalacion` en el teléfono y pulsa **Activar modo instalación**. También sirve el botón del dashboard o el comando `instalar` en WebSerial.
2. Posiciona la sonda con la distancia cruda a la vista, que se actualiza ~1 vez por segundo en la página, la OLED y WebSerial. En este modo no se calculan litros ni se publica a Home Assistant.
3. Con el contenedor **vacío**, pulsa **Calibrar fondo con esta distancia**.
4. Pulsa **Salir**: se borra el estado del filtro y se hace una lectura normal de inmediato.

Para **cambiar el sensor o la sonda**, desconecta primero la alimentación. Después elige el modelo en el dashboard y vuelve a calibrar si cambió el montaje.

## Actualizaciones OTA

Desde `http://[IP]/update` sube `firmware.bin` (`.pio/build/heltec_wifi_kit_32/firmware.bin`). Desde 3.4.0 el ESP32 se reinicia solo 2 s después de terminar.

> ⚠️ **La configuración vive en LittleFS.** Subir una imagen de filesystem (OTA en modo *Filesystem* o `uploadfs`) **borra WiFi, MQTT y calibración**. Las actualizaciones normales solo necesitan el firmware.

Para hacerlo desde la línea de comandos, ver [[Desarrollo]].

## Particiones (`partitions_custom.csv`)

| Partición | Tamaño | Uso |
|---|---|---|
| nvs | 20 KB | NVS del sistema |
| otadata | 8 KB | Metadatos OTA |
| app0 | 1.5 MB | Firmware |
| app1 | 1.44 MB | Firmware (OTA) |
| spiffs | 1 MB | LittleFS: web + `config.json` |
