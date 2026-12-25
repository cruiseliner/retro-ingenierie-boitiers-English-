#!/usr/bin/env python3
"""Plan of a USB calibration session of the D200 (one scene = one batch): everything that has to be measured without flashing
in order to build all the renderings afterwards (film B&W, Classic Chrome, Hasselblad, Positive…) in the firmware.

Each shot = Optimize image settings (and, for some, a custom curve sent through CurveUpload),
one release of the shutter, the NEF fetched (it embeds the camera's JPEG at full size). d200_seance.swift runs it.

  d200_seance.py plan <folder>       writes <folder>/plan.json and the curves <folder>/courbes/*.bin
  d200_seance.py analyser <folder>   after shooting: writes <folder>/analyse.txt (see analyser())
  d200_seance.py --self-test

What each group of shots teaches:
- the 7 Optimize image choices: which matrix set and which curve of the firmware serves which menu choice
  (d200_simulateur.py valider); the B&W: fidelity of the B&W simulator, basis of the Tri-X, HP5, FP4 patches;
- Custom, tone, color mode, saturation: the other sets of tables;
- Custom, hue from −9 to +9: what the 16-sector stage does when the camera rotates the hues, in order to
  write the sectors of Classic Chrome, Hasselblad and Positive afterwards (on the D40, a probe had to be flashed);
- custom curves: "factory" (Custom without a change = Normal?), "linear" (output = light: is the input of the
  curve linear, where is white), then the tone curves of Classic Chrome, Hasselblad and Positive,
  composed as those of the firmware would be (preview without a flash, and check of the transposed exposure).
The B&W is taken again at the end of the batch to see whether the light has moved.
"""
import json
import pathlib
import struct
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(ICI.parent.parent / 'd40' / 'outils'))

# codes of the settings (d200/recherche/d200-ptp-usb.md §4); order of the values: that of the menus, aligned with the factory values
OPTIMISER, TONS, MODE, SATURATION, TEINTE, ESPACE = 0xD140, 0xD02B, 0xD02C, 0xD142, 0xD02D, 0xD032
CHOIX = ['normal', 'moins-net', 'sature', 'tres-sature', 'portrait', 'perso', 'noir-et-blanc']
PERSONNALISEE = 4   # Tone compensation › Custom (the custom curve)
MESURES = ICI.parent.parent / 'd40' / 'recettes' / 'mesures'
LOOKS = {'chrome': 'classic-chrome.json', 'hasselblad': 'hncs.json', 'positive': 'positive-film.json'}


def bloc(table, points=((0, 0), (255, 255))):
    """CurveUpload block of 0x844 bytes: preamble (bytes 0 and 1 non-zero: the curve is used), structure
    PTPNIKONCurveData (axes 0-255, gamma 1.00, points copied into the NEF), then 2,048 outputs on 8 bits."""
    t = np.asarray(table)
    assert t.shape == (2048,) and t.min() >= 0 and t.max() <= 255 and (np.diff(t) >= 0).all()
    pts = list(points)[:19]
    entete = bytes([1, 1, 0, 0, 0, 0, 0, 255, 0, 255, 1, 0, len(pts)]) + b''.join(bytes(p) for p in pts)
    entete = entete.ljust(68, b'\0')
    return entete + bytes(int(v) for v in t)


def courbes():
    """Tables of 2,048 outputs (linear input on 12 bits, every other value): factory, linear, looks."""
    import d200_simulateur as sim
    import films_nb
    b = sim.firmware()
    usine = sim.developper(sim.lire(b, sim.COURBE_USINE, 2048)).astype(float)
    out = {'usine': np.frombuffer(sim.lire(b, sim.COURBE_USINE, 2048), np.uint8).astype(int),
           'lineaire': np.round(np.arange(2048) * 255 / 2047).astype(int)}
    for nom, f in LOOKS.items():
        T = json.loads((MESURES / f).read_text())['courbe']
        c = films_nb.courbe_d40(T, usine * 4095 / 255)          # same gray 118 as the D200's Normal curve
        out[nom] = np.maximum.accumulate(np.round(c[0::2] * 255 / 4095).astype(int).clip(0, 255))
    return out


def plan():
    vues = []

    def vue(nom, optimiser=5, tons=1, mode=0, saturation=1, teinte=0, courbe=None):
        # all the settings at each shot (resuming does not depend on the previous shots); Optimize image last.
        # Color mode II exists only in Adobe RGB (refused in sRGB, October 2026): color space before the mode
        espace = 1 if mode == 1 else 0
        vues.append(dict(numero=len(vues) + 1, nom=nom, courbe=courbe,
                         reglages=[[TONS, tons], [ESPACE, espace], [MODE, mode], [SATURATION, saturation], [TEINTE, teinte],
                                   [OPTIMISER, optimiser]]))
    for i, n in enumerate(CHOIX):
        vue(n if n != 'perso' else 'perso-reference', optimiser=i)
    vue('perso-tons-moins', tons=2)
    vue('perso-tons-plus', tons=3)
    vue('perso-mode-II', mode=1)          # JPEG in Adobe RGB
    vue('perso-mode-III', mode=2)
    vue('perso-saturation-moderee', saturation=2)
    vue('perso-saturation-accentuee', saturation=3)
    for t in (-9, -6, -3, 3, 6, 9):
        vue(f'perso-teinte{t:+d}', teinte=t)
    for c in ['usine', 'lineaire'] + list(LOOKS):
        vue(f'courbe-{c}', tons=PERSONNALISEE, courbe=f'courbes/{c}.bin')
    vue('noir-et-blanc-fin', optimiser=6)
    return vues


def ecrire(dossier):
    d = pathlib.Path(dossier)
    (d / 'courbes').mkdir(parents=True, exist_ok=True)
    for nom, t in courbes().items():
        pts = [(int(x), int(t[min(2047, x * 8)])) for x in range(0, 256, 15)] + [(255, int(t[-1]))]
        (d / 'courbes' / f'{nom}.bin').write_bytes(bloc(t, pts))
    v = plan()
    (d / 'plan.json').write_text(json.dumps({'vues': v}, indent=1, ensure_ascii=False))
    print(f'written {d / "plan.json"} : {len(v)} shots, including {sum(1 for x in v if x["courbe"])} with a custom curve')


def rotation_cbcr(ref, jpg, reduction=8):
    """Linear 2×2 map that sends (Cb, Cr) of the JPEG `ref` to those of `jpg` (same scene), pixels colored enough
    and neither blocked nor blown: (rotation in degrees, scale, median residual in levels)."""
    from PIL import Image
    lire = lambda f: np.asarray(Image.open(f).convert('YCbCr').reduce(reduction), float).reshape(-1, 3) - [0, 128, 128]
    r, t = lire(ref), lire(jpg)
    m = (np.hypot(r[:, 1], r[:, 2]) > 6) & (r[:, 0] > 20) & (r[:, 0] < 220)
    A = np.linalg.lstsq(r[m][:, 1:], t[m][:, 1:], rcond=None)[0].T
    angle = np.degrees(np.arctan2(A[1, 0] - A[0, 1], A[0, 0] + A[1, 1]))
    return angle, np.sqrt(abs(np.linalg.det(A))), float(np.median(np.abs(t[m][:, 1:] - r[m][:, 1:] @ A.T)))


def analyser(dossier):
    """What the session teaches, shot by shot, in <folder>/analyse.txt:
    - B&W: ΔE2000 of the simulated B&W (original firmware) against the camera's JPEG;
    - color without a custom curve: matrix set and built-in curve that best reproduce the JPEG;
    - custom curve: ΔE2000 with the curve sent imposed (best matrix set searched for);
    - hue, saturation, mode: rotation and scale of (Cb, Cr) relative to the shot perso-reference."""
    import d200_nb
    import d200_simulateur as sim
    d = pathlib.Path(dossier)
    vues = json.loads((d / 'plan.json').read_text())['vues']
    b = sim.firmware()
    mats, cs = sim.matrices(b), sim.courbes(b)
    trouver = lambda v, ext: next(iter(sorted((d / 'images').glob(f'{v["numero"]:02d}-{v["nom"]}-*.{ext}'))), None)
    ref = next(trouver(v, 'JPG') for v in vues if v['nom'] == 'perso-reference')
    lignes = []
    for v in vues:
        nef = trouver(v, 'NEF')
        if nef is None:
            lignes.append(f'{v["numero"]:2d} {v["nom"]:28s} NEF missing')
            continue
        cam = sim.camera(nef)
        J = sim.jpeg_aligne(nef, cam)
        optimiser = dict(v['reglages'])[OPTIMISER]
        if optimiser == 6:
            (e,), ok = sim.ecarts(J, [d200_nb.rendre(cam, b)])
            quoi = 'simulated B&W'
        elif v['courbe']:
            lut = sim.developper((d / v['courbe']).read_bytes()[68:])
            m, _, e, ok = sim.ajuster(cam, J, mats, cs, lut=lut)
            quoi = f'curve sent, set {m}'
        else:
            m, k, e, ok = sim.ajuster(cam, J, mats, cs)
            quoi = f'set {m}, curve {k}'
        ligne = (f'{v["numero"]:2d} {v["nom"]:28s} {quoi:24s} median ΔE2000 {np.median(e):5.2f}, '
                 f'90th percentile {np.percentile(e, 90):5.2f}, light {cam.mean():.4f}')
        if optimiser == 5 and not v['courbe'] and v['nom'] != 'perso-reference':
            a, s, r = rotation_cbcr(ref, trouver(v, 'JPG'))
            ligne += f' ; (Cb, Cr) : rotation {a:+5.1f}°, scale {s:.3f}, residual {r:.2f}'
        print(ligne)
        lignes.append(ligne)
    (d / 'analyse.txt').write_text('\n'.join(lignes) + '\n')
    print('written', d / 'analyse.txt')


def self_test():
    import d200_simulateur as sim
    cs = courbes()
    assert all(len(t) == 2048 and t[0] <= 8 and t[-1] >= 230 for t in cs.values()), 'courbes'  # Chrome ends at 241: sensor white below 255, as on the D40
    b = bloc(cs['usine'])
    assert len(b) == 0x844 and b[0] and b[1], 'bloc'
    # the "factory" curve sent must give back, once expanded, the firmware's factory curve
    assert (sim.developper(b[68:]) == sim.developper(sim.lire(sim.firmware(), sim.COURBE_USINE, 2048))).all()
    v = plan()
    assert len({x['nom'] for x in v}) == len(v) and v[-1]['nom'] == 'noir-et-blanc-fin'
    print(f'self-test OK: {len(v)} shots, {len(cs)} curves, block of {len(b)} bytes')


if __name__ == '__main__':
    if '--self-test' in sys.argv:
        self_test()
    elif len(sys.argv) == 3 and sys.argv[1] == 'plan':
        ecrire(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == 'analyser':
        analyser(sys.argv[2])
    else:
        print(__doc__)
