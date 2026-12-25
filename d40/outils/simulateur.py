#!/usr/bin/env python3
"""Simulator of the D40's JPEG rendering: NEF → what the camera would produce, with the original firmware or
with patches (JSON from patchs/), to judge a rendering before flashing.

Simulated chain (verified on the original JPEGs contained in the NEFs, see README):
  NEF (LibRaw: linearization, black, camera white balance, demosaicing) → linear camera RGB,
  sensor saturation = 1 → firmware matrix (0x332888, /512) → curve of 4,096 entries
  (input = 12-bit linear signal, output = code 0..4095 → 8 bits) → saturation (factor on
  the difference from Rec. 601 luminance, approximation of the YCbCr stage) → 16 hue sector stage
  (0x331E0E, one set of 64 values per matrix, see `etage`) → sRGB JPEG.
Not simulated: sharpening, noise reduction, exact selection of the matrix according to the white balance (no. 13
is taken in IIIa, the closest on average), exact YCbCr stage (0x33270E).

  simulateur.py rendu <nef> <output.jpg> [--patch p.json] [--matrice 13] [--courbe 17] [--saturation 1]
  simulateur.py rendu <nef> <output.jpg> --recette recettes/v1/<name>.json [--balance 1]
  simulateur.py valider <nef>…      ΔE2000 against the camera JPEG, settings read in the NEF
  simulateur.py valider-etage --patch p.json <nef>…   ΔE2000 neutral stage / patch's stage
  simulateur.py --self-test
"""
import argparse
import io
import json
import pathlib
import struct
import subprocess
import sys
import warnings

import numpy as np

warnings.filterwarnings('ignore')
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import patch as patchpy  # noqa: E402
import courbes  # noqa: E402
import matrices_spectrales as ms  # noqa: E402

SATURATION = {'Normal': 1.0, 'Low': 0.85, 'Moderate': 0.85, 'Enhanced': 1.2, 'High': 1.2}  # Low measured, Enhanced assumed
# Tone compensation → curve step in a group of 7 (CARTE.md §7)
CRAN = {'Low': 0, 'Med.Low': 1, 'Normal': 3, 'Med.High': 5, 'High': 6}
GROUPE = {'Mode1a': 0, 'Mode2': 1, 'Mode3a': 2}
MATRICE_DEFAUT = {0: 1, 1: 7, 2: 13}


def firmware(patch=None):
    b = bytearray(courbes.FIRMWARE.read_bytes())
    if patch:
        for p in json.loads(pathlib.Path(patch).read_text())['patchs']:
            o, apres = int(p['offset'], 16), bytes.fromhex(p['apres']['hex'])
            assert patchpy.avant_conforme(b, o, p['avant']), f'patch {p["offset"]}: original bytes differ'
            b[o:o + len(apres)] = apres
    return bytes(b)


def tables(b):
    o = ms.MATRICES - courbes.BASE
    mats = [np.array(struct.unpack('>9h', b[o + 18 * n:o + 18 * n + 18])).reshape(3, 3) / 512 for n in range(18)]
    return mats, courbes.courbes(b)


# 16 hue sector stage (probes 1 and 2, README "Probe 2: result"). 18 sets, one per camera
# matrix, of 64 big-endian int16: t1[16], t2[16], t3[16], t4[16]; neutral t1 = t4 = 256, t2 = t3 = 0.
# Per sector: [Cb′ ; Cr′] = [t1 t2 ; t3 t4] / 256 · [Cb ; Cr] (full-range BT.601 YCbCr). The values are
# interpolated linearly between the two neighboring nodes according to the angle atan2(Cr, Cb) of the pixel.
SECTEURS = 0x331E0E
NEUTRE = [256] * 16 + [0] * 32 + [256] * 16
# angle (degrees) of the center of each sector (index in the tables), fitted in October 2026 on the blocks of the
# two probes (README "V1: renderings"): probe 1 (odd indices cut) sets the parity, probe 2 (t4 as a
# ramp) the direction and the start. Sector 0 = 184° (yellow-green), not 163° as first read: shift of one node.
NOEUDS = [184, 198, 223, 246, 265, 284, 313, 346, 2, 17, 44, 66, 86, 104, 134, 166]
NOEUDS_V0 = [163, 189, 209, 227, 244, 263, 286, 314, 343, 9, 29, 47, 64, 83, 106, 134]  # October reading before fitting


def jeux_secteurs(b):
    o = SECTEURS - courbes.BASE
    return [list(struct.unpack('>64h', b[o + 128 * n:o + 128 * n + 128])) for n in range(18)]


def ycc(a):
    """sRGB (0..1, encoded) → full-range BT.601 Y, Cb, Cr (Cb, Cr within ±0.5)."""
    y = a @ np.array([.299, .587, .114], np.float32)
    return y, (a[..., 2] - y) / 1.772, (a[..., 0] - y) / 1.402


def rgb(y, cb, cr):
    return np.stack([y + 1.402 * cr, y - .344136 * cb - .714136 * cr, y + 1.772 * cb], -1)


def coefficients(theta, jeu, noeuds=NOEUDS):
    """t1..t4 / 256 interpolated at angle theta (degrees), by neighboring node (linear interpolation, 360° periodic)."""
    ordre = np.argsort(noeuds)
    ang = np.asarray(noeuds, np.float64)[ordre]
    t = np.asarray(jeu, np.float64).reshape(4, 16)[:, ordre] / 256
    return [np.interp(theta, ang, t[k], period=360).astype(np.asarray(theta).dtype) for k in range(4)]


# Ranges of the chip's registers (outils/preglages_v1.signe_grandeur: magnitude + sign bit): camera matrix
# 10 bits + sign (0x400), |coef| ≤ 1,023 at scale 512; sectors and YCbCr 9 bits + sign (0x200), ≤ 511.
# The simulator clips to these limits, as the chip cannot receive anything beyond them.
BORNE_MATRICE = 1023
BORNE_SECTEURS = 511


def etage(img, jeu, noeuds=NOEUDS):
    """Applies a set of 64 values of the 16-sector stage to an encoded sRGB image (0..1), clipped to ±BORNE_SECTEURS."""
    if jeu is None or list(jeu) == NEUTRE:
        return img
    jeu = np.clip(np.asarray(jeu, float), -BORNE_SECTEURS, BORNE_SECTEURS)
    y, cb, cr = ycc(img)
    t1, t2, t3, t4 = coefficients(np.degrees(np.arctan2(cr, cb)) % 360, jeu, noeuds)
    return np.clip(rgb(y, t1 * cb + t2 * cr, t3 * cb + t4 * cr), 0, 1)


def camera(nef, half=True, tourner=True):
    import rawpy
    r = rawpy.imread(str(nef))
    return r.postprocess(output_color=rawpy.ColorSpace.raw, gamma=(1, 1), no_auto_bright=True, use_camera_wb=True,
                         output_bps=16, half_size=half,
                         **({} if tourner else {'user_flip': 0})).astype(np.float32) / 65535


def rendre(cam, mat, courbe, saturation=1.0, jeu=None):
    """Matrix (/512, coefficients clipped to ±BORNE_MATRICE/512 as in the register), curve, saturation, stage."""
    lut = np.asarray(courbe, np.float32) / 4095
    mat = np.clip(np.asarray(mat, np.float32), -BORNE_MATRICE / 512, BORNE_MATRICE / 512)
    out = lut[(np.clip(cam @ mat.T, 0, 1) * 4095).astype(np.int32)]
    if saturation != 1:
        y = out @ np.array([.299, .587, .114], np.float32)
        out = y[..., None] + (out - y[..., None]) * saturation
    return etage(np.clip(out, 0, 1), jeu)


def recette(chemin, balance=1):
    """Preset from recettes/v1: (matrix /512, curve, set of sectors) for the given white balance slot
    (0 to 5 in the group; 1 = factory no. 13 in IIIa, the simulator's)."""
    r = json.loads(pathlib.Path(chemin).read_text())
    return np.array(r['matrices'][balance]).reshape(3, 3) / 512, r['courbe'], r['secteurs'][balance]


def reglages(nef):
    t = subprocess.run(['exiftool', '-s3', '-ColorHue', '-ToneComp', '-Saturation', '-ColorMode', str(nef)],
                       capture_output=True, text=True).stdout.split('\n')
    return dict(zip(('mode', 'tons', 'saturation', 'couleur'), t))


def jpeg_boitier(nef):
    from PIL import Image
    return Image.open(io.BytesIO(subprocess.run(['exiftool', '-b', '-JpgFromRaw', str(nef)], capture_output=True).stdout))


def ecarts(J, sims, F=6):
    """ΔE2000 block by block (uniform F×F blocks of the camera JPEG J) between J and each simulated rendering."""
    import colour
    S = colour.RGB_COLOURSPACES['sRGB']
    lab = lambda v: colour.XYZ_to_Lab(colour.RGB_to_XYZ(colour.models.eotf_sRGB(v), S, ms.D65), ms.D65)
    h, w = J.shape[0] // F * F, J.shape[1] // F * F
    bl = lambda a: a[:h, :w].reshape(h // F, F, w // F, F, 3)
    jb = bl(J)
    ok = ((jb.std((1, 3)).mean(-1) < 0.03) & (jb.mean((1, 3)).max(-1) < 0.95) & (jb.mean((1, 3)).min(-1) > 0.04))
    return [colour.delta_E(lab(bl(s).mean((1, 3))[ok]), lab(jb.mean((1, 3))[ok]), method='CIE 2000') for s in sims], ok


def valider(nefs):
    from PIL import Image
    mats, cs = tables(firmware())
    for nef in nefs:
        r = reglages(nef)
        if r['couleur'] != 'Color' or r['mode'] not in GROUPE or r['tons'] not in CRAN:
            print(pathlib.Path(nef).name, 'settings not simulated', r)
            continue
        g = GROUPE[r['mode']]
        cam = camera(nef, tourner=False)  # the NEF's JPEG is not rotated
        sim = rendre(cam, mats[MATRICE_DEFAUT[g]], cs[7 * g + CRAN[r['tons']]], SATURATION.get(r['saturation'], 1))
        J = np.asarray(jpeg_boitier(nef).resize((cam.shape[1], cam.shape[0]), Image.BOX), np.float32) / 255
        (e,), ok = ecarts(J, [sim])
        print(f'{pathlib.Path(nef).name}  {r["mode"]} tone {r["tons"]} saturation {r["saturation"]}: '
              f'median ΔE2000 {np.median(e):.2f}, 90th percentile {np.percentile(e, 90):.2f} ({ok.sum()} uniform blocks)')


def valider_etage(patch, nefs, noeuds=NOEUDS):
    """JPEG from a camera flashed with `patch` (sector probe): simulated rendering with the neutral stage, then with
    the patch's set (that of the matrix used), nodes `noeuds`. Returns, per NEF, (name, mode, neutral ΔE, stage ΔE)."""
    from PIL import Image
    b = firmware(patch)
    mats, cs = tables(b)
    jeux = jeux_secteurs(b)
    res = []
    for nef in nefs:
        r = reglages(nef)
        g = GROUPE[r['mode']]
        n = MATRICE_DEFAUT[g]
        cam = camera(nef, tourner=False)
        base = rendre(cam, mats[n], cs[7 * g + CRAN[r['tons']]], SATURATION.get(r['saturation'], 1))
        J = np.asarray(jpeg_boitier(nef).resize((cam.shape[1], cam.shape[0]), Image.BOX), np.float32) / 255
        (e0, e1), ok = ecarts(J, [base, etage(base, jeux[n], noeuds)])
        res.append((pathlib.Path(nef).name, r['mode'], e0, e1))
    return res


def self_test():
    mats, cs = tables(firmware())
    assert all(abs(m.sum(1) - 1).max() < 0.01 for m in mats)
    gris = np.full((2, 2, 3), 0.25, np.float32)
    out = rendre(gris, mats[13], cs[17])
    assert np.ptp(out) < 1e-6, 'a gray must stay gray'
    assert abs(out[0, 0, 0] - cs[17][1023] / 4095) < 1e-3
    assert all(j == NEUTRE for j in jeux_secteurs(firmware())), 'factory stage neutral'
    rng = np.random.default_rng(0)
    img = rng.uniform(.1, .9, (8, 8, 3)).astype(np.float32)
    assert np.abs(rgb(*ycc(img)) - img).max() < 1e-5
    assert np.abs(etage(img, [256] * 16 + [0] * 32 + [256] * 16 + []) - img).max() < 1e-6
    zero = etage(img, [0] * 64)
    assert np.ptp(zero, -1).max() < 1e-5, 'stage at zero = gray'
    # a gain on Cr alone (t4) at the red node (sector 13, 104°): a pixel exactly at that node takes the gain
    jeu = NEUTRE.copy(); jeu[48 + 13] = 128
    a = np.radians(NOEUDS[13])
    px = rgb(np.float32(.5), np.float32(.1 * np.cos(a)), np.float32(.1 * np.sin(a)))[None]
    y, cb, cr = ycc(etage(px, jeu))
    assert abs(cr[0] - .05 * np.sin(a)) < 1e-4 and abs(cb[0] - .1 * np.cos(a)) < 1e-4
    # clipping to the register limits: a coefficient of 1,200 acts like 1,023, a sector at 600 like 511
    m = np.array([[1200, -600, -88], [0, 512, 0], [0, 0, 512]]) / 512
    m_ = np.array([[1023, -600, -88], [0, 512, 0], [0, 0, 512]]) / 512
    assert np.abs(rendre(img * .5, m, cs[17]) - rendre(img * .5, m_, cs[17])).max() < 1e-6
    j1 = NEUTRE.copy(); j1[48 + 13] = 600
    j2 = NEUTRE.copy(); j2[48 + 13] = 511
    assert np.abs(etage(px, j1) - etage(px, j2)).max() < 1e-6
    print('self-test OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', nargs='?', choices=['rendu', 'valider', 'valider-etage'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--patch')
    ap.add_argument('--matrice', type=int, default=13)
    ap.add_argument('--courbe', type=int, default=17)
    ap.add_argument('--saturation', type=float, default=1.0)
    ap.add_argument('--recette', help='preset recettes/v1/<name>.json (matrix, curve, sectors)')
    ap.add_argument('--balance', type=int, default=1, help='white balance slot 0..5 in the recipe')
    ap.add_argument('--noeuds-v0', action='store_true', help='valider-etage with the nodes read before fitting')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.action == 'valider':
        return valider(a.args)
    if a.action == 'valider-etage':
        for nom, mode, e0, e1 in valider_etage(a.patch, a.args, NOEUDS_V0 if a.noeuds_v0 else NOEUDS):
            print(f'{nom} {mode}: median ΔE2000 neutral stage {np.median(e0):.2f} → patch\'s stage {np.median(e1):.2f} '
                  f'(90th percentile {np.percentile(e0, 90):.2f} → {np.percentile(e1, 90):.2f}, {len(e0)} blocks)')
        return
    from PIL import Image
    if a.recette:
        mat, courbe, jeu = recette(a.recette, a.balance)
        img = rendre(camera(a.args[0], half=False), mat, courbe, 1.0, jeu)
    else:
        b = firmware(a.patch)
        mats, cs = tables(b)
        img = rendre(camera(a.args[0], half=False), mats[a.matrice], cs[a.courbe], a.saturation, jeux_secteurs(b)[a.matrice])
    Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(a.args[1], quality=92)


if __name__ == '__main__':
    sys.exit(main())
