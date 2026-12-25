#!/usr/bin/env python3
"""V1 of the D40's color presets: writes recettes/v1/<name>.json for Nikon, Hasselblad, Chrome, Positive,
Tri-X and HP5, then the comparison sheet.

Format (read by the firmware code that chooses the tables according to the preset):
  matrices : 6 × 9 int (scale 512, each row is 512), one per balance slot, in the order of the
             factory tables of group IIIa (no. 12 to 17 of 0x332888);
  courbe   : 4,096 int, 0..4095, same scale as the decoded factory curves (courbes.py; IIIa Normal = no. 17);
  secteurs : 6 × 64 int (t1[16], t2[16], t3[16], t4[16], scale 256), one set per balance slot;
  delta_e, sources, notes; for the 5 presets, courbe_sans_epaule (the measurement alone), epaule, seuil_blanc_250_il.

Shoulder (not for Nikon): white (4095) reached only at full scale, soft compression from −1.5 EV; a
measured curve that already has its own is kept, only its last sixth of an EV rises to white (see epaule).

Derivation of the 6 matrices: the factory tables change from one balance slot to another (a correction
specific to each light, chosen by the camera). These differences are kept: M_n = M_rendering · F_13⁻¹ · F_n, where F_n
is the factory matrix IIIa n (12 to 17) and F_13 the one the simulator takes for daylight (the
closest to the camera JPEGs on average). In daylight (slot 13), one therefore gets exactly the
matrix of the rendering; elsewhere, the same light correction as Nikon. For black and white, the weighting
row w becomes w · F_13⁻¹ · F_n, copied onto the three rows (gray output).

  recettes_v1.py ecrire --cc <cc-etage.json> --pf <pf-etage.json> --hncs <hncs-etage.json> --trix <trix-preset.json>
                        --camspec <camspec.txt> --look <profile of the Tri-X preset>.xmp
  recettes_v1.py planche <nef>…          recettes/v1/comparaison.jpg (+ one 1080p sheet per NEF)
  recettes_v1.py hautes <nef>…           share of whites (≥ 250): camera JPEG, Nikon, presets without / with shoulder
  recettes_v1.py planche-hautes <nef>…   recettes/v1/hautes-lumieres-<nef>.jpg (most blown area, saturated sensor in red)
  recettes_v1.py sous-exposition <nef>…  recettes/v1/sous-exposition-2-3-IL.jpg (gain 2^(−2/3) on the RAW, shoulder)
  recettes_v1.py --self-test             check of the written files (format, rows = 512, bounds of the registers:
                                         matrix ≤ 1,000 (register 1,023), sectors ≤ 511) + cases that must fail
"""
import argparse
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import films_nb  # noqa: E402
import simulateur as sm  # noqa: E402

ICI = pathlib.Path(__file__).resolve().parent.parent
V1 = ICI / 'recettes' / 'v1'
ORDRE = ['nikon', 'hasselblad', 'chrome', 'positive', 'tri-x', 'hp5']
NOMS = {'nikon': 'Nikon (factory IIIa)', 'hasselblad': 'Hasselblad (HNCS)', 'chrome': 'Classic Chrome',
        'positive': 'Positive Film', 'tri-x': 'Tri-X 400', 'hp5': 'HP5 Plus'}
EMPLACEMENTS = range(12, 18)
REF = 13


EPAULE_IL = -1.5


def epaule(C, il=EPAULE_IL, queue_il=1 / 6, tolerance_il=0.1):
    """Film-type shoulder: the curve keeps its shape up to `il` EV below full scale, then reaches white
    (4095) only at full scale (input 4095), with a soft compression in the EV domain:
    S = y0 + (4095 − y0) · (1 − e^(−k t)) / (1 − e^(−k)), t = (EV − il) / (−il); value and slope joined at `il`.
    A measured curve that already has its shoulder (it reaches 250/255 at most `tolerance_il` EV before S) is kept: only its
    last `queue_il` of an EV rises to white if it stops below (addition (4095 − C(1)) · s², value and slope
    joined). Otherwise (curve that blows out earlier than S, or never reaches 250/255), S replaces the top."""
    from scipy.optimize import brentq
    C = np.asarray(C, float)
    v = np.arange(4096) / 4095
    f = lambda u: np.interp(2.0 ** u, v, C)
    y0 = f(il)
    pente = (f(il + 0.05) - f(il - 0.05)) / 0.1 * (-il)  # per unit of t
    A = 4095 - y0
    m = pente / A
    g = lambda k: (k / (1 - np.exp(-k)) if abs(k) > 1e-9 else 1.0) - m
    k = brentq(g, -30, 30) if g(-30) < 0 < g(30) else (30 if m > 1 else -30)
    u = np.log2(np.maximum(v, 1e-9))
    tt = np.clip((u - il) / (-il), 0, 1)
    sh = y0 + A * (np.expm1(-k * tt) / np.expm1(-k) if abs(k) > 1e-9 else tt)
    sc, ss = seuil_blanc_il(C), seuil_blanc_il(sh)
    if sc is not None and sc >= ss - tolerance_il:  # the measurement already has its shoulder
        vq = 2.0 ** -queue_il
        sh = C + (4095 - C[-1]) * np.clip((v - vq) / (1 - vq), 0, 1) ** 2
    out = np.where(v > 2.0 ** il, sh, C)
    out = np.maximum.accumulate(np.clip(np.round(out), 0, 4095)).astype(int)
    out[-1] = 4095
    return out


def seuil_blanc_il(C, seuil=250 / 255):
    """Input (in EV below full scale) from which the curve renders ≥ seuil."""
    C = np.asarray(C)
    i = int(np.argmax(C >= seuil * 4095)) if (C >= seuil * 4095).any() else None
    return None if i is None else round(float(np.log2(max(i, 1) / 4095)), 2)


def entiers(m):
    """Matrix (rows = 1) → 9 int at scale 512, each row brought to exactly 512 (middle column)."""
    e = np.round(np.asarray(m) * 512).astype(int)
    e[:, 1] += 512 - e.sum(1)
    assert np.abs(e).max() < 32768
    return e.ravel().tolist()


def decliner(M, F):
    return [entiers(np.asarray(M) @ np.linalg.inv(F[REF]) @ F[n]) for n in EMPLACEMENTS]


def ecrire(cc, pf, hncs, trix, camspec, look):
    b = sm.firmware()
    F, cs = sm.tables(b)
    jeux = sm.jeux_secteurs(b)
    c17 = [int(v) for v in cs[17]]
    V1.mkdir(parents=True, exist_ok=True)
    rec = {'nikon': {'matrices': [entiers(F[n]) for n in EMPLACEMENTS], 'courbe': c17,
                     'secteurs': [jeux[n] for n in EMPLACEMENTS],
                     'delta_e': {'simulateur_vs_jpeg_boitier': 'Median ΔE2000 0.9 to 2.8 on 12 NEFs in IIIa (README, Simulator)'},
                     'sources': ['D40 firmware B 1.11: matrices IIIa no. 12 to 17 (0x332888), curve no. 17 (IIIa, Normal tones), '
                                 'sector sets 12 to 17 (0x331E0E, neutral from the factory)'],
                     'notes': 'Factory tables of mode IIIa, unchanged.'}}
    mesures = {'hasselblad': (hncs, 'recettes/mesures/hncs.json: 132 images from the X2D II 100C (33 RAW+JPEG pairs, 99 RAWs with an embedded preview)'),
               'chrome': (cc, 'recettes/mesures/classic-chrome.json: 13 RAW+JPEG pairs from the X-T4 (one session)'),
               'positive': (pf, 'recettes/mesures/positive-film.json: 40 RAW+JPEG pairs from the Ricoh GR III (DR Off)')}
    for nom, (chemin, src) in mesures.items():
        m = json.loads(pathlib.Path(chemin).read_text())
        courbe = films_nb.courbe_d40(m['courbe'], c17)
        rec[nom] = {'matrices': decliner(m['matrice_D40'], F), 'courbe': courbe.tolist(),
                    'secteurs': [list(map(int, m['secteurs']))] * 6,
                    'delta_e': {'ajustement_paires_dE2000': m['dE2000'], 'transfert_colorchecker_D40_dE2000': m['transfert_colorchecker_dE2000'],
                                'lecture': '"avant" (before) = matrix + curve only, "après" (after) = with the 16-sector stage; '
                                           'held out = 1 image out of 4, never seen by the fitting (only its exposure gain is fitted on it)'
                                           + (f'; constrained fit: |coefficient| ≤ {m["borne_matrice"]:.0f}/512 on the 6 derived '
                                              'matrices (register of the chip: 1,023)' if m.get('borne_matrice') else '')},
                    'sources': [src, 'Fitting: outils/rendus.py etage (matrix, curve, 16 sectors, gain per image, neighbors smoothed)',
                                'Transfer to the D40: camspec spectral sensitivities (Jiang et al. 2013, EPFL, CC BY-NC-SA)',
                                '16-sector stage: probes 1 and 2 (README, V1: renderings)'],
                    'notes': 'Curve stretched at the input so that a gray rendered at 118/255 by the IIIa Normal curve keeps that rendering '
                             '(same exposure as the D40). Hue of the white of the rendering not carried over (rows = 512).'}
    # Tri-X: purchased preset, verified on Thomas's exports
    t = json.loads(pathlib.Path(trix).read_text())
    w_srgb, (xd, diag), _ = films_nb.melange_look(look)
    courbe_tx = films_nb.courbe_d40(t['courbe_livree'], c17)
    w = np.asarray(t['poids_D40'])
    sens = films_nb.ms.lire_camspec(camspec)
    w_fiche, e_fiche = films_nb.poids('trix', sens)
    rec['tri-x'] = {'matrices': [entiers(np.tile(r[:1], (3, 1))) for r in
                                 [np.atleast_2d(w @ np.linalg.inv(F[REF]) @ F[n]) for n in EMPLACEMENTS]],
                    'courbe': np.maximum.accumulate(courbe_tx).tolist(), 'secteurs': [[0] * 64] * 6,
                    'delta_e': {'paires_preset_dE2000': {'melange_du_profil_courbe_ajustee': t['dE2000_melange_du_profil'],
                                                           'melange_libre_courbe_ajustee': t['dE2000_melange_libre']},
                                'lecture': 'Thomas\'s JPEG exports developed with the Tri-X preset (16 RAW + JPEG pairs, '
                                           '645D, D750, X2D, GR III), exposure gain per image. Curve delivered: '
                                           + json.dumps(t['dE2000_courbe_livree']) + '; diagonal of the profile ∘ IIIa curve alone: '
                                           + json.dumps(t['dE2000_courbe_composee']) + ' (shadows too blocked); IIIa curve without the preset: '
                                           + json.dumps(t['dE2000_courbe_IIIa_sans_preset'])},
                    'ombres': {'exports_preset_pct_pixels_sous_2_et_10_pourcent': t['exports_pct_pixels_sous_2_et_10_pourcent'],
                               'lecture': 'Same RAWs passed through the recipe: 1.2% and 8.2% (medians), against 4.7% and 13.2% with only the '
                                          'composition diagonal ∘ IIIa curve (corrected in October 2026).'},
                    'poids_D40_RGB': w.round(4).tolist(),
                    'controle_fiche_kodak': {'poids_D40_RGB': w_fiche.round(4).tolist(), 'ecart_median_relatif': round(e_fiche, 3),
                                             'lecture': 'The Kodak datasheet (sensitivity per energy) gives a film much more sensitive to blue than the purchased preset.'},
                    'sources': ['Purchased Tri-X preset (Lightroom Look profile), a preset the author liked a lot: its rendering is imitated for a very particular use, no file or code of it is redistributed. '
                                'None of the raw content of the profile is copied: only the channel mix deduced from it '
                                f'(linear sRGB {[round(v, 3) for v in w_srgb]}) and its curve composed with that of the D40.',
                                'Verification: Thomas\'s JPEG exports (Lightroom catalog, Look field = the Tri-X preset), outils/films_nb.py paires',
                                'Check: Kodak Professional Tri-X 320 and 400, datasheet F-4017 (October 2021)'],
                    'notes': 'Black and white through the matrix alone (three identical rows) and the stage at zero (t1..t4 = 0: '
                             'zero chroma). Curve: above 0.25 (linear signal, white = 1), diagonal of the purchased preset '
                             'applied to the IIIa Normal curve; below 0.12, curve read on the histograms of the exports (the shadows '
                             'that Lightroom and Thomas open up); join between the two; gray rendered at 118/255 like the D40.'}
    w_hp5, e_hp5 = films_nb.poids('hp5', sens)
    c_hp5, info = films_nb.courbe('hp5', c17)
    rec['hp5'] = {'matrices': [entiers(np.tile(np.atleast_2d(w_hp5 @ np.linalg.inv(F[REF]) @ F[n]), (3, 1))) for n in EMPLACEMENTS],
                  'courbe': c_hp5.tolist(), 'secteurs': [[0] * 64] * 6,
                  'delta_e': {'ajustement_spectral_ecart_median_relatif': round(e_hp5, 3),
                              'lecture': 'No measured target (no HP5 preset, no pairs): median relative difference between '
                                         'the response of the film and its reconstruction by the D40\'s RGB, over 624 reflectances (ColorChecker + smooth spectra).'},
                  'poids_D40_RGB': w_hp5.round(4).tolist(), 'tirage': info,
                  'sources': ['Ilford HP5 Plus, Ilford technical datasheet (2010): tungsten spectrogram 2,850 K, characteristic curve '
                              '(Ilfotec HC 1+31, 6 min 30, 20 °C)', 'Sensitivities of the D40: camspec (Jiang et al. 2013)',
                              'Print: grade 2 paper (ISO 6846, R 1.10), Dmin 0.05, Dmax 2.10; outils/films_nb.py'],
                  'notes': 'Uncertain reading of the spectrogram (height taken as a linear response to tungsten, then divided by '
                           'the blackbody at 2,850 K): film very sensitive to blue, light skies, darker skin tones and greens.'}
    import re
    import rendus
    dossier = lambda s: re.search(r'\((/[^)]*)\)', s).group(1)
    for nom in ORDRE[1:]:  # shoulder for the 5 presets, not for Nikon
        rec[nom]['courbe_sans_epaule'] = rec[nom]['courbe']
        rec[nom]['courbe'] = epaule(rec[nom]['courbe']).tolist()
        rec[nom]['seuil_blanc_250_il'] = {'sans_epaule': seuil_blanc_il(rec[nom]['courbe_sans_epaule']),
                                          'avec_epaule': seuil_blanc_il(rec[nom]['courbe'])}
        cs_ = {'sans_epaule': rec[nom]['courbe_sans_epaule'], 'avec_epaule': rec[nom]['courbe']}
        if nom in mesures:
            m = json.loads(pathlib.Path(mesures[nom][0]).read_text())
            rec[nom]['delta_e']['epaule_dE2000'] = rendus.noter_courbes_d40(dossier(m['source']), m, cs_)
        elif nom == 'tri-x':
            rec[nom]['delta_e']['epaule_dE2000'] = films_nb.noter_courbes_paires(dossier(t['source']), look, cs_)
        propre = rec[nom]['seuil_blanc_250_il']['sans_epaule'] is not None and np.array_equal(
            np.asarray(rec[nom]['courbe'][:3648]), np.asarray(rec[nom]['courbe_sans_epaule'][:3648]))
        rec[nom]['epaule'] = (('The measured curve already has its shoulder (250/255 reached at most 0.1 EV before the generic shoulder): kept '
                               'as is, only the last sixth of an EV rises to white (4095 at full scale).') if propre else
                              (f'Film-type shoulder: measured curve up to {EPAULE_IL} EV below full scale, then compression '
                               'soft up to white, reached only at full scale.')) + (
                              ' recettes_v1.epaule; "courbe_sans_epaule": the measured curve alone; seuil_blanc_250_il: input, '
                              'in EV below full scale, from which the curve renders 250/255 or more.')
    for nom in ORDRE:
        r = rec[nom]
        r = {'nom': NOMS[nom], **r}
        (V1 / f'{nom}.json').write_text(json.dumps(r, ensure_ascii=False, indent=1))
    controler()


# Ranges of the chip's registers (preglages_v1.signe_grandeur: magnitude + sign bit): matrix 10 bits + sign
# (|coef| ≤ 1,023 at scale 512), sectors 9 bits + sign (≤ 511). Margin wanted for the matrices: 1,000.
REGISTRE_MATRICE, MARGE_MATRICE, REGISTRE_SECTEURS = 1023, 1000, 511


def verifier(nom, r):
    """Check of a recipe; ValueError at the first defect (before the build, which would refuse them)."""
    def exiger(cond, msg):
        if not cond:
            raise ValueError(f'{nom} : {msg}')
    m, c, sec = r['matrices'], r['courbe'], r['secteurs']
    exiger(len(m) == 6 and all(len(x) == 9 for x in m), 'matrices = 6 × 9')
    exiger(all(sum(x[3 * i:3 * i + 3]) == 512 for x in m for i in range(3)), 'each matrix row is 512')
    cmax = max(abs(v) for x in m for v in x)
    exiger(cmax <= REGISTRE_MATRICE, f'matrix coefficient {cmax} > {REGISTRE_MATRICE} (register: 10 bits + sign)')
    exiger(cmax <= MARGE_MATRICE, f'matrix coefficient {cmax} > {MARGE_MATRICE} (margin below the 1,023 of the register)')
    exiger(len(c) == 4096 and min(c) >= 0 and max(c) <= 4095, 'courbe = 4,096 values from 0 to 4,095')
    exiger(all(y >= x for x, y in zip(c, c[1:])), 'non-increasing curve')
    if nom != 'nikon':
        exiger(c[-1] == 4095 and c[-200] < 4095, 'shoulder (white at full scale only)')
        k = int(4095 * 2 ** EPAULE_IL)
        exiger(c[:k - 2] == r['courbe_sans_epaule'][:k - 2], 'the curve changes only above the shoulder')
    exiger(len(sec) == 6 and all(len(x) == 64 for x in sec), 'secteurs = 6 × 64')
    smax = max(abs(v) for x in sec for v in x)
    exiger(smax <= REGISTRE_SECTEURS, f'sector value {smax} > {REGISTRE_SECTEURS} (register: 9 bits + sign)')
    exiger('delta_e' in r and bool(r['sources']), 'delta_e and sources')
    if nom in ('tri-x', 'hp5'):
        exiger(all(x[0:3] == x[3:6] == x[6:9] for x in m) and all(set(x) == {0} for x in sec), 'B&W: three equal rows, stage at zero')


def controler():
    for nom in ORDRE:
        verifier(nom, json.loads((V1 / f'{nom}.json').read_text()))
    print('recipes v1: format OK')


def self_test():
    """Check of the written files, then fabricated cases that must fail (bounds of the registers)."""
    import copy
    controler()
    base = json.loads((V1 / 'nikon.json').read_text())
    cas = {'matrix 1,100': lambda r: r['matrices'][2].__setitem__(slice(0, 3), [1100, -500, -88]),
           'matrix 1,010 (register yes, margin no)': lambda r: r['matrices'][0].__setitem__(slice(0, 3), [1010, -410, -88]),
           'sector 600': lambda r: r['secteurs'][4].__setitem__(48 + 13, 600),
           'sector −512': lambda r: r['secteurs'][1].__setitem__(20, -512)}
    for lib, f in cas.items():
        r = copy.deepcopy(base)
        f(r)
        try:
            verifier('nikon', r)
        except ValueError as e:
            assert ('matrice' in lib) == ('matrice' in str(e)), (lib, e)
            continue
        raise AssertionError(f'case " {lib}" wrongly accepted')
    r = copy.deepcopy(base)
    r['matrices'][0][0:3] = [1000, -400, -88]
    r['secteurs'][0][0] = 511
    verifier('nikon', r)  # at the bounds: accepted
    print('recipes v1: bounds of the registers OK (4 cases refused, 1 accepted)')


def rendu(nom, cam, emplacement=1, sans_epaule=False):
    mat, courbe, jeu = sm.recette(V1 / f'{nom}.json', emplacement)
    if sans_epaule and nom != 'nikon':
        courbe = json.loads((V1 / f'{nom}.json').read_text())['courbe_sans_epaule']
    return sm.rendre(cam, mat, courbe, 1.0, jeu)


def planche(nefs):
    from PIL import Image, ImageDraw, ImageFont
    import figures_v1 as fg
    lignes = []
    for nef in nefs:
        cam = sm.camera(nef, half=True)
        vues = [(NOMS[n], Image.fromarray((rendu(n, cam) * 255 + .5).astype(np.uint8))) for n in ORDRE]
        # 1080p sheet per NEF: 3 × 2
        im = Image.new('RGB', (1920, 1080), 'white')
        d = ImageDraw.Draw(im)
        d.text((40, 18), f'Six presets, one photo from the D40 ({pathlib.Path(nef).stem})', fill=(20, 20, 20), font=fg.police(38, True))
        cw, ch = 600, 470
        for k, (t, v) in enumerate(vues):
            p = v.copy(); p.thumbnail((cw, ch - 50))
            x, y = 40 + (k % 3) * (cw + 20), 80 + (k // 3) * ch
            im.paste(p, (x + (cw - p.width) // 2, y))
            d.text((x + (cw - d.textlength(t, font=fg.police(30))) / 2, y + p.height + 6), t, fill=(30, 30, 30), font=fg.police(30))
        im.save(V1 / f'comparaison-{pathlib.Path(nef).stem}.jpg', quality=90)
        lignes.append(vues)
    # complete sheet: one row per NEF, one column per preset
    cw = 480
    hs = []
    for vues in lignes:
        v = vues[0][1]
        hs.append(int(cw * v.height / v.width))
    H = 90 + sum(h + 16 for h in hs)
    W = 20 + len(ORDRE) * (cw + 12)
    im = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(im)
    for k, n in enumerate(ORDRE):
        t = NOMS[n]
        d.text((20 + k * (cw + 12) + (cw - d.textlength(t, font=fg.police(30, True))) / 2, 30), t, fill=(20, 20, 20), font=fg.police(30, True))
    y = 90
    for vues, h in zip(lignes, hs):
        for k, (t, v) in enumerate(vues):
            im.paste(v.resize((cw, h), Image.LANCZOS), (20 + k * (cw + 12), y))
        y += h + 16
    im.save(V1 / 'comparaison.jpg', quality=90)
    print('planche', im.size)


def saturation_raw(nef):
    """Mask, on LibRaw's half-size grid (not rotated), of the pixels of which one photosite of the 2×2 square is saturated."""
    import rawpy
    r = rawpy.imread(str(nef))
    a = r.raw_image_visible.astype(np.float32)
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    sat = (a[:h, :w] >= 0.98 * r.white_level).reshape(h // 2, 2, w // 2, 2).any((1, 3))
    return sat


def hautes_lumieres(nefs, seuil=250 / 255):
    """Share of the pixels ≥ 250 on the three channels: camera JPEG (in the NEF), simulated Nikon, each preset without
    and with shoulder; and, for the whites remaining with shoulder, the share due to clipping by the balance alone
    (one channel at 1 after the balance, no saturated photosite) and to the saturated sensor."""
    from PIL import Image
    res = {}
    for nef in nefs:
        cam = sm.camera(nef, half=True, tourner=False)
        sat = saturation_raw(nef)
        hh, ww = min(sat.shape[0], cam.shape[0]), min(sat.shape[1], cam.shape[1])
        cam, sat = cam[:hh, :ww], sat[:hh, :ww]
        J = np.asarray(sm.jpeg_boitier(nef).resize((ww, hh), Image.BOX), np.float32) / 255
        blanc = lambda a: float(100 * (a >= seuil).all(-1).mean())
        clip_bal = (cam >= 0.999).any(-1) & ~sat
        d = {'raw_sature_pct': round(float(100 * sat.mean()), 1), 'ecretage_balance_seule_pct': round(float(100 * clip_bal.mean()), 1),
             'jpeg_boitier': round(blanc(J), 1), 'nikon_simule': round(blanc(rendu('nikon', cam)), 1)}
        for n in ORDRE[1:]:
            avec = rendu(n, cam)
            b = (avec >= seuil).all(-1)
            d[n] = {'sans_epaule': round(blanc(rendu(n, cam, sans_epaule=True)), 1), 'avec_epaule': round(float(100 * b.mean()), 1),
                    'dont_capteur_sature': round(float(100 * (b & sat).sum() / max(b.sum(), 1)), 0),
                    'dont_balance_seule': round(float(100 * (b & clip_bal).sum() / max(b.sum(), 1)), 0)}
        res[pathlib.Path(nef).stem] = d
    return res


def planche_hautes(nefs):
    """1080p sheet per NEF on the most blown area: Nikon, Hasselblad without then with shoulder; saturated photosites
    of the RAW in red, Tri-X without then with shoulder. Share of white = pixels ≥ 250 on the three channels, in the frame."""
    from PIL import Image, ImageDraw
    from scipy.ndimage import uniform_filter
    import figures_v1 as fg
    import rawpy
    for nef in nefs:
        cam = sm.camera(nef, half=True, tourner=False)
        sat = saturation_raw(nef)
        hh, ww = min(sat.shape[0], cam.shape[0]), min(sat.shape[1], cam.shape[1])
        cam, sat = cam[:hh, :ww], sat[:hh, :ww]
        k = {3: 2, 5: 1, 6: -1}.get(rawpy.imread(str(nef)).sizes.flip, 0)
        cam, sat = np.rot90(cam, k).copy(), np.rot90(sat, k).copy()
        nik = rendu('nikon', cam)
        rouge = np.where(sat[..., None], np.array([0.85, 0.1, 0.1], np.float32), nik)
        brule = uniform_filter((nik >= 250 / 255).all(-1).astype(float), size=(nik.shape[0] // 3, nik.shape[1] // 3))
        cy, cx = np.unravel_index(np.argmax(brule), brule.shape)
        h, w = nik.shape[0] // 2, int(nik.shape[0] // 2 * 600 / 430)
        y0, x0 = int(np.clip(cy - h // 2, 0, nik.shape[0] - h)), int(np.clip(cx - w // 2, 0, nik.shape[1] - w))
        cad = lambda a: Image.fromarray((np.clip(a[y0:y0 + h, x0:x0 + w], 0, 1) * 255 + .5).astype(np.uint8)).resize((600, 430), Image.LANCZOS)
        vues = [('Nikon (factory IIIa)', nik), ('Hasselblad without shoulder', rendu('hasselblad', cam, sans_epaule=True)),
                ('Hasselblad with shoulder', rendu('hasselblad', cam)), ('Saturated sensor (in red)', rouge),
                ('Tri-X without shoulder', rendu('tri-x', cam, sans_epaule=True)), ('Tri-X with shoulder', rendu('tri-x', cam))]
        im = Image.new('RGB', (1920, 1080), 'white')
        d = ImageDraw.Draw(im)
        d.text((40, 16), f'Highlights: a film shoulder ({pathlib.Path(nef).stem}, most blown area)', fill=(20, 20, 20), font=fg.police(36, True))
        for k, (t, a) in enumerate(vues):
            x, y = 40 + (k % 3) * 620, 80 + (k // 3) * 495
            im.paste(cad(a), (x, y))
            if a is rouge:
                pc = 100 * sat[y0:y0 + h, x0:x0 + w].mean()
                d.text((x, y + 436), f'{t} : {pc:.0f}% of the frame', fill=(30, 30, 30), font=fg.police(28))
                continue
            pc = 100 * (a[y0:y0 + h, x0:x0 + w] >= 250 / 255).all(-1).mean()
            d.text((x, y + 436), f'{t} : {pc:.0f}% white', fill=(30, 30, 30), font=fg.police(28))
        im.save(V1 / f'hautes-lumieres-{pathlib.Path(nef).stem}.jpg', quality=90)


def planche_sous_exposition(nefs, il=-2 / 3):
    """1080p sheet: one row per NEF, Hasselblad at 0 EV, Hasselblad and Tri-X at `il` (gain 2^il on the RAW, shoulder,
    no lifting of the midtones). The saturated areas of the RAW have no detail to render: they become a uniform
    light gray, where a real shot at `il` would have detail (except beyond −il EV above saturation)."""
    from PIL import Image, ImageDraw
    import figures_v1 as fg
    g = 2.0 ** il
    im = Image.new('RGB', (1920, 1080), 'white')
    d = ImageDraw.Draw(im)
    d.text((40, 16), f'Underexposing by {abs(il):.2f} EV with the shoulder, without lifting the midtones'.replace('0.67', '2/3'),
           fill=(20, 20, 20), font=fg.police(36, True))
    hl = (1080 - 80) // len(nefs)
    for i, nef in enumerate(nefs):
        cam = sm.camera(nef, half=True)
        vues = [('Hasselblad, 0 EV', rendu('hasselblad', cam)), ('Hasselblad, −2/3 EV', rendu('hasselblad', cam * g)),
                ('Tri-X, −2/3 EV', rendu('tri-x', cam * g))]
        for k, (t, a) in enumerate(vues):
            p_ = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
            p_.thumbnail((600, hl - 66))
            x, y = 40 + k * 620, 76 + i * hl
            im.paste(p_, (x + (600 - p_.width) // 2, y))
            y_ = a @ np.array([.2126, .7152, .0722], np.float32)
            pc = 100 * (a >= 250 / 255).all(-1).mean()
            d.text((x, y + p_.height + 4), f'{pathlib.Path(nef).stem} · {t}', fill=(20, 20, 20), font=fg.police(26, True))
            d.text((x, y + p_.height + 34), f'median {255 * np.median(y_):.0f}/255, white (≥ 250) {pc:.0f} %',
                   fill=(40, 40, 40), font=fg.police(24))
    im.save(V1 / 'sous-exposition-2-3-IL.jpg', quality=90)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', nargs='?', choices=['ecrire', 'planche', 'hautes', 'planche-hautes', 'sous-exposition'])
    ap.add_argument('args', nargs='*')
    for k in ('cc', 'pf', 'hncs', 'trix', 'camspec', 'look'):
        ap.add_argument('--' + k)
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.action == 'ecrire':
        ecrire(a.cc, a.pf, a.hncs, a.trix, a.camspec, a.look)
    elif a.action == 'hautes':
        print(json.dumps(hautes_lumieres(a.args), ensure_ascii=False, indent=1))
    elif a.action == 'planche-hautes':
        planche_hautes(a.args)
    elif a.action == 'sous-exposition':
        planche_sous_exposition(a.args)
    else:
        planche(a.args)


if __name__ == '__main__':
    sys.exit(main())
