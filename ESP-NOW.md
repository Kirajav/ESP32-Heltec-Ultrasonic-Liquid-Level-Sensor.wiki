# ESP-NOW

Comunicación directa entre unidades (capa 2, sin router), compatible con el WiFi en modo estación. Desde **3.5.0** es **opcional y autenticada**:

- Un **emisor** (por ejemplo, la unidad de la azotea) manda su lectura.
- Un **receptor** la muestra en su OLED y en la web, y puede publicarla en Home Assistant.
- Sirve de respaldo cuando falta el WiFi (modo **Automático**) o como enlace permanente (modo **Manual**).

Todas las unidades deben tener 3.5.0 o posterior: el formato de trama cambió y las de 3.4.x se descartan.

## Modos

| Modo | Qué hace |
|---|---|
| **Automático** (por defecto) | Apagado mientras hay WiFi. Si el WiFi falta 2 min, se enciende en el último canal; al volver el WiFi se apaga |
| **Manual** | Siempre encendido (lo que hacía 3.4.x) |
| **Apagado** | ESP-NOW nunca se inicializa |

Sin clave de emparejamiento ESP-NOW no se enciende en ningún modo. Por eso actualizar desde 3.4.x no cambia nada hasta emparejar: las configs anteriores pasan a Automático sin clave.

## Roles

Con modem sleep, ESP-NOW puede **enviar** pero no **recibir**: la radio solo despierta en los beacons del router y casi nunca oye los paquetes. El rol decide quién paga ese costo:

| Rol | Radio con ESP-NOW encendido | Uso |
|---|---|---|
| **Emisor** | Conserva el modem sleep | Solo transmite su lectura. Ideal para la unidad remota |
| **Receptor** | Despierta todo el tiempo | Recibe las lecturas de los emisores. Conviene que esté conectado a un cargador |

Los antiguos `master`/`slave` se autodetectaban (todas las unidades con WiFi eran master), así que no se migran: el rol arranca como emisor. La API sigue aceptando `master` (= receptor) y `slave` (= emisor).

## Emparejamiento

1. En `http://[IP]/espnow` de cada unidad, elige modo, rol y nombre, y escribe la **misma clave de emparejamiento** (8 a 64 caracteres).
2. Pulsa **Emparejar** en las dos con menos de 3 minutos de diferencia. Durante la ventana:
   - la radio queda despierta;
   - cada unidad difunde un `HELLO` cada 3 s y responde con `HELLO_ACK` unicast;
   - solo se agregan unidades cuyo `HELLO` lleve la firma de la misma clave.
3. Las unidades emparejadas, con su nombre y rol, se guardan en `/config.json` y sobreviven a los reinicios. Se quitan desde la página o con `POST /api/esp-now/disconnect`.

Fuera de la ventana no se agrega ninguna unidad nueva. En 3.4.x la ventana se abría sola en cada arranque y cualquier remitente quedaba como peer.

## Seguridad

Hasta 3.4.2 no había protección: `encrypt=false`, el tipo de mensaje se distinguía solo por el tamaño y cualquier ESP32 cercano, con cualquier firmware, podía inyectar tinacos falsos y desactivar el ahorro de energía.

Desde 3.5.0 cada trama va **firmada**:

```text
[cabecera 8 B: 'T' 'K' · versión 1 · tipo · secuencia uint32][payload][etiqueta 12 B]

clave_hmac = SHA256("TinacoESPNOW/v1|" + clave de emparejamiento)
etiqueta   = HMAC-SHA256(clave_hmac, MAC de origen + cabecera + payload), truncado a 12 bytes
```

| Tipo | Valor | Uso |
|---|---|---|
| `HELLO` | 1 | Broadcast durante el emparejamiento (rol, ID, nombre) |
| `HELLO_ACK` | 2 | Respuesta unicast al `HELLO` |
| `SENSOR` | 3 | Lectura del tinaco local |
| `PING` / `PONG` | 4 / 5 | Prueba de enlace |

**Se descartan:**

- tramas de MACs no emparejadas (fuera de la ventana);
- tramas con HMAC incorrecto (otra clave o trama alterada);
- repeticiones. La secuencia es `(época de arranque << 16) | contador`: la época se guarda en NVS, así que la secuencia crece también entre reinicios.

Los contadores de `/api/esp-now/status` → `stats` (`rx_ok`, `rx_bad_auth`, `rx_replay`, `rx_unknown`, `rx_malformed`, `rx_dropped`, `tx_ok`, `tx_fail`) permiten verificarlo. `POST /api/esp-now/test?kind=replay` y `?kind=badkey` mandan, desde una unidad, una trama repetida o firmada con otra clave, que la otra debe contar como rechazada.

**Lo que no hace:**

- **No cifra.** El HMAC autentica, pero el contenido (nivel, litros, nombre) viaja en claro y cualquiera en el mismo canal puede leerlo.
- Por ESP-NOW **nunca** viajan credenciales WiFi ni MQTT: solo identidad, rol y lecturas.
- La clave **nunca** se devuelve por la API (solo `key_set`). Enviarla vacía conserva la actual, igual que la contraseña MQTT.

## Qué hace el receptor con las lecturas

El emisor envía su lectura después de cada medición, en unicast con ACK a cada unidad emparejada. El payload lleva ID, nombre, porcentaje, distancia, litros, RSSI y banderas (lectura válida, llenando, estable).

| Dónde | Qué muestra |
|---|---|
| **OLED** | La línea inferior alterna cada 4 s entre la hora/WiFi y cada tinaco remoto (`Azotea 85% 1100L`). El título muestra `[E]` o `[R]` mientras ESP-NOW está encendido |
| **Home Assistant** | En modo Manual con WiFi, cada tinaco remoto aparece como dispositivo aparte, `<nombre> (ESP-NOW)`. Ver [[MQTT y Home Assistant|MQTT-y-Home-Assistant]] |
| **Web** | `/espnow` (tinacos remotos) y `/multi-sensor-data` |

Una lectura remota se considera vigente 10 min; en Home Assistant expira a los 15 min.

## Canal y respaldo sin WiFi

ESP-NOW solo funciona entre radios **en el mismo canal**. En modo estación el canal lo impone el router, así que conectar todas las unidades al mismo router lo garantiza. El firmware guarda ese canal en la configuración (`lastChannel`) cada vez que cambia.

Sin WiFi, el auto-reconnect de Arduino escanea todos los canales sin parar y rompe ESP-NOW. Con ESP-NOW encendido y el WiFi caído hace 2 min:

1. Se apaga ese escaneo continuo y la radio se queda en el último canal.
2. Se intenta el router cada 60 s, empezando el escaneo rápido por ese canal. Cada intento deja la radio unos 2 s fuera del canal.
3. Al volver el WiFi, se restaura la reconexión automática normal y, en Automático, ESP-NOW se apaga.

Si una unidad **arranca** sin router, abre el portal cautivo como antes.

**Verificado en dos unidades (emisor y receptor, en Automático):**

- Caída simulada de 7 min (`POST /api/esp-now/test?kind=wifioff&s=420`): a los 2 min se encendió ESP-NOW y el receptor mostró el tinaco remoto. Al volver el WiFi, las dos regresaron al modem sleep.
- Router desconectado de verdad (~5 min): a los ~3 min el receptor ya mostraba el tinaco remoto. Al volver el router, las dos se reconectaron solas, sin reiniciarse, y apagaron ESP-NOW.

El router reiniciado les asignó otra IP por DHCP: conviene reservarles la IP en el router.

## Costo energético

`esp_now_set_wake_window()` del IDF 4.4 solo aplica a estaciones **desconectadas**, así que no sirve para recibir en modem sleep. La única forma de recibir es tener la radio despierta.

| Estado | Radio | Corriente a 5.2 V |
|---|---|---|
| Apagado, o Automático con WiFi | modem sleep | 0.059 A (promedio grabado, mismo estado de radio en 3.4.0) |
| Emisor con ESP-NOW encendido | modem sleep: enviar no la mantiene despierta | ≈0.05 A en la pantalla del FNB58 (la base del modem sleep) |
| Receptor con ESP-NOW encendido | despierta | ≈0.125 A (promedio grabado de 3.4.0 con la radio despierta) |
| Ventana de emparejamiento (3 min) | despierta | ≈0.12 A en pantalla |
| 3.4.1–3.4.2 con peers (antes de 3.5.0) | despierta siempre, en las dos unidades | 0.121 A constantes en pantalla |

Las lecturas en pantalla son instantáneas: con modem sleep casi siempre muestran la base (~0.048 A), no el promedio, que incluye los despertares. Detalle medido en [[Consumo y perfil de corriente|Consumo-y-Perfil-de-Corriente]].

## Limitaciones conocidas

- El contenido no va cifrado (ver [Seguridad](#seguridad)).
- Los programas de `examples/` usan el protocolo anterior y no se entienden con 3.5.0.
- Una unidad que arranca sin router abre el portal cautivo en lugar de usar ESP-NOW.
