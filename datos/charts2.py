"""Gráficas desde la grabación oficial (UsbMeter .cfn → CSV) + eventos con marca de tiempo.

Alineación: el reloj de la grabación es relativo a su inicio. Se ancla con el primer
reinicio ("reinicio"): el reset del ESP32 produce un bajón de corriente (< 35 mA) que
se busca cerca del instante esperado. Los demás reinicios sirven para validar el ancla.

Uso: python charts2.py evt.csv evt.events.csv evt.new.history.json evt.old.history.json salida/
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from charts import Plot, stats, STYLE  # noqa: E402

rows_rel = [(float(r["t_rel_s"]), float(r["voltage_V"]), float(r["current_A"]))
            for r in csv.DictReader(open(sys.argv[1]))]
events = [(float(r["t_s"]), r["event"]) for r in csv.DictReader(open(sys.argv[2]))]
hist_new = [e["t"] for e in json.load(open(sys.argv[3]))["entries"]]
hist_old = [e["t"] for e in json.load(open(sys.argv[4]))["entries"]] if os.path.exists(sys.argv[4]) else []
out = sys.argv[5]
os.makedirs(out, exist_ok=True)
E = {}
for t, e in events:
    E.setdefault(e, t)


def dips(rows, thr=0.035, gap=3.0):
    """Instantes (relativos) donde la corriente cae bajo thr: resets del ESP32."""
    res, last = [], -1e9
    for t, _, a in rows:
        if a < thr and t - last > gap:
            res.append(t)
            last = t
        elif a < thr:
            last = t
    return res


d = dips(rows_rel)
# Ancla: el primer bajón tras el inicio corresponde a "reinicio"
anchor_rel = d[0]
offset = E["reinicio"] + 0.3 - anchor_rel       # epoch = t_rel + offset
rows = [(t + offset, v, a) for t, v, a in rows_rel]  # epoch
print("bajones (s rel):", [round(x, 1) for x in d])
print("validación ancla (evento → bajón más cercano, Δs):")
for name in ("reinicio", "reinicio_extra_3.4.0", "ota_old_fallido2_reinicio_3.4.0", "ota_old_fin", "reinicio_old", "ota_new_fin", "nuevo_arriba"):
    if name in E:
        near = min(d, key=lambda x: abs(x + offset - E[name]))
        print(f"  {name:34s} Δ={near + offset - E[name]:+6.1f}")


def rel(t0, a, b):
    return [(t - t0, c) for t, _, c in rows if t0 + a <= t <= t0 + b]


def S(t0, a, b):
    return stats([(t - t0, v, c) for t, v, c in rows], a, b)


R = E["reinicio"]
def movmean(t0, a, b, w=1.0):
    pts = [(t - t0, c) for t, _, c in rows if t0 + a <= t <= t0 + b]
    out, acc, j = [], 0.0, 0
    for i, (t, c) in enumerate(pts):
        acc += c
        while pts[j][0] < t - w:
            acc -= pts[j][1]; j += 1
        out.append((t - w / 2, acc / (i - j + 1)))
    return out
TEND = next(t for t, c in movmean(R, 150, 260) if c < 0.09)  # cierre de la ventana ESP-NOW
reads_new = [h - R for h in hist_new if 0 < h - R < E["fin_fase_nuevo"] - R]
Rold = E["reinicio_old"]
reads_old = [h - Rold for h in hist_old if 0 < h - Rold < 400]
YMAX = 0.25

seg = {}
seg["arranque, primeros 12 s"] = S(R, 0, 12)
r1 = reads_new[0] if reads_new else 20
idle_on = (r1 + 3, r1 + 60)                       # ventana ESP-NOW abierta (radio despierta)
seg["reposo, radio despierta (descubrimiento ESP-NOW)"] = S(R, *idle_on)
idle_sleep = (TEND + 2, E["ping_icmp"] - R - 2)
seg["reposo, modem sleep"] = S(R, *idle_sleep)
rR = reads_new[1] if len(reads_new) > 1 else r1
seg["lectura del sensor (20 muestras, radio despierta)"] = S(R, rR - 8, rR - 2)
seg["OLED encendida"] = S(R, E["oled_on"] - R + 1.5, E["oled_off"] - R - 0.5)
seg["escaneo ESP-NOW (radio despierta)"] = S(R, E["espnow_scan"] - R + 2, E["fin_fase_nuevo"] - R - 1)
old_idle = (60, 140)
seg_old = S(Rold, *old_idle)
seg_old_boot = S(Rold, 0, 12)
with open(os.path.join(out, "estadisticas.json"), "w", encoding="utf-8") as f:
    json.dump({"nuevo": seg, "viejo_reposo": seg_old, "viejo_arranque": seg_old_boot,
               "lecturas_nuevo_s": reads_new, "lecturas_viejo_s": reads_old,
               "eventos_rel_reinicio": {k: round(v - R, 2) for k, v in E.items()}},
              f, indent=1, ensure_ascii=False)

LBL = {"ping_icmp": "ping ×5", "http_get_x5": "HTTP GET ×5", "oled_on": "OLED on",
       "oled_off": "OLED off", "espnow_scan": "Escanear ESP-NOW"}

# 1. Perfil completo de la fase 3.4.0
end = E["fin_fase_nuevo"] - R
p = Plot(960, 380, -3, end, 0, YMAX, "Firmware 3.4.0: corriente durante 5.5 minutos",
         "FNIRSI FNB58 + UsbMeter a 100 muestras/s, 5.2 V. Banda = mín–máx por columna; línea = promedio")
p.axes("Segundos desde el reinicio")
p.band(0, TEND, "radio despierta: ventana de descubrimiento ESP-NOW (3 min)")
p.band(E["espnow_scan"] - R, end, "radio despierta")
p.envelope([(t - R, v, c) for t, v, c in rows if R - 3 <= t <= R + end], 900)
p.event(0, "reinicio")
for i, (k, lab) in enumerate(LBL.items()):
    p.event(E[k] - R, lab, row=i % 3)
for r in reads_new:
    p.event(r - 8, "lectura", row=3)
p.save(os.path.join(out, "perfil_completo.svg"))

# 2. Arranque
p = Plot(960, 320, -1, 30, 0, YMAX, "Arranque: reset, splash OLED, WiFi, NTP y primera lectura",
         "Firmware 3.4.0, 100 muestras/s")
p.axes("Segundos desde el reinicio")
p.line(rel(R, -1, 30))
p.event(0, "POST /api/restart")
if reads_new:
    p.event(r1 - 8, "lectura (20 disparos)", row=1)
p.save(os.path.join(out, "zoom_arranque.svg"))

# 3. Lectura del sensor (preferir una con modem sleep si existe)
r = rR
p = Plot(960, 320, r - 10, r, 0.115, 0.150, "Una lectura del HC-SR04: 20 disparos cada 300 ms",
         "Radio despierta (ventana ESP-NOW). Cada disparo suma ~10–15 mA durante milisegundos: la lectura apenas mueve el promedio")
p.axes("Segundos desde el reinicio", xfmt="{:.0f}", yfmt="{:.3f}")
p.line(rel(R, r - 10, r))
p.event(r - 8, "inicio de la lectura")
p.save(os.path.join(out, "zoom_lectura_sensor.svg"))

# 4. Modem sleep (3 s)
a0 = idle_sleep[0] + 4
p = Plot(960, 320, a0, a0 + 3, 0, YMAX, "Reposo con modem sleep: la radio despierta en cada beacon del router",
         "Base 0.048 A; cada 0.31 s (DTIM 3 × 102.4 ms) la radio despierta 20–110 ms a 0.12 A: 15 % del tiempo → promedio 0.059 A")
p.axes("Segundos desde el reinicio", xfmt="{:.1f}")
p.line(rel(R, a0, a0 + 3))
p.save(os.path.join(out, "zoom_modem_sleep.svg"))

# 5. Transición radio despierta → modem sleep (cierre de la ventana ESP-NOW)
p = Plot(960, 320, TEND - 20, TEND + 10, 0, YMAX, "Fin de la ventana de descubrimiento ESP-NOW: la radio pasa a modem sleep",
         "La meseta de ~0.12 A (RX continuo) cae a la base de ~0.04 A con picos por beacon")
p.axes("Segundos desde el reinicio")
p.line(rel(R, TEND - 20, TEND + 10))
p.event(TEND, f"cierre de la ventana ({TEND:.0f} s)")
p.save(os.path.join(out, "zoom_transicion_modem_sleep.svg"))

# 6. Eventos de red y pantalla
b0, b1 = E["ping_icmp"] - R - 5, end
p = Plot(960, 340, b0, b1, 0, YMAX, "Ping, peticiones HTTP, pantalla OLED y escaneo ESP-NOW",
         "Banda = mín–máx; línea naranja = media de 1 s. Escanear apaga el modem sleep durante 3 min")
p.axes("Segundos desde el reinicio")
p.envelope([(t - R, v, c) for t, v, c in rows if R + b0 <= t <= R + b1], 600)
p.line(movmean(R, b0, b1), "l2")
for i, (k, lab) in enumerate(LBL.items()):
    p.event(E[k] - R, lab, row=i % 2)
p.parts.append(f'<line class="l2" x1="{p.w - 280}" x2="{p.w - 262}" y1="16" y2="16"/><text class="ann" x="{p.w - 256}" y="20">media móvil de 1 s</text>')
p.save(os.path.join(out, "zoom_eventos.svg"))

# 7. Antes vs después: 20 s de reposo con pantalla apagada
def win(t0, a):
    return [(t - (t0 + a), c) for t, _, c in rows if t0 + a <= t <= t0 + a + 20]
p = Plot(960, 340, 0, 20, 0, YMAX, "Reposo con pantalla apagada: 3.3.4 contra 3.4.0",
         "Mismo Heltec, mismo cargador, 20 s a 100 muestras/s")
p.axes("Segundos")
p.line(win(R, idle_sleep[0]), "l1")
p.line(win(Rold, old_idle[0]), "l2")
sn, so = S(R, idle_sleep[0], idle_sleep[0] + 20), S(Rold, old_idle[0], old_idle[0] + 20)
p.note(20, so["mean"] + 0.012, f"3.3.4 (antes) · promedio {so['mean']:.3f} A", "end")
p.note(20, sn["mean"] + 0.03, f"3.4.0 (después) · promedio {sn['mean']:.3f} A", "end")
lx = p.w - p.mr - 260
p.parts.append(f'<line class="l1" x1="{lx}" x2="{lx + 18}" y1="16" y2="16"/><text class="ann" x="{lx + 24}" y="20">3.4.0 (después)</text>')
p.parts.append(f'<line class="l2" x1="{lx + 130}" x2="{lx + 148}" y1="16" y2="16"/><text class="ann" x="{lx + 154}" y="20">3.3.4 (antes)</text>')
p.save(os.path.join(out, "antes_vs_despues.svg"))

# 8. Barras: promedio por estado
items = [("3.3.4 · reposo, pantalla apagada", seg_old, "bar2")] + \
        [("3.4.0 · " + k, v, "bar1") for k, v in seg.items() if v]
rowh, top, w, x0 = 34, 70, 960, 360
h = top + rowh * len(items) + 30
xmax = max(v["mean"] for _, v, _ in items) * 1.3
parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Corriente promedio por estado">',
         STYLE, f'<rect width="{w}" height="{h}" fill="var(--surface)"/>',
         '<text class="title" x="24" y="24">Corriente promedio por estado (5.2 V)</text>',
         '<text class="sub" x="24" y="42">FNIRSI FNB58 + UsbMeter, 100 muestras/s. Naranja = firmware 3.3.4; azul = 3.4.0</text>']
for i, (label, v, cls) in enumerate(items):
    y = top + i * rowh
    bw = v["mean"] / xmax * (w - x0 - 150)
    parts.append(f'<text class="ann" x="{x0 - 10}" y="{y + 16}" text-anchor="end">{label}</text>')
    parts.append(f'<rect class="{cls}" x="{x0}" y="{y + 4}" width="{bw:.1f}" height="18" rx="3"/>')
    parts.append(f'<text class="val" x="{x0 + bw + 8:.1f}" y="{y + 17}">{v["mean"]:.3f} A · {v["w"]:.2f} W</text>')
parts.append(f'<line class="axis" x1="{x0}" x2="{x0}" y1="{top}" y2="{top + rowh * len(items)}"/></svg>')
open(os.path.join(out, "promedios_por_estado.svg"), "w", encoding="utf-8").write("\n".join(parts))

print("lecturas nuevo (s):", [round(x, 1) for x in reads_new], "| viejo:", [round(x, 1) for x in reads_old])
for k, v in [("3.3.4 reposo", seg_old), ("3.3.4 arranque", seg_old_boot)] + list(seg.items()):
    if v:
        print(f"  {k:52s} prom={v['mean']:.4f} A  máx={v['max']:.4f}  p95={v['p95']:.4f}  {v['w']:.3f} W  n={v['n']}")
