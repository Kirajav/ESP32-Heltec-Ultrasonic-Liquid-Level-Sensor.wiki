# MQTT y Home Assistant

Integración **local** con un broker MQTT (por ejemplo, el add-on Mosquitto de Home Assistant), sin nube. Usa `PubSubClient` sin TLS en una tarea FreeRTOS propia (`HA_MQTT`, Core 0), así que la conexión no bloquea el loop principal.

## Configuración

Se configura desde el dashboard o el portal: IP del broker, puerto (1883), usuario, contraseña y nombre del dispositivo. También por API, con `POST /api/mqtt/config` (ver [[API REST|API-REST]]).

- **Reconexión:** si se pierde el broker (por ejemplo, al reiniciar HA), reintenta con backoff de 5 s, 10 s, … hasta **60 s**, de forma indefinida. Antes de 3.4.0 se rendía tras 10 intentos.
- **Last Will:** si el ESP32 desaparece, el broker publica `offline` en el topic de disponibilidad.
- **Keepalive** de 60 s y buffer de 1024 bytes para los payloads de discovery.

## Topics

`{mac}` es la MAC del ESP32 en minúsculas y sin separadores (por ejemplo, `30aea44c50f4`).

| Topic | Dirección | Retain | Contenido |
|---|---|---|---|
| `nivel_tinaco/{mac}/state` | ESP32 → HA | no | JSON con los datos (abajo), publicado en cada lectura |
| `nivel_tinaco/{mac}/status` | ESP32 → HA | sí | `online` / `offline` (LWT) |
| `nivel_tinaco/{mac}/cmd` | HA → ESP32 | — | `FILLING_ON` / `FILLING_OFF` (también acepta `ON` / `OFF`) |
| `nivel_tinaco/{mac}/pump_state` | ESP32 → HA | sí | `ON` / `OFF`; vale `OFF` al conectar |
| `homeassistant/<component>/nivel_tinaco_{mac}_<obj>/config` | ESP32 → HA | sí | Auto-Discovery |
| `nivel_tinaco/{mac_remota}/espnow/state` | receptor → HA | no | Lectura de un tinaco remoto recibida por ESP-NOW (desde 3.5.0): `{"litros":"...","porcentaje":"...","distancia_cm":"..."}` |

### Payload de `state`

```json
{"litros":"896.1","porcentaje":"89.6","distancia_cm":"12.0","alerta_baja":"false","llenando":"false",
 "sensor_estable":"true","modo_instalacion":"false","rssi":-51,"uptime":2892}
```

## Entidades (Auto-Discovery)

Todas se agrupan en un solo dispositivo con el nombre configurado.

| Entidad | Tipo | Unidad / clase | Origen |
|---|---|---|---|
| Litros de Agua | `sensor` | L · `volume_storage` | `litros` |
| Nivel (%) | `sensor` | % | `porcentaje` |
| Distancia | `sensor` | cm · `distance` | `distancia_cm` |
| Agua Baja | `binary_sensor` | `problem` | `porcentaje < 20` |
| Llenando | `binary_sensor` | — | detección de flujo o modo llenado |
| Sensor Inestable | `binary_sensor` | `problem` | inverso de `sensor_estable` (ecos falsos) |
| Modo Instalacion | `binary_sensor` | — | `modo_instalacion` |
| Señal WiFi | `sensor` | dBm · `signal_strength` | `rssi` |
| Bomba de Agua | `switch` | — | `cmd` / `pump_state` |

### Tinacos remotos (ESP-NOW, desde 3.5.0)

Un **receptor** ESP-NOW en modo **Manual** y con WiFi publica cada tinaco remoto como un dispositivo aparte, `<nombre> (ESP-NOW)`, enlazado al receptor (`via_device`). Tiene tres entidades: Litros de Agua, Nivel (%) y Distancia, que leen `nivel_tinaco/{mac_remota}/espnow/state`.

- Usan la disponibilidad del receptor y `expire_after` de 15 min: si dejan de llegar lecturas, pasan a no disponibles.
- El discovery se publica una vez por conexión y por unidad remota.

Ver [[ESP-NOW]].

## Switch "Bomba de Agua"

El switch no mueve ningún relé desde el ESP32. Le avisa al sensor que la bomba está encendida para que **mida más seguido** mientras se llena el tinaco:

- `FILLING_ON` activa el modo llenado: usa el intervalo de llenado y publica `pump_state = ON`. Si en 2 minutos no detecta que el nivel suba, el modo se desactiva solo.
- `FILLING_OFF` vuelve al intervalo normal.

Ejemplo de automatización: vincular un smart plug que alimenta la bomba con este switch.

```yaml
automation:
  - alias: "Tinaco: medir rápido mientras la bomba está encendida"
    trigger:
      - platform: state
        entity_id: switch.bomba_tinaco_plug
    action:
      - service: "switch.turn_{{ trigger.to_state.state }}"
        target:
          entity_id: switch.sensor_nivel_agua_bomba_de_agua
```

## Comprobar desde la línea de comandos

```bash
mosquitto_sub -h 192.168.1.70 -u esp32 -P '***' -t 'nivel_tinaco/#' -v
mosquitto_pub -h 192.168.1.70 -u esp32 -P '***' -t 'nivel_tinaco/30aea44c50f4/cmd' -m FILLING_ON
```
