"""Convierte una grabación .cfn del programa oficial FNIRSI UsbMeter a CSV.

Formato observado (UsbMeter V0.0.7, canales VBUS, IBUS, CAP, NRG):
encabezado con sps, umbrales y extremos; luego registros de 5 doubles LE:
VBUS [V], IBUS [A], CAP [Ah], NRG [Wh], t [s desde el inicio].
El inicio de los registros se localiza buscando la serie t = k/sps.

Uso: python cfn2csv.py grabacion.cfn salida.csv
"""
import struct
import sys

data = open(sys.argv[1], "rb").read()
sps = struct.unpack_from("<d", data, 0)[0]
dt = 1.0 / sps
N = 5
REC = 8 * N


def t_at(off):
    return struct.unpack_from("<d", data, off + 8 * (N - 1))[0]


start = None
for off in range(16, 400):
    try:
        t0, t1, t2 = t_at(off), t_at(off + REC), t_at(off + 2 * REC)
    except struct.error:
        break
    if 0 <= t0 < 1 and abs((t1 - t0) - dt) < 1e-6 and abs((t2 - t1) - dt) < 1e-6:
        start = off
        break
if start is None:
    sys.exit("no se encontró el inicio de los registros")

rows = []
off = start
while off + REC <= len(data):
    v, i, cap, nrg, t = struct.unpack_from("<5d", data, off)
    if rows and not (0 < t - rows[-1][0] < 5):
        break
    if 0 < v < 30 and 0 <= i < 10:  # el primer "registro" alineado es parte del encabezado
        rows.append((t, v, i))
    off += REC

with open(sys.argv[2], "w") as f:
    f.write("t_rel_s,voltage_V,current_A\n")
    for t, v, i in rows:
        f.write(f"{t:.3f},{v:.5f},{i:.5f}\n")
print(f"sps={sps:g} inicio={start} registros={len(rows)} dur={rows[-1][0]:.2f}s sobrantes={len(data) - off} bytes")
