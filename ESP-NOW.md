# ESP-NOW

Comunicación directa entre unidades (capa 2, sin router), compatible con el WiFi en modo estación. Cada unidad difunde su lectura y las demás la muestran en el dashboard multi-sensor (`/espnow_dashboard`).

## Requisito: mismo canal

ESP-NOW solo funciona entre radios **en el mismo canal**. En modo estación el canal lo impone el router, así que **conectar todas las unidades al mismo router lo garantiza**. Si están en routers distintos, deben usar el mismo canal.

## Descubrimiento (desde 3.4.0)

Antes de 3.4.0 dos unidades nunca se encontraban: cada una solo transmitía si ya conocía un peer, y solo aprendía peers al recibir algo. Desde 3.4.0:

1. Cada lectura se difunde siempre a `FF:FF:FF:FF:FF:FF`, haya peers o no.
2. **Ventana de descubrimiento de 3 minutos** al arrancar y al pulsar **Escanear** (`POST /api/esp-now/scan`). Durante la ventana:
   - la radio queda despierta (modem sleep apagado);
   - se envía un `CMD_PING` broadcast cada 5 s.
3. Quien recibe un PING responde con PONG unicast, y **ambas unidades quedan como peers**.
4. Con peers conocidos, el modem sleep se mantiene apagado para no perder paquetes.

### Cómo emparejar dos unidades

- Enciéndelas con menos de 3 minutos de diferencia; se encuentran solas en segundos.
- Si una ya llevaba tiempo encendida, pulsa **Escanear** en `http://[IP]/espnow-manager` de esa unidad (o de ambas).

## Costo energético

El modem sleep y ESP-NOW son incompatibles: con modem sleep la radio solo despierta en los beacons del router y casi nunca oye los paquetes ESP-NOW. La función `esp_now_set_wake_window()` del IDF 4.4 solo aplica a estaciones **desconectadas**, así que no sirve aquí.

| Estado | Corriente aprox. a 5 V |
|---|---|
| Sin peers, modem sleep | 0.059 A (medido) |
| Ventana de descubrimiento o con peers (radio despierta) | 0.125 A (medido): 2.1 × el reposo |

Detalle medido en [[Consumo y perfil de corriente|Consumo-y-Perfil-de-Corriente]].

## Estructuras (`ESPNowManager.h`)

El tipo de mensaje se distingue **por tamaño** del payload:

```cpp
struct SensorData {        // lectura
    uint8_t  sensorId;
    float    liquidLevel;  // %
    float    distance;     // cm
    float    liters;
    uint32_t timestamp;
    char     sensorName[32];
    uint8_t  signalStrength;
};
struct SensorCommand {     // comando
    uint8_t  targetSensorId;
    uint8_t  commandType;  // CMD_PING=1, CMD_REQUEST_DATA=2, ..., CMD_TIME_SYNC=8
    uint8_t  commandValue; // PING: 0 = request, 1 = pong
    uint32_t timestamp;
};
struct TimeSyncData {      // hora desde el master con NTP
    uint32_t masterTimestamp, localTimestamp;
    int8_t   timezoneOffset;
    bool     isNTPSynced;
    uint8_t  signalQuality;
};
```

## Roles

- **master**: con WiFi y NTP. Difunde `TimeSyncData` cada 60 s si hay peers.
- **slave**: pensado para unidades sin WiFi.

El rol se asigna solo la primera vez (master si hay SSID guardado) y desde 3.4.0 se respeta el que configures con `POST /api/esp-now/configure`.

Los peers viven en RAM: tras un reinicio se vuelven a descubrir en la ventana de arranque.

## Limitaciones conocidas

- Sin cifrado (`encrypt = false`): no transmitas datos sensibles.
- Los callbacks de recepción modifican vectores compartidos sin mutex. Funciona con pocos peers, pero es un punto a endurecer.
