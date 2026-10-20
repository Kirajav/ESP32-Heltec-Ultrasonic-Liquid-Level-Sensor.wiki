# Configuración

Toda la configuración se guarda en `/config.json` (LittleFS) y se edita desde el **portal cautivo**, el **dashboard** o la [[API REST|API-REST]].

## Modos de arranque

| Situación | Modo |
|---|---|
| Hay redes guardadas y alguna conecta | **Sensor**: dashboard, MQTT, ESP-NOW |
| No hay redes o ninguna conecta | **Portal**: AP `ESP32: Sensor de nivel de liquido`, `http://192.168.1.1` |
| Doble reset en menos de 10 s | Portal forzado |
| `POST /api/reset-wifi` o `/api/factory-reset` | Portal en el siguiente arranque |

Si el portal pasa 5 minutos sin clientes y hay redes guardadas, el ESP32 se reinicia para reintentar (recuperación tras un corte de luz). No aplica si el portal se forzó con doble reset.

Se pueden guardar varias redes WiFi: primero intenta la predeterminada y luego las demás.

## Parámetros del contenedor

| Parámetro | Cómo obtenerlo |
|---|---|
| Altura (`tank_height`) | Distancia del sensor al **fondo**. Mejor: vacía el contenedor y usa **Calibrar fondo** |
| Distancia mínima (`min_distance`) | Distancia del sensor al nivel "lleno", nunca menor que la zona ciega del modelo |
| Capacidad (`tank_capacity`) | Litros nominales |
| Modelo de sensor | Aplica los límites mín/máx del modelo |

Los parámetros del filtro y los intervalos se explican en [[Sensor y filtro sigma|Sensor-y-Filtro-Sigma]].

## Zona horaria

El campo `timezone` acepta un nombre IANA de la tabla o directamente una regla POSIX (`"CST6"`, `"<-03>3"`, `"EST5EDT,M3.2.0,M11.1.0"`…). Por defecto es `America/Mexico_City` → `CST6`: UTC−6 sin horario de verano, abolido en México en 2022.

| IANA | POSIX |
|---|---|
| America/Mexico_City, Monterrey, Merida, Chihuahua, Bahia_Banderas | `CST6` |
| America/Matamoros, Ojinaga | `CST6CDT,M3.2.0,M11.1.0` |
| America/Cancun | `EST5` |
| America/Hermosillo, Mazatlan | `MST7` |
| America/Ciudad_Juarez | `MST7MDT,M3.2.0,M11.1.0` |
| America/Tijuana, Los_Angeles | `PST8PDT,M3.2.0,M11.1.0` |
| America/New_York | `EST5EDT,M3.2.0,M11.1.0` |
| America/Chicago | `CST6CDT,M3.2.0,M11.1.0` |
| America/Denver | `MST7MDT,M3.2.0,M11.1.0` |
| America/Phoenix | `MST7` |
| America/Guatemala | `CST6` |
| America/Bogota, Lima | `<-05>5` |
| America/Caracas | `<-04>4` |
| America/Argentina/Buenos_Aires, Sao_Paulo | `<-03>3` |
| Europe/Madrid | `CET-1CEST,M3.5.0,M10.5.0/3` |
| UTC, Etc/UTC | `UTC0` |

Servidores NTP: `pool.ntp.org`, `time.nist.gov`, `mx.pool.ntp.org`. Se resincroniza cada hora.

## Pantalla OLED y botón PRG

- Se apaga sola tras `auto_sleep_time` segundos (30 s por defecto), con una cuenta atrás de 3 s. En modo portal tarda 5 minutos.
- **PRG** (GPIO0) enciende o apaga la pantalla. Al despertar se toma una lectura nueva.
- El LED blanco (GPIO25) acompaña a la pantalla.

## WebSerial (`http://[IP]/webserial`)

| Comando | Acción |
|---|---|
| `help` | Lista de comandos |
| `status` | WiFi, IP, RSSI, heap, **temperatura interna, MHz, modem sleep**, uptime |
| `sensor` | JSON del sensor |
| `network` / `net` | IP, máscara, gateway, DNS, MAC, canal, hostname |
| `config` | Parámetros del sensor e intervalos |
| `monitor` / `mon` | Lectura cada 5 s con el detalle de las muestras (toggle) |
| `instalar` / `install` | Modo instalación: distancia cruda ~1/s en OLED, WebSerial y Serial, sin filtro ni cálculos (toggle). También en `http://[IP]/instalacion` |
| `calibrar` / `calibrate` | Guarda la última distancia como fondo (contenedor vacío) |
| `llenar` / `filling` | Fuerza el modo llenado; se desactiva solo a los 2 min (toggle) |
| `restart` / `reboot` | Reinicia |
