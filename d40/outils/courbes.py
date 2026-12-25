#!/usr/bin/env python3
"""Tone curves of the D40's firmware B (v1.11).

Read in the code (CARTE.md §7): `0x323C22` builds the tone table of 4,096 entries
(12 bits) from byte +0x466 of the shot's settings (curve number):
  - 0 to 20 : built-in curves, set 1, data at 0x34BC56 + n × 0x7FF,
              starting values y0 = [0x34BC41 + n], y1 = [0x34BC2C + n];
  - 0x17    : custom curve (RAM buffer, or factory default 0xDB20C / 0xDC250);
  - 0x2F to 0x35: set 2, data at 0x348433 + (n − 0x2F) × 0x7FF,
              y0 = [0x34842C + n − 0x2F], y1 = [0x348425 + n − 0x2F].
Encoding (`0x324306`): 2,047 bytes, two nibbles each; y[k] = 2·y[k−1] − y[k−2] + (q − 8).
A table of signed corrections (0x33692E) is then added, entry by entry.

  courbes.py liste                  # summary of the 28 curves (points at 1/8, 1/4, 1/2…)
  courbes.py json > courbes.json    # 4,096 points per curve
  courbes.py svg > courbes.svg      # plot
  courbes.py --self-test
"""
import argparse
import json
import pathlib
import struct

ICI = pathlib.Path(__file__).resolve().parent.parent
FIRMWARE = ICI / 'firmware' / 'BD400111.bin'
BASE = 0x40000
N_OCTETS = 0x7FF


def lire(b, a, n=1):
    return b[a - BASE:a - BASE + n]


def decoder(b, donnees, y0, y1):
    y = [y0, y1]
    for o in lire(b, donnees, N_OCTETS):
        for q in (o >> 4, o & 0xF):
            y.append((2 * y[-1] - y[-2] + q - 8) & 0xFFFF)
    return y


def encoder(cible):
    """Inverse of decoder: 4,096 target values -> (y0, y1, 2,047 bytes). Greedy tracking of the
    position with a second derivative bounded to [-8, 7]; also returns the maximum difference from the target."""
    y = [int(round(cible[0])), int(round(cible[1]))]
    assert 0 <= y[0] <= 255 and 0 <= y[1] <= 255, 'the first two values must fit in one byte'
    qs = []
    for k in range(2, 4096):
        pred = 2 * y[-1] - y[-2]
        # aims at the target taking the speed into account: damps to avoid oscillations
        vise = cible[k] + (cible[k] - cible[k - 1]) - (pred - y[-1])
        q = max(-8, min(7, int(round((cible[k] - pred) * 0.6 + (vise - pred) * 0.4))))
        q = max(q, min(7, y[-1] - pred))          # never decreasing
        y.append(pred + q)
        qs.append(q + 8)
    octets = bytes((qs[i] << 4) | qs[i + 1] for i in range(0, len(qs), 2))
    ecart = max(abs(a - b) for a, b in zip(y, cible))
    return y[0], y[1], octets, ecart, y


def emplacement(n):
    """(address of the data, address of y0, address of y1) of built-in curve n."""
    if 0 <= n <= 20:
        return 0x34BC56 + n * N_OCTETS, 0x34BC41 + n, 0x34BC2C + n
    if 0x2F <= n <= 0x35:
        k = n - 0x2F
        return 0x348433 + k * N_OCTETS, 0x34842C + k, 0x348425 + k
    raise ValueError(f'no built-in curve no. {n}')


def depuis_rampe(chemin, colonne, ref, base=None):
    """12-bit curve from a gray ramp (EV around 18% gray, output 0-255).
    The gray is placed where the D40's reference curve gives the same value as the ramp's neutral
    at 0 EV: the camera's exposure is kept.
    base=None: absolute curve of the simulation (gray whites: the Fuji keeps ~6 EV above
    gray, the D40 ~3.5). base='provia': reference curve of the D40 + (simulation − provia), which
    keeps the D40's climb to white and carries over only the simulation's difference."""
    import math
    rampe = json.loads(pathlib.Path(chemin).read_text())['gris']
    il = [r['IL'] for r in rampe]
    gris_sortie = next(r['neutre'] for r in rampe if r['IL'] == 0) / 255 * 4095
    g = next(k for k in range(4096) if ref[k] >= gris_sortie) / 4095
    def val(e):
        if e <= il[0]:
            return rampe[0][colonne]
        if e >= il[-1]:
            return 255
        i = max(j for j in range(len(il)) if il[j] <= e)
        t = (e - il[i]) / (il[i + 1] - il[i])
        return rampe[i][colonne] * (1 - t) + rampe[i + 1][colonne] * t
    def v(e, col):
        nonlocal colonne
        sauve, colonne = colonne, col
        r = val(e)
        colonne = sauve
        return r
    out = [0.0]
    for k in range(1, 4096):
        e = math.log2((k / 4095) / g)
        if base is None:
            out.append(v(e, colonne) / 255 * 4095)
        else:
            out.append(ref[k] + (v(e, colonne) - v(e, base)) / 255 * 4095)
    out = [max(0.0, min(4095.0, x)) for x in out]
    for k in range(1, 4096):                      # increasing, otherwise the rendering folds back
        out[k] = max(out[k], out[k - 1])
    return out, g


def courbes(b):
    res = {}
    for n in range(21):
        res[n] = decoder(b, 0x34BC56 + n * N_OCTETS, lire(b, 0x34BC41 + n)[0], lire(b, 0x34BC2C + n)[0])
    for n in range(0x2F, 0x36):
        k = n - 0x2F
        res[n] = decoder(b, 0x348433 + k * N_OCTETS, lire(b, 0x34842C + k)[0], lire(b, 0x348425 + k)[0])
    for nom, a in (('perso_defaut_1', 0xDB250), ('perso_defaut_2', 0xDC294)):
        t = struct.unpack('>2048H', lire(b, a, 4096))
        res[nom] = [t[i // 2] if i % 2 == 0 else (t[i // 2] + t[min(i // 2 + 1, 2047)]) // 2 for i in range(4096)]
    return res


def self_test():
    c = courbes(FIRMWARE.read_bytes())
    for n, y in c.items():
        assert len(y) == 4096, n
        assert all(0 <= v <= 4095 for v in y), f'courbe {n} outside 0..4095'
        assert all(y[i] <= y[i + 1] for i in range(4095)), f'courbe {n} not increasing'
    b = FIRMWARE.read_bytes()
    for n in (0, 17, 50):
        d, a0, a1 = emplacement(n)
        y0, y1, octets, ecart, _ = encoder(c[n])
        assert ecart == 0 and octets == lire(b, d, N_OCTETS) and (y0, y1) == (lire(b, a0)[0], lire(b, a1)[0]), n
    print(f'self-test OK: {len(c)} curves, all increasing within 0..4095; exact re-encoding')


def svg(c):
    l, h, m = 520, 520, 40
    coul = ['#1b6ef3', '#e5484d', '#30a46c', '#f76b15', '#8e4ec6', '#12a594', '#d6409f']
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {l + 2 * m} {h + 2 * m}" font-family="sans-serif" font-size="11">',
           f'<rect width="100%" height="100%" fill="#fff"/><rect x="{m}" y="{m}" width="{l}" height="{h}" fill="none" stroke="#999"/>',
           ]
    # x-axis in EV (log2 of the input, from 1/1024 to full scale): the shadows become readable
    import math
    ks = sorted({int(round(4095 * 2 ** (-10 + 10 * i / 300))) for i in range(301)} - {0})
    x = lambda k: m + l * (math.log2(k / 4095) + 10) / 10
    for e in range(-10, 1):
        out.append(f'<line x1="{x(4095 * 2 ** e):.1f}" y1="{m}" x2="{x(4095 * 2 ** e):.1f}" y2="{m + h}" stroke="#eee"/>'
                   f'<text x="{x(4095 * 2 ** e) - 6:.1f}" y="{m + h + 14}" fill="#666">{e}</text>')
    for i, (n, y) in enumerate(c.items()):
        pts = ' '.join(f'{x(k):.1f},{m + h - h * y[k] / 4095:.1f}' for k in ks)
        out.append(f'<polyline fill="none" stroke="{coul[i % len(coul)]}" stroke-width="1" points="{pts}"><title>{n}</title></polyline>')
    for i, n in enumerate(c):
        out.append(f'<text x="{m + 8}" y="{m + 16 + 14 * i}" fill="{coul[i % len(coul)]}">{n}</text>')
    out.append(f'<text x="{m}" y="{m - 12}">Tone curves of the D40 (firmware B 1.11): 12-bit output against input in EV below full scale</text></svg>')
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', nargs='?', choices=['liste', 'json', 'svg', 'patch'])
    ap.add_argument('--numero', help='patch: built-in curve(s) to replace, "0-6" or "0,7,14"')
    ap.add_argument('--rampe', help='patch: measurement JSON (recettes/mesures/*.json, key "gris")')
    ap.add_argument('--colonne', default='simulation')
    ap.add_argument('--reference', type=int, default=17, help='D40 curve that sets the gray (and the base)')
    ap.add_argument('--base', default='provia', help='column subtracted (difference from the reference); "aucune" (none) = absolute curve')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    c = courbes(FIRMWARE.read_bytes())
    if a.action == 'patch':
        b = FIRMWARE.read_bytes()
        cible, g = depuis_rampe(a.rampe, a.colonne, c[a.reference], None if a.base == 'aucune' else a.base)
        y0, y1, octets, ecart, y = encoder(cible)
        assert all(y[i] <= y[i + 1] for i in range(4095)) and 0 <= min(y) and max(y) <= 4095, 'encoded curve invalid'
        numeros = []
        for morceau in a.numero.split(','):
            debut, _, fin = morceau.partition('-')
            numeros += range(int(debut), int(fin or debut) + 1)
        pt = lambda adr, avant, apres: {'offset': hex(adr - BASE), 'avant': {'hex': avant.hex()}, 'apres': {'hex': apres.hex()}}
        patchs = []
        for n in numeros:
            d, a0, a1 = emplacement(n)
            patchs += [pt(d, lire(b, d, N_OCTETS), octets), pt(a0, lire(b, a0), bytes([y0])), pt(a1, lire(b, a1), bytes([y1]))]
        doc = {'description': f'Curves {a.numero} replaced by "{a.colonne}" from {a.rampe}; gray at {g:.4f} of full '
                              f'scale; curve {a.reference} of the D40 + ({a.colonne} − {a.base}); max difference {ecart:.1f}/4095',
               'patchs': patchs}
        print(json.dumps(doc, ensure_ascii=False, indent=1))
        return
    if a.action == 'json':
        print(json.dumps({str(k): v for k, v in c.items()}))
    elif a.action == 'svg':
        print(svg(c))
    else:
        for n, y in c.items():
            pts = [y[int(f * 4095)] for f in (0, 1 / 64, 1 / 32, 1 / 16, 1 / 8, 1 / 4, 1 / 2, 3 / 4, 1)]
            print(f'{n!s:>15}', pts)


if __name__ == '__main__':
    main()
