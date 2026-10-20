"""Gráficas SVG del perfil de corriente (FNB58) para la wiki. Solo stdlib.

Uso: python charts.py <prefijo_nuevo> <prefijo_viejo> <dir_salida>
Lee <prefijo>.current.csv, <prefijo>.events.csv, <prefijo>.history.json
"""
import csv
import json
import math
import os
import sys

STYLE = """
<style>
  svg { --surface:#fcfcfb; --ink:#0b0b0b; --ink2:#52514e; --muted:#898781;
        --grid:#e1e0d9; --axis:#c3c2b7; --s1:#2a78d6; --s2:#eb6834; --band:#f0efec; }
  @media (prefers-color-scheme: dark) {
    svg { --surface:#1a1a19; --ink:#f0efec; --ink2:#c3c2b7; --muted:#898781;
          --grid:#2c2c2a; --axis:#383835; --s1:#3987e5; --s2:#d95926; --band:#262624; }
  }
  text { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; fill: var(--ink2); }
  .title { font-size:16px; font-weight:600; fill: var(--ink); }
  .sub { font-size:12px; fill: var(--ink2); }
  .tick { font-size:11px; fill: var(--muted); font-variant-numeric: tabular-nums; }
  .ann { font-size:11px; fill: var(--ink2); }
  .val { font-size:12px; fill: var(--ink); font-variant-numeric: tabular-nums; }
  .grid { stroke: var(--grid); stroke-width:1; }
  .axis { stroke: var(--axis); stroke-width:1; }
  .evt { stroke: var(--muted); stroke-width:1; stroke-dasharray:3 3; }
  .l1 { fill:none; stroke: var(--s1); stroke-width:1.5; stroke-linejoin:round; }
  .l2 { fill:none; stroke: var(--s2); stroke-width:1.5; stroke-linejoin:round; }
  .env1 { fill: var(--s1); opacity:0.22; }
  .bar1 { fill: var(--s1); }
  .bar2 { fill: var(--s2); }
  .band { fill: var(--band); }
</style>"""


def load(prefix):
    rows = []
    with open(prefix + ".current.csv") as f:
        for r in csv.DictReader(f):
            rows.append((float(r["t_s"]), float(r["voltage_V"]), float(r["current_A"])))
    ev = []
    with open(prefix + ".events.csv") as f:
        for r in csv.DictReader(f):
            ev.append((float(r["t_s"]), r["event"]))
    hist = []
    if os.path.exists(prefix + ".history.json"):
        try:
            hist = [e["t"] for e in json.load(open(prefix + ".history.json"))["entries"]]
        except Exception:
            pass
    t0 = next(t for t, e in ev if e == "reinicio")
    rows = [(t - t0, v, a) for t, v, a in rows]
    ev = [(t - t0, e) for t, e in ev]
    hist = [t - t0 for t in hist if t - t0 > -5]
    return rows, ev, hist


def stats(rows, a, b):
    s = [x[2] for x in rows if a <= x[0] < b]
    if not s:
        return None
    s_sorted = sorted(s)
    mean = sum(s) / len(s)
    v = [x[1] for x in rows if a <= x[0] < b]
    return {"mean": mean, "min": s_sorted[0], "max": s_sorted[-1],
            "p95": s_sorted[int(0.95 * (len(s) - 1))], "n": len(s),
            "v": sum(v) / len(v), "w": mean * sum(v) / len(v)}


def nice_ticks(lo, hi, n=5):
    span = hi - lo
    step = 10 ** math.floor(math.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    t = math.ceil(lo / step) * step
    out = []
    while t <= hi + 1e-9:
        out.append(round(t, 6))
        t += step
    return out


class Plot:
    def __init__(self, w, h, x0, x1, y0, y1, title, sub, ml=64, mr=24, mt=58, mb=44):
        self.w, self.h = w, h
        self.ml, self.mr, self.mt, self.mb = ml, mr, mt, mb
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">',
                      STYLE, f'<rect width="{w}" height="{h}" fill="var(--surface)"/>',
                      f'<text class="title" x="{ml}" y="24">{title}</text>',
                      f'<text class="sub" x="{ml}" y="42">{sub}</text>']

    def X(self, x):
        return self.ml + (x - self.x0) / (self.x1 - self.x0) * (self.w - self.ml - self.mr)

    def Y(self, y):
        return self.h - self.mb - (y - self.y0) / (self.y1 - self.y0) * (self.h - self.mt - self.mb)

    def axes(self, xlabel, ylabel="Corriente (A)", yfmt="{:.2f}", xfmt="{:g}"):
        p = self.parts
        for t in nice_ticks(self.y0, self.y1, 5):
            y = self.Y(t)
            p.append(f'<line class="grid" x1="{self.ml}" x2="{self.w - self.mr}" y1="{y:.1f}" y2="{y:.1f}"/>')
            p.append(f'<text class="tick" x="{self.ml - 8}" y="{y + 4:.1f}" text-anchor="end">{yfmt.format(t)}</text>')
        for t in nice_ticks(self.x0, self.x1, 10):
            x = self.X(t)
            p.append(f'<text class="tick" x="{x:.1f}" y="{self.h - self.mb + 16}" text-anchor="middle">{xfmt.format(t)}</text>')
        p.append(f'<line class="axis" x1="{self.ml}" x2="{self.w - self.mr}" y1="{self.Y(self.y0):.1f}" y2="{self.Y(self.y0):.1f}"/>')
        p.append(f'<text class="tick" x="{(self.ml + self.w - self.mr) / 2}" y="{self.h - 8}" text-anchor="middle">{xlabel}</text>')
        p.append(f'<text class="tick" transform="translate(14,{(self.mt + self.h - self.mb) / 2}) rotate(-90)" text-anchor="middle">{ylabel}</text>')

    def band(self, a, b, label):
        xa, xb = self.X(max(a, self.x0)), self.X(min(b, self.x1))
        self.parts.insert(5, f'<rect class="band" x="{xa:.1f}" y="{self.mt}" width="{xb - xa:.1f}" height="{self.h - self.mt - self.mb}"/>'
                             f'<text class="ann" x="{xa + 4:.1f}" y="{self.h - self.mb - 6}">{label}</text>')

    def line(self, pts, cls="l1"):
        d = " ".join(f"{self.X(x):.1f},{self.Y(y):.1f}" for x, y in pts if self.x0 <= x <= self.x1)
        self.parts.append(f'<polyline class="{cls}" points="{d}"/>')

    def envelope(self, rows, buckets):
        """min/max por columna + promedio: conserva los picos en vistas largas."""
        width = (self.x1 - self.x0) / buckets
        cols = [[] for _ in range(buckets)]
        for t, _, a in rows:
            if self.x0 <= t < self.x1:
                cols[int((t - self.x0) / width)].append(a)
        top, bot, mean = [], [], []
        for i, c in enumerate(cols):
            if not c:
                continue
            x = self.x0 + (i + 0.5) * width
            top.append((x, max(c)))
            bot.append((x, min(c)))
            mean.append((x, sum(c) / len(c)))
        poly = " ".join(f"{self.X(x):.1f},{self.Y(y):.1f}" for x, y in top + bot[::-1])
        self.parts.append(f'<polygon class="env1" points="{poly}"/>')
        self.line(mean)

    def event(self, x, label, row=0):
        if not (self.x0 <= x <= self.x1):
            return
        X = self.X(x)
        self.parts.append(f'<line class="evt" x1="{X:.1f}" x2="{X:.1f}" y1="{self.mt + 4 + row * 13}" y2="{self.h - self.mb}"/>')
        self.parts.append(f'<text class="ann" x="{X + 3:.1f}" y="{self.mt + 12 + row * 13}">{label}</text>')

    def note(self, x, y, label, anchor="start"):
        self.parts.append(f'<text class="ann" x="{self.X(x):.1f}" y="{self.Y(y):.1f}" text-anchor="{anchor}">{label}</text>')

    def save(self, path):
        self.parts.append("</svg>")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.parts))


EVENT_LABELS = {"reinicio": "reinicio", "ping_icmp": "ping ×5", "http_get_x5": "HTTP GET ×5",
                "oled_on": "OLED on", "oled_off": "OLED off", "espnow_scan": "Escanear ESP-NOW"}


def main():
    new_p, old_p, out = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    new, ev, hist = load(new_p)
    old, ev_old, hist_old = load(old_p)
    evd = {e: t for t, e in ev}
    YMAX = 0.30

    # --- Segmentos (s desde el reinicio) ---
    boot_end = 12.0
    disc_open = min((t for t, _ in ev if False), default=None)
    seg = {}
    seg["arranque (0–12 s)"] = stats(new, 0, boot_end)
    reads = [h for h in hist if 0 < h < evd["fin_captura"]]
    idle_sleep = (195, evd["ping_icmp"] - 1)
    seg["reposo, modem sleep"] = stats(new, *idle_sleep)
    radio_on = (reads[0] + 3, reads[1] - 9) if len(reads) > 1 else (40, 120)
    seg["reposo, radio despierta (descubrimiento ESP-NOW)"] = stats(new, *radio_on)
    if reads:
        r = reads[0]
        seg["lectura del sensor (20 muestras HC-SR04)"] = stats(new, r - 6.6, r + 0.4)
    seg["OLED encendida"] = stats(new, evd["oled_on"] + 1.5, evd["oled_off"] - 0.5)
    old_idle = (40, 140)
    seg_old = stats(old, *old_idle)

    with open(os.path.join(out, "estadisticas.json"), "w", encoding="utf-8") as f:
        json.dump({"nuevo": seg, "viejo_reposo": seg_old, "lecturas_s": reads, "eventos": ev,
                   "eventos_viejo": ev_old}, f, indent=1, ensure_ascii=False)

    # --- 1. Perfil completo ---
    end = evd["fin_captura"]
    p = Plot(960, 380, -5, end, 0, YMAX, "Firmware 3.4.0: corriente durante 5.5 minutos",
             "FNIRSI FNB58 a 100 muestras/s, 5.2 V USB. Banda = mín–máx por columna; línea = promedio.")
    p.axes("Segundos desde el reinicio")
    if len(reads) > 1:
        p.band(reads[0] - 8, idle_sleep[0] - 15, "radio despierta: ventana de descubrimiento ESP-NOW (3 min)")
    p.band(evd["espnow_scan"], end, "radio despierta")
    p.envelope(new, 900)
    for i, (t, e) in enumerate(ev):
        if e in EVENT_LABELS:
            p.event(t, EVENT_LABELS[e], row=(i % 3))
    for r in reads:
        p.event(r - 6.6, "lectura", row=3)
    p.save(os.path.join(out, "perfil_completo.svg"))

    # --- 2. Arranque ---
    p = Plot(960, 320, -1, 35, 0, YMAX, "Arranque: reset, splash OLED, conexión WiFi, NTP y primera lectura",
             "Firmware 3.4.0, 100 muestras/s")
    p.axes("Segundos desde el reinicio")
    p.line([(t, a) for t, _, a in new if -1 <= t <= 35])
    p.event(0, "POST /api/restart")
    if reads:
        p.event(reads[0] - 6.6, "lectura (20 disparos)", row=1)
    p.save(os.path.join(out, "zoom_arranque.svg"))

    # --- 3. Lectura del sensor ---
    if reads:
        r = reads[0]
        p = Plot(960, 320, r - 8, r + 3, 0, YMAX, "Una lectura: 20 disparos del HC-SR04 cada 300 ms + publicación MQTT",
                 "Cada pico corresponde a un disparo; la radio está despierta (ventana ESP-NOW)")
        p.axes("Segundos desde el reinicio", xfmt="{:.0f}")
        p.line([(t, a) for t, _, a in new if r - 8 <= t <= r + 3])
        p.save(os.path.join(out, "zoom_lectura_sensor.svg"))

    # --- 4. Modem sleep ---
    a0 = idle_sleep[0] + 5
    p = Plot(960, 320, a0, a0 + 3, 0, YMAX, "Reposo con modem sleep: la radio despierta en cada beacon del router",
             "3 segundos a 100 muestras/s: base ~0.04 A y picos breves al recibir el beacon (DTIM)")
    p.axes("Segundos desde el reinicio", xfmt="{:.1f}")
    p.line([(t, a) for t, _, a in new if a0 <= t <= a0 + 3])
    p.save(os.path.join(out, "zoom_modem_sleep.svg"))

    # --- 5. Eventos de red y pantalla ---
    b0, b1 = evd["ping_icmp"] - 5, end
    p = Plot(960, 340, b0, b1, 0, YMAX, "Ping, peticiones HTTP, pantalla OLED y escaneo ESP-NOW",
             "Cada petición despierta la radio; la OLED suma una base fija; Escanear apaga el modem sleep")
    p.axes("Segundos desde el reinicio")
    p.line([(t, a) for t, _, a in new if b0 <= t <= b1])
    for i, (t, e) in enumerate(ev):
        if e in EVENT_LABELS and e != "reinicio":
            p.event(t, EVENT_LABELS[e], row=i % 2)
    p.save(os.path.join(out, "zoom_eventos.svg"))

    # --- 6. Antes vs después (mismo tramo de reposo, 20 s) ---
    def window(rows, a):
        return [(t - a, c) for t, _, c in rows if a <= t <= a + 20]
    p = Plot(960, 340, 0, 20, 0, YMAX, "Reposo con pantalla apagada: 3.3.4 contra 3.4.0",
             "Mismo Heltec, mismo cargador, 20 s a 100 muestras/s")
    p.axes("Segundos")
    p.line(window(new, idle_sleep[0]), "l1")
    p.line(window(old, old_idle[0]), "l2")
    sn = stats(new, idle_sleep[0], idle_sleep[0] + 20)
    so = stats(old, old_idle[0], old_idle[0] + 20)
    p.note(20, so["mean"] + 0.012, f"3.3.4 (antes) · promedio {so['mean']:.3f} A", "end")
    p.note(20, sn["mean"] + 0.025, f"3.4.0 (después) · promedio {sn['mean']:.3f} A", "end")
    # leyenda
    lx = p.w - p.mr - 260
    p.parts.append(f'<line class="l1" x1="{lx}" x2="{lx + 18}" y1="16" y2="16"/><text class="ann" x="{lx + 24}" y="20">3.4.0 (después)</text>')
    p.parts.append(f'<line class="l2" x1="{lx + 130}" x2="{lx + 148}" y1="16" y2="16"/><text class="ann" x="{lx + 154}" y="20">3.3.4 (antes)</text>')
    p.save(os.path.join(out, "antes_vs_despues.svg"))

    # --- 7. Barras: promedio por estado ---
    items = [("3.3.4 en reposo (antes)", seg_old, "bar2")] + [(k + " (3.4.0)", v, "bar1") for k, v in seg.items() if v]
    rowh, top = 34, 70
    h = top + rowh * len(items) + 40
    w = 960
    x0 = 330
    xmax = max(v["mean"] for _, v, _ in items) * 1.25
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Corriente promedio por estado">',
             STYLE, f'<rect width="{w}" height="{h}" fill="var(--surface)"/>',
             f'<text class="title" x="24" y="24">Corriente promedio por estado</text>',
             f'<text class="sub" x="24" y="42">FNB58 a 5.2 V. Naranja = firmware 3.3.4; azul = 3.4.0</text>']
    for i, (label, v, cls) in enumerate(items):
        y = top + i * rowh
        bw = v["mean"] / xmax * (w - x0 - 120)
        parts.append(f'<text class="ann" x="{x0 - 10}" y="{y + 16}" text-anchor="end">{label}</text>')
        parts.append(f'<rect class="{cls}" x="{x0}" y="{y + 4}" width="{bw:.1f}" height="18" rx="3"/>')
        parts.append(f'<text class="val" x="{x0 + bw + 8:.1f}" y="{y + 17}">{v["mean"]:.3f} A · {v["w"]:.2f} W</text>')
    parts.append(f'<line class="axis" x1="{x0}" x2="{x0}" y1="{top}" y2="{top + rowh * len(items)}"/>')
    parts.append("</svg>")
    with open(os.path.join(out, "promedios_por_estado.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    print(json.dumps({k: (round(v["mean"], 4), round(v["max"], 4)) for k, v in seg.items() if v}, ensure_ascii=False, indent=1))
    print("viejo reposo", round(seg_old["mean"], 4), round(seg_old["max"], 4))
    print("lecturas", [round(r, 1) for r in reads])


if __name__ == "__main__":
    main()
