# Arquitectura y módulos

## Vista general

```text
                          ┌──────────────────────────── AppManager (src/) ───────────────────────────┐
 setup()/loop() ───────▶  │ red (STA / portal AP) · web server · lectura del sensor · flujo · OLED     │
 (main.cpp, delay(10))    │ ventana ESP-NOW · modem sleep · historial · WebSerial · OTA                │
                          └──┬──────────┬──────────────┬──────────────┬─────────────┬──────────────┬──┘
                             │          │              │              │             │              │
                    ApplicationConfig  SensorManager  DisplayManager  ESPNowManager  NTPTimeSync  HomeAssistantMQTT
                    (5 dominios,       └ LiquidLevel  (OLED, PRG,     (broadcast,    (TZ, NTP)    (tarea FreeRTOS
                     /config.json)       Sensor        LED, sleep)     PING, peers)                Core 0, PubSubClient)
```

### Tareas FreeRTOS

| Tarea | Core | Prioridad | Qué hace |
|---|---|---|---|
| `loopTask` (Arduino) | 1 | 1 | `AppManager::loop()`, que incluye la lectura bloqueante del sensor (~6 s con `vTaskDelay` entre muestras), y luego `delay(10)` |
| `HA_MQTT` | 0 | 0 | Conexión, reconexión y `loop()` de MQTT cada 100 ms; reconfiguración en caliente |
| `async_tcp` | — | 3 | Servidor web asíncrono (los handlers corren aquí; no deben bloquear) |
| WiFi / lwIP | 0 | alta | Pila de red del IDF |

`delay(10)` al final del loop es lo que permite que corra el idle task del Core 1, con la CPU en `WAITI`. Con `yield()` el idle no corría nunca: `yield()` solo cede a tareas de igual o mayor prioridad. Ver [[Consumo y perfil de corriente|Consumo-y-Perfil-de-Corriente]].

### Secuencia de arranque (`AppManager::initialize`)

1. `setCpuFrequencyMhz(80)`, WiFi sin persistencia, motivo del último reset y watchdog de 30 s.
2. `ApplicationConfig::begin()`: monta LittleFS y carga `/config.json`.
3. Flags de arranque forzado y **doble reset** (`ESP_DoubleResetDetector`, archivo `/drd.dat`).
4. `DisplayManager::begin()`: splash de 1.5 s.
5. Crea `LiquidLevelSensor(12, 13)` y lo registra en `SensorManager`.
6. `initializeNetwork()`: WiFi STA con las redes guardadas, o portal cautivo. En modo STA inicia mDNS, el web server, WebSerial y ElegantOTA, y activa el modem sleep.
7. `NTPTimeSync`: zona horaria de la configuración y sincronización (hasta 10 s).
8. ESP-NOW: identidad, rol y `initESPNow()`; abre la **ventana de descubrimiento** de 3 min.
9. Crea `HomeAssistantMQTT` y la tarea `HA_MQTT`, que conecta 5 s después.

## Módulos (`lib/`)

### `Config` — `ApplicationConfig`

Fachada sobre cinco dominios que se guardan juntos en `/config.json`.

| Clase | Contenido |
|---|---|
| `NetworkConfig` | Redes WiFi (lista, predeterminada), hostname, SSID/clave del AP |
| `SensorConfig` | Contenedor, modelo de sensor, intervalos, filtro sigma, zona horaria |
| `MQTTConfig` | Broker, puerto, usuario, contraseña, nombre del dispositivo, habilitado |
| `ESPNowConfig` | Identidad (ID y nombre automáticos por chip), rol master/slave |
| `HardwareBoardConfig` | Auto-sleep de la pantalla y otros parámetros de la placa |

Métodos clave: `begin()`, `load()`, `save()`, `reset()`, `getXxxConfig()`, y atajos como `getMaxHeight()`, `getCapacity()`, `getMinDistance()`, `getAPSSID()`.

### `SensorFramework` — `ISensor` → `Sensor` → `LiquidLevelSensor`

| Método | Descripción |
|---|---|
| `update()` | Mide con el filtro sigma, actualiza el historial de estabilidad, aplica el failsafe y guarda distancia y estado |
| `getDistance()` / `getPercentage()` / `getLitros()` | Resultado de la última lectura (`-1` / `0` si no es válida) |
| `hasValidReading()` · `isSensorStable()` · `isFailsafeActive()` | Estado |
| `getLastError()` | `OK`, `Inestable`, `Error de lectura`, `Lleno (min)`, `Lleno (seguridad)` |
| `getLastRawSamples()` · `getLastSpikeFlags()` · `getLastSigmaFlags()` · `getLastRetryCount()` · … | Diagnóstico de la última lectura (`/api/last-readings`) |
| `getLastMeasurementDetails()` | Texto detallado para el monitor de WebSerial |

`SensorManager` agrega sensores (`addSensor`, `begin`, `update`, `getSensorJson`). Hoy hay uno por placa.

### `DisplayManager`

Envuelve la OLED de la librería Heltec (I²C a 400 kHz).
- **Dibujo:** `clear`, `drawString`, `fillRect`, `display`.
- **Energía:** `displayOn` / `displayOff` (charge pump del SSD1306) y `enableAutoSleep` / `checkAutoSleep` / `wakeUpDisplay` / `forceDisplaySleep`.
- **Botón PRG:** `handlePRGButton`, con debounce de 200 ms.
- **Texto que se desplaza:** `drawScrollingText` / `updateScrollingText`.
- **LED:** `setLedState` (PWM en el LED de GPIO25).

### `ESPNowManager` (singleton)

| Método | Descripción |
|---|---|
| `initESPNow()` | `esp_now_init` + callbacks |
| `broadcastData(SensorData)` | Difunde una lectura |
| `broadcastPing()` · `scanForPeers()` | Descubrimiento (3.4.0) |
| `addPeer` · `removePeer` · `hasPeers` · `getConnectedSensors` · `clearOldSensors` | Peers y sensores remotos |
| `broadcastTimeSync` · `sendCommand` · `sendCommandToAll` | Hora y comandos |

Detalle del protocolo en [[ESP-NOW]].

### `HomeAssistantMQTT`

| Método | Descripción |
|---|---|
| `setConfig()` · `setEnabled()` · `begin()` | Configura y conecta (LWT, suscripción a `cmd`, discovery) |
| `loop()` | Reconexión con backoff (máx. 60 s) y `PubSubClient::loop()` |
| `publishSensorData(...)` | Publica el JSON de estado |
| `publishPumpState(bool)` | Feedback del switch |
| `setCommandCallback(cb)` | Comandos recibidos → `AppManager::handleHACommand` |

Entidades y topics en [[MQTT y Home Assistant|MQTT-y-Home-Assistant]].

### `Logger` — `UnifiedLogger` y `NTPTimeSync`

- `UnifiedLogger::getInstance().info/warning/error(msg, componente)` escribe en Serial y WebSerial.
- `NTPTimeSync`:
  - `setTimezone()` acepta nombres IANA o reglas POSIX;
  - `begin()` / `loop()` resincronizan cada hora;
  - `getTimeWithMsString()` y `getCompactDateTime()` dan formatos para logs y la OLED.

### Código heredado

`WebManager` (excluido con `lib_ignore`), `OTAUpdater` y `HardwareBoardStatus` no los usa `AppManager`; se conservan como referencia.

## `AppManager`: funciones principales

| Función | Descripción |
|---|---|
| `initialize()` / `loop()` | Arranque y ciclo principal |
| `startNormalMode()` / `startPortalMode()` | Modo STA o AP |
| `tryConnectWiFi()` | Red predeterminada y luego alternativas |
| `setupWebServer()` | Rutas estáticas, inteligentes, condicionales y de detección de portal |
| `updateSensorDisplay(force)` | Redibujo parcial de la OLED (solo campos cambiados) |
| `detectFlowState()` | Llenado o vaciado sobre las últimas 10 lecturas |
| `updateHAData()` · `handleHACommand()` | Publicación MQTT y comandos de la bomba |
| `updateWiFiPowerSave()` · `openEspNowDiscovery()` | Modem sleep según ESP-NOW (3.4.0) |
| `addSensorHistoryEntry()` | Buffer circular de 60 lecturas |
| `mqttTaskFunc()` | Cuerpo de la tarea `HA_MQTT` |
