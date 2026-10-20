# Desarrollo

## Entorno

- PlatformIO, `platform = espressif32@6.3.2` (Arduino-ESP32 2.0.9 / ESP-IDF 4.4), placa `heltec_wifi_kit_32`.
- `build_flags` relevantes: `-Os`, `-D CORE_DEBUG_LEVEL=0`, `-D NDEBUG`, `-D ELEGANTOTA_USE_ASYNC_WEBSERVER=1`.
- `lib_ldf_mode = deep+`; las librerías locales están en `lib/`.

```bash
pio run -e heltec_wifi_kit_32                    # compilar
pio run -e heltec_wifi_kit_32 -t upload          # flashear por USB
pio run -e heltec_wifi_kit_32 -t uploadfs        # subir LittleFS (borra la configuración)
pio device monitor -b 115200                     # consola serial
```

> En Windows, evita rutas de proyecto muy largas: con `.pio/libdeps/.../ESPAsyncWebServer@src-<hash>/src/...` se supera fácilmente el límite de 260 caracteres y la compilación falla con `No such file or directory`.

## Pipeline web

```text
data/web/<módulo>/src/*.{html,js,css}   ← solo se editan estos
        │  scripts/minify_web.py (pre-build de PlatformIO)
        ▼
data/web/<módulo>/*.{html,js,css}       minificados
data/web/<módulo>/*.gz                  gzip -9, mtime=0 (deterministas)
```

`ESPAsyncWebServer` sirve el `.gz` automáticamente. Como los `.gz` son deterministas (desde 3.4.0), solo cambian en git cuando cambia el contenido.

Módulos: `captive_portal`, `dashboard`, `esp_now` (administración) y `espnow_dashboard` (multi-sensor).

## OTA desde la línea de comandos

ElegantOTA 3 expone una API sencilla:

```bash
FW=.pio/build/heltec_wifi_kit_32/firmware.bin
IP=192.168.1.82
curl "http://$IP/ota/start?mode=fr&hash=$(md5sum $FW | cut -d' ' -f1)"
curl -F "file=@$FW" "http://$IP/ota/upload"
# Desde 3.4.0 el ESP32 se reinicia solo ~2 s después
curl "http://$IP/api/status"    # comprobar "version" y "uptime_s"
```

`mode=fs` sube una imagen LittleFS, pero **borra `/config.json`**. Si el firmware instalado es anterior a 3.4.0 no se reinicia solo; llama a `POST /api/restart`.

## Tests

| Suite | Cómo |
|---|---|
| Backend (Unity, en el ESP32) | `pio test -e heltec_test -f test_sensor_config` (y `test_network_config`, `test_app_config`, `test_display`, `test_sensor`) |
| Solo compilar | `pio test -e heltec_test --without-uploading --without-testing` |
| Frontend | Abrir `test/test_web/*.html` en el navegador |
| Servidor simulado | `cd test-server && npm install && node server.js`: sirve la web con datos falsos para trabajar sin ESP32 |

## Diagnóstico en campo

- `GET /api/status`: `reset_reason`, `heap`, `rssi`, `temp_c`, `wifi_sleep`.
- `GET /api/last-readings`: muestras RAW (ecos, spikes, sigma, reintentos).
- WebSerial: `monitor` muestra cada lectura con el detalle de las 20 muestras e `instalar` la distancia RAW continua.
- Medición de consumo: ver [[Consumo y perfil de corriente|Consumo-y-Perfil-de-Corriente]] (incluye el lector del FNB58 en Python).

## Versionado

[SemVer](https://semver.org/lang/es/) con el historial en `CHANGELOG.md` (formato Keep a Changelog). La versión del firmware está en `FIRMWARE_VERSION` (`src/AppManager.h`) y se reporta en `/api/status`.

## Contribuir

1. Haz un fork y crea una rama desde `main`.
2. Comprueba que `pio run -e heltec_wifi_kit_32` compile sin advertencias nuevas.
3. Prueba en hardware real. Si tocas el consumo, mide antes y después.
4. Actualiza `CHANGELOG.md` y la página de la wiki que corresponda.
