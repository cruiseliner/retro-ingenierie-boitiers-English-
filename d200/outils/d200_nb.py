#!/usr/bin/env python3
"""Black and white film renderings for the D200 (firmware B 2.01): patches of the "Black-and-white" mode of Optimize image.

The D200's neutral B&W (d200/recherche/d200-firmware-image.md): camera matrix and Y row loaded as constants by
LDI instructions in FUN_000d57e6 (0xD7840 to 0xD789C), curve of 4,096 bytes at 0x3B22DD applied to the three
channels, Cb = Cr = 0. The patch:
- rows 0 and 1 of the camera matrix = k × the film's weighting (R, G, B of the balanced camera RGB, films_nb.poids
  with the D200's camspec sensitivities); three EXTSB replaced by NOP so that the bytes loaded by LDI:8
  are worth 0 to 255 (instead of −128 to 127); k brings the largest weight to 255/512;
- Y row = (128, 128, 0): Y = R′ = G′, so gray = curve(k × weighting · camera RGB);
- curve: film + print (films_nb.courbe), middle gray aligned with that of the original Nikon B&W, shoulder up to white.
Nothing is flashed: the JSON is built with `python3 d40/patch.py d40/patchs/d200-nb-<film>.json`.

  d200_nb.py patch <film> [--sortie d40/patchs/d200-nb-<film>.json]     film = trix, hp5, fp4
  d200_nb.py planche <nef> <output.jpg> [--films trix hp5]          Nikon B&W | films, side by side
  d200_nb.py comparer <session folder>                              simulated B&W against the camera's JPEG
  d200_nb.py --self-test
"""
import argparse
import json
import pathlib
import struct
import sys
import warnings

import numpy as np

warnings.filterwarnings('ignore')
ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(ICI.parent.parent / 'd40' / 'outils'))
sys.path.insert(0, str(ICI.parent.parent / 'd40' / 'outils'))
import d200_simulateur as sim  # noqa: E402

CAMSPEC = pathlib.Path.home() / 'Library/Caches/retro-ingenierie-boitiers/camspec/camspec_database.txt'
BASE = sim.BASE
# Instructions of the neutral B&W (FUN_000d57e6), read back in the disassembly: (address, form, coefficient)
# form: 'l20' = LDI:20 #i,R0 (4 bytes); 'l32' = LDI:32 #i,R0 (6 bytes); 'l8' = LDI:8 #i,R0 (2 bytes),
# followed or not by EXTSB R0 (0x9780) at address + 2.
CAMERA = [(0xD7840, 'l20', 0), (0xD7846, 'l32', 1), (0xD7850, 'l8s', 2),
          (0xD7858, 'l8s', 3), (0xD7860, 'l20', 4), (0xD7868, 'l8s', 5),
          (0xD7870, 'l8s', 6), (0xD7878, 'l8s', 7), (0xD7880, 'l20', 8)]
LIGNE_Y = [(0xD7888, 'l8', 0), (0xD7892, 'l8', 1), (0xD789C, 'l8', 2)]
EXTSB, NOP = b'\x97\x80', b'\x9f\xa0'


def decoder(b, adresse, forme):
    """Value loaded into R0 by the instruction (and the EXTSB that may follow it)."""
    o = adresse - BASE
    if forme == 'l20':
        h, l = struct.unpack_from('>HH', b, o)
        assert h & 0xFF0F == 0x9B00, hex(adresse)
        return ((h >> 4) & 0xF) << 16 | l
    if forme == 'l32':
        h, v = struct.unpack_from('>HI', b, o)
        assert h == 0x9F80, hex(adresse)
        return v - (1 << 32) if v & 0x80000000 else v
    h = struct.unpack_from('>H', b, o)[0]
    assert h & 0xF00F == 0xC000, hex(adresse)
    v = (h >> 4) & 0xFF
    if b[o + 2:o + 4] == EXTSB:
        v = v - 256 if v & 0x80 else v
    return v


def parametres(b):
    """Camera matrix (/512) and Y row (/256) of the neutral B&W, read in the firmware (patched or not)."""
    cam = np.array([decoder(b, a, f) for a, f, _ in CAMERA]).reshape(3, 3) / 512
    y = np.array([decoder(b, a, f) for a, f, _ in LIGNE_Y]) / 256
    return cam, np.vstack([y, np.zeros((2, 3))])


def rendre(cam_rgb, b):
    m, y = parametres(b)
    return sim.rendre(cam_rgb, m, sim.courbe_nb(b), y)


def epaule(c):
    """Shoulder of the D40's V1 presets (recettes_v1.epaule): the curve reaches white (4095) only at full scale,
    in soft compression from −1.5 EV on; without it, the white of the print (243/255 for Tri-X) arrived as early as
    85% of the input and the highlights came out as uniform gray (noted in October 2026)."""
    import recettes_v1
    return recettes_v1.epaule(c)


# V2 (October 2026): one print per film, for typed renderings (in V1, common grade 2 paper: the three films
# differed by only 5 to 10 levels out of 255). R = exposure range of the paper (grade 2: 1.10; smaller = harder),
# dmax = black of the paper (grade 2: 2.10; lower = matte blacks, higher = blocked blacks). Levels obtained
# (scene gray at 118, like Nikon's B&W), from −2 to +2 EV: Tri-X 17, 47, 118, 200, 241 (contrasty, deep
# blacks, clean whites); HP5 55, 78, 118, 162, 203 (soft, matte blacks around 37); FP4 34, 64, 118, 180, 224
# (medium contrast, long highlights).
TIRAGE = {'trix': {'R': 0.75, 'dmax': 2.15}, 'hp5': {'R': 1.45, 'dmax': 1.75}, 'fp4': {'R': 1.45, 'dmax': 2.2}}


def courbe_film(film, b, version=2):
    """Film + print curve (0..4095, input = linear gray, sensor white = 1) with the shoulder; version 1: common
    grade 2 paper (V1 flashed in October 2026), version 2: TIRAGE."""
    import films_nb
    ref = sim.courbe_nb(b).astype(float) * 4095 / 255
    c, info = films_nb.courbe(film, ref, 118, TIRAGE[film] if version == 2 else None)
    if version == 2:
        info = {**info, 'tirage': TIRAGE[film]}
    return epaule(c), info


def table_film(film, k, b, version=2):
    """4,096 bytes: input = k × linear gray (sensor white = 1) on 12 bits, 8-bit output."""
    c, info = courbe_film(film, b, version)
    v = np.minimum(np.arange(4096) / (4095 * k), 1)
    return np.round(np.interp(v, np.arange(4096) / 4095, c) / 4095 * 255).astype(np.uint8), info


def fabriquer(film, version=2):
    import films_nb
    import matrices_spectrales as ms
    b = sim.firmware()
    w, err = films_nb.poids(film, ms.lire_camspec(CAMSPEC, 'Nikon D200'))
    k = 255 / (w.max() * 512)
    rang = np.round(w * k * 512).astype(int)
    table, info = table_film(film, k, b, version)
    patchs = []

    def remplacer(adresse, avant, apres, note):
        patchs.append({'offset': hex(adresse - BASE), 'avant': {'hex': avant.hex()}, 'apres': {'hex': apres.hex()},
                       'note': note})

    for (a, f, i), v in zip(CAMERA[:6], list(rang) * 2):
        o = a - BASE
        if f == 'l20':
            remplacer(a, b[o:o + 4], struct.pack('>HH', 0x9B00, v), f'B&W matrix [{i}] = {v}')
        elif f == 'l32':
            remplacer(a, b[o:o + 6], struct.pack('>HI', 0x9F80, v), f'B&W matrix [{i}] = {v}')
        else:
            assert b[o + 2:o + 4] == EXTSB
            remplacer(a, b[o:o + 4], struct.pack('>H', 0xC000 | v << 4) + NOP, f'B&W matrix [{i}] = {v}, EXTSB → NOP')
    for (a, f, i), v in zip(LIGNE_Y, (128, 128, 0)):
        o = a - BASE
        remplacer(a, b[o:o + 2], struct.pack('>H', 0xC000 | v << 4), f'Y row [{i}] = {v}')
    o = sim.COURBE_NB - BASE
    remplacer(sim.COURBE_NB, b[o:o + 4096], bytes(table), f'B&W curve {film}')
    doc = {'firmware': 'D200B',
           'description': f'D200 2.01, Black-and-white mode → {film}: weighting {(w / w.sum()).round(3).tolist()} '
                          f'(median error {err:.3f}), k = {k:.3f}, {info}, print V{version}.',
           'patchs': patchs}
    return doc


def planche(nef, sortie, films):
    from PIL import Image
    cam = sim.camera(nef)
    images = [rendre(cam, sim.firmware())]
    for film in films:
        chemin = pathlib.Path(sim.FIRMWARE.parent / f'.d200-nb-{film}.json')
        chemin.write_text(json.dumps(fabriquer(film)))
        images.append(rendre(cam, sim.firmware(chemin)))
        chemin.unlink()
    img = np.concatenate(images, 1)
    Image.fromarray((img * 255 + .5).astype(np.uint8)).save(sortie, quality=88)
    print('written', sortie, '(left: Nikon B&W, then', ', '.join(films) + ')')


def comparer(dossier):
    """Simulated B&W (original firmware) against the camera's JPEG, for the B&W shots of a session (d200_seance.swift)."""
    from PIL import Image
    b = sim.firmware()
    nefs = sorted(pathlib.Path(dossier).glob('images/*noir-et-blanc*.NEF')) or sorted(pathlib.Path(dossier).glob('*.NEF'))
    for nef in nefs:
        cam = sim.camera(nef)
        J = np.asarray(sim.jpeg_boitier(nef).convert('RGB').resize((cam.shape[1], cam.shape[0]), Image.BOX), np.float32) / 255
        (e,), ok = sim.ecarts(J, [rendre(cam, b)])
        print(f'{nef.name}: median ΔE2000 {np.median(e):.2f}, 90th percentile {np.percentile(e, 90):.2f} ({ok.sum()} uniform blocks)')


def self_test():
    b = sim.firmware()
    m, y = parametres(b)
    assert np.allclose(m, sim.NB_CAMERA) and np.allclose(y, sim.NB_YCC), 'decoding of the LDIs of the neutral B&W'
    doc = fabriquer('trix')
    chemin = sim.FIRMWARE.parent / '.d200-nb-test.json'
    chemin.write_text(json.dumps(doc))
    bp = sim.firmware(chemin)
    chemin.unlink()
    m2, y2 = parametres(bp)
    assert np.allclose(m2[0], m2[1]) and np.allclose(y2[0], [.5, .5, 0]), 'rows of the patch'
    assert len(bp) == len(b) and sum(x != z for x, z in zip(b, bp)) < 4096 + 40
    print('self-test OK: LDIs of the B&W read back, Tri-X patch consistent, row 0 =', (m2[0] * 512).round().tolist())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('commande', nargs='?', choices=['patch', 'planche', 'comparer'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--sortie')
    ap.add_argument('--films', nargs='+', default=['trix', 'hp5'])
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.commande == 'patch':
        film = a.args[0]
        sortie = pathlib.Path(a.sortie or ICI.parent / 'patchs' / f'd200-nb-{film}.json')
        sortie.write_text(json.dumps(fabriquer(film), indent=1, ensure_ascii=False))
        return print('written', sortie)
    if a.commande == 'planche':
        return planche(a.args[0], a.args[1], a.films)
    if a.commande == 'comparer':
        return comparer(a.args[0])
    ap.print_help()


if __name__ == '__main__':
    sys.exit(main())
