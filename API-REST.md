# API REST

Servidor `ESPAsyncWebServer` en el puerto 80. Todas las respuestas son JSON salvo que se indique. **No hay autenticación**: está pensado para una red local de confianza.

Disponibilidad por modo:
- **Sensor**: el ESP32 está conectado a tu WiFi (operación normal).
- **Portal**: el ESP32 está en modo AP de configuración (`192.168.1.1`).

Un endpoint llamado en el modo equivocado responde `404`.

Los `POST` con cuerpo JSON aceptan el cuerpo partido en varios segmentos TCP, como lo mandan algunos navegadores. Antes de 3.5.0 se parseaba solo el primer trozo y la petición respondía `400` "JSON inválido".

## Estado y diagnóstico

### `GET /api/status` — ambos modos

```json
{"mode":"sensor","wifi_connected":true,"ip":"192.168.1.64","ssid":"MiRed","status":"Apagado",
 "version":"3.5.0","temp_c":29.4,"cpu_mhz":80,"wifi_sleep":true,
 "espnow_mode":"automatico","espnow_active":false,"espnow_pairing":false,"espnow_peers":true,
 "rssi":-55,"uptime_s":818,"heap":171320,"reset_reason":3}
```

| Campo | Significado |
|---|---|
| `status` | Pantalla OLED `Encendido` / `Apagado` |
| `temp_c` | Sensor de temperatura interno del ESP32. **Absoluto impreciso**: el desfase es propio de cada chip y en una unidad llegó a +37 °C. Sirve solo para comparar tendencias |
| `wifi_sleep` | `true` = modem sleep activo (ahorro). `false` en un receptor con ESP-NOW encendido o durante el emparejamiento |
| `espnow_mode` | `apagado`, `manual` o `automatico` |
| `espnow_active` / `espnow_pairing` / `espnow_peers` | ESP-NOW encendido ahora / ventana de emparejamiento abierta / hay unidades emparejadas |
| `reset_reason` | `esp_reset_reason()`: 1 = encendido, 3 = software (reinicio/OTA), 4 = pánico, 5–7 = watchdog, 9 = brownout |

Desde 3.5.0, `espnow_discovery` se reemplaza por `espnow_mode`, `espnow_active` y `espnow_pairing`.

En modo portal devuelve `{"mode":"portal","ap_active":true,"ap_ip":"192.168.1.1",...}`.

## Sensor

### `GET /api/sensor-data` — sensor

```json
{"litros":274.4,"distancia":71.9,"porcentaje":27,"estadoSensor":"Conectado","sensorEstable":true,
 "readingId":23,"time":"00:11:29.252","pumpActive":false,"installationMode":false,
 "displaySleeping":true,"autoSleepEnabled":true,"timestamp":2892252}
```

- `estadoSensor`: `Conectado`, `Inestable` o `Lleno (seguridad)`; sin lectura válida es `Error`, con valores en 0.
- `readingId` sube con cada lectura real: el dashboard lo usa para no duplicar entradas.
- `pumpActive` indica que está activo el modo llenado, ya sea forzado o por comando de HA.

### `GET /api/last-readings` — sensor

Las muestras RAW de la última medición con filtro sigma:

```json
{"id":1,"n":20,"raw":[68.0,71.7,70.4,-1.0,...],"f":"OOOOOXEOOOOOOOOOOOOO",
 "mean":74.53,"std":6.966,"surv":18,"avg":73.01,"rt":1,"rr":0}
```

`f` tiene un carácter por muestra:

| Carácter | Significado |
|---|---|
| `O` | Aceptada |
| `E` | Sin eco |
| `S` | Rechazada por spike guard (>30 cm de la última válida) |
| `X` | Rechazada por sigma |

`rt` es el número de muestras sin eco que se reintentaron y `rr` las que se recuperaron en el reintento. Ver [[Sensor y filtro sigma|Sensor-y-Filtro-Sigma]].

### `GET /api/sensor-history` — sensor

Las últimas 60 lecturas en orden cronológico. `t` es epoch Unix (0 sin NTP); `s` es el estado, truncado a 11 caracteres.

```json
{"count":60,"entries":[{"t":1792456025,"l":873.8,"d":12.4,"p":89.2,"s":"OK"}, ...]}
```

### `GET /api/sensor/config` — ambos modos

```json
{"tank_height":98.36,"tank_capacity":1000,"min_distance":2,"max_distance":400,"container_type":2,
 "sensor_model":1,"sensor_model_name":"HC-SR04","normal_interval":120,"adaptive_interval":false,
 "filling_interval":30,"filling_threshold":3,"auto_geo_location":true,"timezone":"America/Mexico_City",
 "show_datetime":true,"sigma_samples":20,"sigma_delay_ms":300,"sigma_threshold":1.5,"sigma_min_valid":10,
 "success":true,"sensor_models":[{"id":0,"name":"JSN-SR04T","min":20,"max":600,"waterproof":true}, ...]}
```

### `POST /api/sensor/config` — ambos modos

Body JSON; todos los campos son opcionales. Los valores fuera de rango se ignoran sin dar error.

| Campo | Rango efectivo | Descripción |
|---|---|---|
| `tank_height` | 0–1000 cm | Distancia del sensor al fondo (`maxHeight`) |
| `tank_capacity` | 0–100 000 L | Capacidad |
| `min_distance` | 0–100 cm | Distancia con el contenedor lleno (zona ciega) |
| `max_distance` | 0–1000 cm | Alcance máximo |
| `sensor_model` | 0–6 | 0 JSN-SR04T, 1 HC-SR04, 2 AJ-SR04M, 3 US-100, 4 A02YYUW, 5 DYP-ME007, 6 personalizado. Aplica `min`/`max` del modelo |
| `container_type` | 0–n | Forma para el dibujo SVG |
| `normal_interval` | 15–300 s | Intervalo normal |
| `filling_interval` | 5–10 s | Intervalo al llenar (la API acepta 3–10, la configuración exige ≥5) |
| `draining_interval` | 3–60 s | Intervalo al vaciar |
| `filling_threshold` | 2–5 lecturas | Ventana corta de detección de flujo |
| `adaptive_interval` | bool | Detección de llenado/vaciado. Sin `normal_interval` en el mismo request aplica valores automáticos |
| `timezone` | IANA o POSIX | Se aplica en caliente. Ver [[Configuración|Configuracion]] |
| `show_datetime` | bool | Fecha y hora en la OLED |
| `sigma_samples` | 5–30 | Muestras por lectura |
| `sigma_delay_ms` | 10–500 | Pausa entre muestras |
| `sigma_threshold` | 1.0–3.0 | k del filtro μ ± kσ |
| `sigma_min_valid` | 3–20 | Supervivientes mínimos |

### `POST /api/calibrate-bottom` — sensor

Con el contenedor **vacío**, guarda la última distancia válida como `tank_height`.
Responde `{"success":true,"distance":98.4,"previousMaxHeight":97.0,...}`.

### `POST /api/installation-mode` — sensor (toggle)

Alterna el modo instalación, pensado para montar el sensor:

- Mide la **distancia cruda** ~1 vez por segundo: mediana de 5 muestras rápidas, sin spike guard, sigma ni estabilidad.
- No calcula litros, no detecta flujo y no publica a MQTT.
- Mientras está activo, `GET /api/sensor-data` reporta solo `distancia`, con `estadoSensor` en `Esperando`, `Instalacion` o `Sin eco`.
- `POST /api/calibrate-bottom` usa la distancia cruda actual.
- Al salir, borra el estado del filtro y hace una lectura normal de inmediato.

Responde `{"installationMode":true,...}`. La página `/instalacion` usa estos mismos endpoints.

## Pantalla

| Endpoint | Acción |
|---|---|
| `POST /api/toggle-display` | Enciende o apaga la OLED. Al apagar hay una cuenta atrás de 3 s |
| `GET /api/auto-sleep` | `{"autoSleepEnabled":true}` |
| `POST /api/auto-sleep` | Alterna el auto-apagado |

## MQTT

### `GET /api/mqtt/config`

```json
{"success":true,"brokerHost":"192.168.1.70","brokerPort":1883,"username":"esp32","password":"",
 "hasPassword":true,"deviceName":"Sensor Nivel Agua","enabled":true,"configured":true,
 "connected":true,"status":"Conectado"}
```

Desde 3.4.0 la contraseña **nunca** se devuelve. `status` puede ser `Conectado`, `Desconectado`, `Reintentando (cada 60s)`, `Deshabilitado`, `Sin configurar` o `No inicializado`.

### `POST /api/mqtt/config`

Campos: `brokerHost`, `brokerPort`, `username`, `password`, `deviceName` y `enabled`. Si `password` llega **vacía, se conserva** la guardada. El cambio se aplica en caliente en la tarea MQTT, sin reiniciar.

## ESP-NOW

Modos, roles, emparejamiento y seguridad en [[ESP-NOW]]. Los cambios de configuración se aplican en el loop principal en el siguiente segundo.

| Endpoint | Body / parámetros | Descripción |
|---|---|---|
| `GET /api/esp-now/status` | — | Estado completo (abajo). Nunca incluye la clave |
| `GET /api/esp-now/info` | — | Versión, hostname, uptime y heap |
| `POST /api/esp-now/configure` | `{"mode":"automatico","role":"emisor","key":"...","sensorName":"Azotea"}` | Todos los campos son opcionales. `mode`: `apagado`, `manual` o `automatico`. `role`: `emisor` o `receptor` (también `slave` / `master`). `key`: de 8 a 64 caracteres; vacía conserva la actual. `sensorName` (o `name`): hasta 31 caracteres. Un valor inválido responde `400` |
| `POST /api/esp-now/pair` | — | Abre la **ventana de emparejamiento** de 3 min. Responde `409` si el modo es Apagado o falta la clave. `/api/esp-now/scan` es un alias |
| `POST /api/esp-now/connect` | `{"mac":"AA:BB:CC:DD:EE:FF"}` | Agrega una unidad por MAC y la guarda. Sin la misma clave, sus tramas se siguen descartando |
| `POST /api/esp-now/disconnect` | `{"mac":"..."}` | Quita una unidad y la borra de la configuración |
| `POST /api/esp-now/ping` | `{"mac":"..."}` | Envía un PING autenticado. `503` si ESP-NOW está apagado |
| `POST /api/esp-now/test` | `?kind=ping` (defecto), `replay`, `badkey` | Pruebas de filtrado: la otra unidad debe contar `replay` en `rx_replay` y `badkey` en `rx_bad_auth` |
| `POST /api/esp-now/test` | `?kind=wifioff&s=N` (60–1800 s) | Caída de WiFi simulada: desconecta del router y bloquea los reintentos N segundos, para probar el respaldo Automático. La unidad no responde por HTTP mientras dura |
| `POST /api/esp-now/reset` | — | Reinicializa ESP-NOW en el siguiente segundo |
| `GET /multi-sensor-data` | — | Tinacos remotos (`slaves[]`: nombre, %, litros, distancia, RSSI, MAC y `online` / `warning` / `offline`) |

### `GET /api/esp-now/status`

```json
{"esp_now_enabled":false,"active":false,"mode":"automatico","role":"receptor","name":"Laboratorio",
 "key_set":true,"fallback":false,"radio_awake":false,"pairing":false,"pairing_remaining_s":0,
 "mac_address":"AA:BB:CC:DD:EE:01","channel":10,"saved_channel":10,"wifi_connected":true,
 "wifi_lost_s":0,"wifi_retry_paced":false,"wifi_mode":"STA","connected_peers":0,
 "packets_sent":0,"packets_received":0,"last_activity":818474,
 "peers":[{"mac":"AA:BB:CC:DD:EE:02","name":"Azotea","role":"emisor","last_seen_s":-1,"rx":0}],
 "remote":[],
 "stats":{"rx_ok":0,"rx_bad_auth":0,"rx_replay":0,"rx_unknown":0,"rx_malformed":0,
          "rx_dropped":0,"tx_ok":0,"tx_fail":0}}
```

| Campo | Significado |
|---|---|
| `active` | ESP-NOW encendido ahora (según el modo y el WiFi) |
| `key_set` | Hay clave guardada. La clave nunca se devuelve |
| `fallback` | Automático encendió ESP-NOW porque falta el WiFi |
| `radio_awake` | La radio está despierta para recibir (receptor activo o emparejamiento) |
| `saved_channel` | Último canal del router, usado sin WiFi |
| `wifi_lost_s` / `wifi_retry_paced` | Segundos sin WiFi / reintentos al router espaciados cada 60 s para no salir del canal |
| `peers[]` | Unidades emparejadas. `last_seen_s` = −1 si no ha llegado ninguna trama desde el arranque |
| `remote[]` | Lecturas vigentes de los tinacos remotos |
| `stats` | Tramas aceptadas y descartadas por motivo; envíos con y sin ACK |

## Sistema

| Endpoint | Modo | Descripción |
|---|---|---|
| `POST /api/restart` | ambos | Reinicia; si hay redes guardadas, fuerza el arranque normal |
| `POST /api/save-and-restart` | ambos | Guarda la configuración y reinicia en modo normal |
| `POST /api/reset-wifi` | ambos | Borra las redes WiFi y reinicia en modo portal |
| `POST /api/factory-reset` | ambos | Restaura **toda** la configuración por defecto y reinicia en modo portal |

## Solo en modo portal

| Endpoint | Descripción |
|---|---|
| `GET /scan-wifi`, `GET /wifi-results` | Escaneo de redes (asíncrono) |
| `POST /api/wifi/add` | `{"ssid":"...","password":"...","make_default":true}` |
| `GET /api/wifi/saved` | Redes guardadas (sin contraseñas) |
| `POST /api/wifi/default`, `POST /api/wifi/remove` | `{"ssid":"..."}` |
| `GET/POST /api/ap/config` | `ap_ssid`, `ap_password`, `hostname` |
| `POST /api/system/config` | `auto_sleep_time` (segundos) |
| `POST /api/config/save-all` | Guarda todo |
| `/generate_204`, `/gen_204`, `/hotspot-detect.html` | Detección de portal cautivo (Android/iOS) |

## Páginas y servicios

| Ruta | Descripción |
|---|---|
| `/` | Dashboard (modo sensor) o portal (modo AP) |
| `/espnow` | ESP-NOW: estado, modo, rol, nombre, clave, Emparejar, unidades emparejadas, tinacos remotos, contadores y pruebas. Embebida en el firmware |
| `/espnow-manager` | Redirige a `/espnow` (desde 3.5.0) |
| `/espnow_dashboard` | Dashboard multi-sensor (LittleFS) |
| `/instalacion` | Modo instalación: distancia cruda grande a ~1 lectura/s, registro, botones para activar/salir y calibrar el fondo. Embebida en el firmware |
| `/update` | ElegantOTA. API: `GET /ota/start?mode=fr&hash=<md5>` y `POST /ota/upload` (multipart `file`) |
| `/webserial` | Consola remota. Ver [[Configuración|Configuracion]] |
