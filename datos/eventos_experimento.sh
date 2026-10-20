#!/usr/bin/env bash
# Secuencia de eventos del experimento de consumo (la grabación la hace UsbMeter oficial a 100 sps).
# No le habla al FNB58: solo dispara eventos en el ESP32 y anota cada uno con marca de tiempo epoch.
#
# Uso: IP=192.168.1.82 FW_NEW=firmware-3.4.0.bin FW_OLD=firmware-3.3.4.bin bash eventos_experimento.sh
# Probado en Git Bash (Windows). En Windows, curl necesita rutas nativas para -F file=@ (cygpath -w).
set -u
IP="${IP:-192.168.1.82}"
FW_NEW="${FW_NEW:-firmware-3.4.0.bin}"
FW_OLD="${FW_OLD:-firmware-3.3.4.bin}"
OUT="eventos.csv"
echo "t_s,event" > "$OUT"
ev() { echo "$(date +%s.%3N),$1" >> "$OUT"; echo "$(date +%T) $1"; }
at() { local target; target=$(awk -v a="$T0" -v b="$1" 'BEGIN{printf "%.3f", a+b}')
       while awk -v n="$(date +%s.%3N)" -v t="$target" 'BEGIN{exit !(n<t)}'; do sleep 0.2; done; }
native() { command -v cygpath >/dev/null && cygpath -w "$1" || echo "$1"; }
ota() {  # md5 sobre stdin (md5sum antepone "\" si la ruta trae backslashes)
  local h; h=$(md5sum < "$1" | cut -d' ' -f1)
  curl -s -m 15 "http://$IP/ota/start?mode=fr&hash=$h"; echo
  curl -s -m 240 -F "file=@$(native "$1");filename=firmware.bin;type=application/octet-stream" "http://$IP/ota/upload"; echo; }
wait_up() { for i in $(seq 1 60); do curl -s -m 3 "http://$IP/api/status" >/dev/null && return 0; sleep 2; done; return 1; }

T0=$(date +%s.%3N); ev "inicio_eventos"
# ---- Fase A: firmware nuevo ----
at 5;   ev "reinicio";      curl -s -m 5 -X POST http://$IP/api/restart >/dev/null
at 215; ev "ping_icmp";     ping -c 5 $IP >/dev/null 2>&1 || ping -n 5 $IP >/dev/null
at 225; ev "http_get_x5";   for i in 1 2 3 4 5; do curl -s -m 5 http://$IP/api/sensor-data >/dev/null; sleep 1; done
at 235; ev "oled_on";       curl -s -m 5 -X POST http://$IP/api/toggle-display >/dev/null
at 250; ev "oled_off";      curl -s -m 10 -X POST http://$IP/api/toggle-display >/dev/null
at 265; ev "espnow_scan";   curl -s -m 5 -X POST http://$IP/api/esp-now/scan >/dev/null
at 330; curl -s -m 8 http://$IP/api/sensor-history > historial_nuevo.json; ev "fin_fase_nuevo"
# ---- Fase B: firmware anterior ----
ev "ota_old_inicio"; ota "$FW_OLD"; ev "ota_old_fin"
sleep 8; wait_up
curl -s -m 5 http://$IP/api/status | grep -q '"version"' && { echo "el OTA no se aplicó"; exit 1; }
ev "old_arriba"
sleep 5; ev "reinicio_old"; curl -s -m 5 -X POST http://$IP/api/restart >/dev/null
sleep 10; wait_up
T0=$(date +%s.%3N)
at 150; ev "ping_icmp_old";   ping -c 5 $IP >/dev/null 2>&1 || ping -n 5 $IP >/dev/null
at 160; ev "http_get_x5_old"; for i in 1 2 3 4 5; do curl -s -m 5 http://$IP/api/sensor-data >/dev/null; sleep 1; done
at 175; curl -s -m 8 http://$IP/api/sensor-history > historial_viejo.json; ev "fin_fase_viejo"
# ---- Fase C: regreso al firmware nuevo ----
ev "ota_new_inicio"; ota "$FW_NEW"; ev "ota_new_fin"
sleep 3; curl -s -m 5 -X POST http://$IP/api/restart >/dev/null   # <3.4.0 no se reinicia solo tras OTA
sleep 10; wait_up; ev "nuevo_arriba"
sleep 20; ev "fin_eventos"
