#!/usr/bin/env python3
"""Black and white renderings of the D40 (Tri-X 400, HP5 Plus, FP4 Plus): R, G, B weighting of the matrix (three identical
rows, hence gray output) and tone curve, from the film datasheets and a standard print.

Sources (collected in October 2026, curves digitized by hand or by pixel on the datasheets' graphs):
- Kodak Professional Tri-X 320 and 400, datasheet F-4017 (Kodak Alaris, October 2021): "Spectral Sensitivity
  Curves", curve D = 1.0 above fog (log sensitivity, sensitivity = 1 / exposure in erg/cm²);
  "Characteristic Curves, Tri-X 400 / 400TX 35 mm", T-MAX developer, 6 min at 20 °C (contrast index
  ≈ 0.56, the one the datasheet aims for).
  https://kodakprofessional.com/sites/default/files/wysiwyg/film/f4017_trix_320400.pdf
- Ilford HP5 Plus, Ilford technical datasheet (June 2010): "Wedge spectrogram to tungsten light (2850 K)",
  read as a relative linear response to a 2,850 K source (divided by the 2,850 K blackbody to
  get back to a sensitivity per energy); "Characteristic curves", Ilfotec HC 1+31, 6 min 30 at 20 °C.
  https://www.ilfordphoto.com/amfile/file/download/file/1903/product/691/ (copy read: kennethleegallery.com/pdf/HP5Plus.pdf)
- Ilford FP4 Plus, Ilford datasheet of April 2004 (vector graphs, read in the PDF by fiches_vectorielles.py,
  full data in recherche/donnees-films/fp4-plus.json; the Ilford datasheet of November 2018 reuses the same
  graphs as images): "Wedge spectrogram to tungsten light (2850K)", same reading as HP5; "Characteristic
  curve", Ilfotec HC 1+31, 8 min at 20 °C. https://125px.com/docs/film/ilford/FP4+-200404.pdf
- Spectral sensitivities of the D40: camspec database (Jiang et al. 2013), see matrices_spectrales.py.
- Print: grade 2 paper, ISO 6846 (exposure range R 100 to 120 for grade 2, here 1.10 log), Dmin 0.05,
  Dmax 2.10 (glossy RC paper), logistic curve in log exposure; the paper's black and white brought to 0 and
  255 (like a scan of a print). Print exposure: a gray that the D40's IIIa curve renders at 118/255 keeps that rendering.

Tri-X, target from the purchased preset (October 2026, Thomas's instruction): Look profile of a purchased Tri-X preset
(a preset the author liked a lot; none of its raw content is copied into the project).
The profile is a 32³ RGB table (dng_big_table format of the DNG SDK: custom base 85, zlib, differences from identity as
uint16), sRGB primaries and gamma, gray output. The channel mix (linear sRGB) and its
diagonal are extracted from it; the complete curve (with Lightroom's base curve) is fitted on Thomas's JPEG
exports developed with this profile (RAW + JPEG pairs, per-image gain), like the color renderings.

  films_nb.py poids <camspec.txt>          D40 weightings for each film (D65)
  films_nb.py srgb                         channel mix in linear sRGB for each film (D65), constants
                                           and data read exactly in the PDFs ("_fiche")
  films_nb.py tonale                       film + print curve for each film and each published development of
                                           Tri-X 400 35 mm (T-MAX, D-76), independent of the camera (JSON)
  films_nb.py look <profile.xmp>           channel mix and diagonal of a B&W Look profile
  films_nb.py paires <samples> <camspec.txt> <profile.xmp> <list.tsv RAW<tab>JPEG>   Tri-X from the purchased preset: fit
      on the exports (uniform blocks for the mix and the ΔE, histograms of the whole images for the shadows)
  films_nb.py --self-test
"""
import argparse
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import matrices_spectrales as ms  # noqa: E402

# Tri-X 400: log10 sensitivity (D = 1.0 above fog), F-4017 p. 8
TRIX_SPECTRE = {300: 2.50, 350: 2.70, 370: 2.72, 380: 2.72, 390: 2.72, 400: 2.71, 410: 2.70, 420: 2.68, 430: 2.66,
                440: 2.62, 450: 2.58, 460: 2.53, 470: 2.46, 480: 2.37, 490: 2.29, 500: 2.24, 510: 2.24, 520: 2.28,
                530: 2.33, 540: 2.37, 550: 2.41, 560: 2.44, 570: 2.46, 580: 2.46, 590: 2.42, 600: 2.38, 610: 2.40,
                620: 2.42, 630: 2.34, 640: 1.95, 650: 1.15, 660: 0.40, 670: -3.0}
# HP5 Plus: tungsten 2,850 K spectrogram, relative height (Ilford datasheet p. 1)
HP5_SPECTROGRAMME = {353: 0.0, 367: 0.27, 385: 0.59, 400: 0.71, 422: 0.78, 450: 0.81, 477: 0.81, 503: 0.78, 523: 0.84,
                     550: 0.94, 573: 0.99, 587: 0.96, 601: 0.92, 619: 0.94, 632: 0.92, 638: 0.69, 645: 0.36, 655: 0.0}
# FP4 Plus: tungsten 2,850 K spectrogram (2004 Ilford datasheet p. 1, zero of the axis taken from tick marks 0.5 and 1.0;
# the curve crosses that zero at 367 and 664 nm)
FP4_SPECTROGRAMME = {367: 0.0, 370: 0.062, 380: 0.194, 390: 0.288, 400: 0.392, 410: 0.44, 420: 0.46, 430: 0.509, 440: 0.578,
                     450: 0.641, 460: 0.67, 470: 0.681, 480: 0.68, 490: 0.671, 500: 0.653, 510: 0.647, 520: 0.694, 530: 0.74,
                     540: 0.747, 550: 0.749, 560: 0.794, 570: 0.845, 580: 0.904, 590: 0.949, 600: 0.972, 605: 0.974,
                     610: 0.969, 620: 0.936, 630: 0.935, 635: 0.875, 640: 0.752, 650: 0.467, 660: 0.135, 664: 0.0}
# Characteristic curves: (log H, density). Tri-X: absolute log lux·s; HP5, FP4: relative log (datasheet).
TRIX_CC = [(-3.45, 0.30), (-3.32, 0.31), (-3.08, 0.33), (-2.96, 0.34), (-2.84, 0.37), (-2.71, 0.40), (-2.59, 0.45),
           (-2.47, 0.50), (-2.35, 0.56), (-2.23, 0.62), (-2.10, 0.69), (-1.98, 0.75), (-1.86, 0.82), (-1.74, 0.89),
           (-1.62, 0.96), (-1.49, 1.03), (-1.37, 1.11), (-1.25, 1.19), (-1.13, 1.26), (-1.01, 1.34), (-0.88, 1.41),
           (-0.76, 1.49), (-0.64, 1.56), (-0.52, 1.63), (-0.40, 1.71), (-0.27, 1.77), (-0.15, 1.84), (-0.03, 1.91),
           (0.09, 1.97), (0.21, 2.03), (0.34, 2.09)]
HP5_CC = [(0.03, 0.165), (0.45, 0.165), (0.56, 0.17), (0.66, 0.179), (0.77, 0.192), (0.87, 0.214), (0.98, 0.237),
          (1.09, 0.272), (1.19, 0.308), (1.30, 0.353), (1.40, 0.406), (1.51, 0.469), (1.62, 0.527), (1.72, 0.598),
          (1.83, 0.670), (1.93, 0.741), (2.04, 0.812), (2.14, 0.884), (2.25, 0.951), (2.36, 1.013), (2.46, 1.089),
          (2.57, 1.152), (2.67, 1.223), (2.78, 1.295), (2.89, 1.357), (2.99, 1.429), (3.10, 1.496), (3.20, 1.562),
          (3.31, 1.629), (3.42, 1.696), (3.52, 1.763), (3.63, 1.830), (3.73, 1.897), (3.84, 1.969), (3.95, 2.031),
          (4.05, 2.098)]
FP4_CC = [(0.07, 0.081), (0.8, 0.083), (0.9, 0.09), (1.0, 0.104), (1.1, 0.132), (1.2, 0.169), (1.3, 0.211), (1.4, 0.258),
          (1.5, 0.311), (1.6, 0.368), (1.7, 0.426), (1.8, 0.487), (1.9, 0.551), (2.0, 0.621), (2.1, 0.696), (2.2, 0.773),
          (2.3, 0.852), (2.4, 0.931), (2.5, 1.008), (2.6, 1.087), (2.7, 1.171), (2.8, 1.257), (2.9, 1.342), (3.0, 1.425),
          (3.1, 1.501), (3.2, 1.571), (3.3, 1.636), (3.4, 1.696), (3.5, 1.748), (3.6, 1.792), (3.7, 1.825), (3.8, 1.848),
          (3.9, 1.862), (4.0, 1.868), (4.16, 1.868)]
SPECTROGRAMMES = {'hp5': HP5_SPECTROGRAMME, 'fp4': FP4_SPECTROGRAMME}
SPECTRES_LOG = {'trix': TRIX_SPECTRE}
CC = {'trix': TRIX_CC, 'hp5': HP5_CC, 'fp4': FP4_CC}
DONNEES = pathlib.Path(__file__).resolve().parent.parent / 'recherche' / 'donnees-films'


def pente_moyenne(cc, d=1.5):
    """Mean slope between fog + 0.1 and 1.5 log further on (definition of G-bar)."""
    cc = np.array(cc)
    voile = cc[:, 1].min()
    lv = np.interp(voile + 0.1, cc[:, 1], cc[:, 0])
    return (np.interp(lv + d, cc[:, 0], cc[:, 1]) - (voile + 0.1)) / d


def interpoler_pente(cc_a, cc_b, cible):
    """Curve between two published development times (same log H axis), at the target mean slope."""
    a, b = np.array(cc_a), np.array(cc_b)
    x = a[:, 0]
    yb = np.interp(x, b[:, 0], b[:, 1])
    from scipy.optimize import brentq
    t = brentq(lambda t: pente_moyenne(np.c_[x, (1 - t) * a[:, 1] + t * yb]) - cible, -0.5, 1.5)
    return [(float(u), float(v)) for u, v in zip(x, (1 - t) * a[:, 1] + t * yb)]


def fiches_exactes():
    """Adds the data read exactly in the vector PDFs (recherche/donnees-films/): 'trix_fiche' and
    'hp5_fiche' (same conditions as the constants above), and the development variants of Tri-X 400
    35 mm ('trix_tmax_7', 'trix_d76_8', etc.). Returns the list of the names added."""
    import json
    t = json.loads((DONNEES / 'tri-x-f4017-2021.json').read_text(encoding='utf-8'))
    h = json.loads((DONNEES / 'hp5-plus.json').read_text(encoding='utf-8'))
    pts = lambda c: [tuple(p) for p in c]
    noms = []
    sp = t['sensibilites_spectrales']['D=1.0>Gross Fog']
    for nom, rev in (('tmax', 'tri-x_400_35mm_T-MAX'), ('d76', 'tri-x_400_35mm_D-76')):
        for cle, c in t['courbes_caracteristiques'][rev].items():
            if cle.endswith('minutes'):
                n = f'trix_{nom}_{cle.split()[0]}'
                CC[n], SPECTRES_LOG[n] = pts(c), dict(pts(sp))
                noms.append(n)
    CC['trix_fiche'], SPECTRES_LOG['trix_fiche'] = CC['trix_tmax_6'], dict(pts(sp))
    # "normal" development in Ilford's sense (mean slope ≈ 0.62, liquid developers datasheet of June 2010):
    # Tri-X in DD-X or in Rodinal at their recommended times, for lack of a published curve (hypothesis), interpolated between
    # two D-76 times then between two T-MAX times
    for nom, (a, b) in (('trix_g062_d76', ('trix_d76_8', 'trix_d76_10')), ('trix_g062_tmax', ('trix_tmax_7', 'trix_tmax_9'))):
        CC[nom], SPECTRES_LOG[nom] = interpoler_pente(CC[a], CC[b], 0.62), dict(pts(sp))
        noms.append(nom)
    CC['hp5_fiche'] = pts(h['courbe_caracteristique']['points'])
    SPECTROGRAMMES['hp5_fiche'] = {l: max(v, 0.0) for l, v in h['spectrogramme']['points']}
    return ['trix_fiche', 'hp5_fiche'] + noms
# ISO speed point (density fog + 0.1) and mid-gray about 1.0 log higher (ISO 6, metering K = 12.5)
PAPIER = {'dmin': 0.05, 'dmax': 2.10, 'R': 1.10}
LAMBDA = np.arange(400, 721, 10)


def sensibilite(film):
    """Relative spectral sensitivity per energy, 400 to 720 nm (steps of 10 nm, like camspec)."""
    import colour
    if film.startswith('trix'):
        l, v = zip(*sorted(SPECTRES_LOG[film].items()))
        s = 10 ** np.interp(LAMBDA, l, v)
    else:
        l, v = zip(*sorted(SPECTROGRAMMES[film].items()))
        h = np.interp(LAMBDA, l, v, left=0, right=0)
        s = h / colour.sd_blackbody(2850, ms.FORME).values
    return s / s.max()


def sens_srgb():
    """"Sensitivities" of a camera that would see in linear sRGB (CIE 1931 2° → sRGB), 3 × 33: with poids(), gives
    the channel mix in linear sRGB that imitates a film."""
    import colour
    cmf = colour.MSDS_CMFS['CIE 1931 2 Degree Standard Observer'].copy().align(ms.FORME).values
    return ms.XYZ_VERS_SRGB @ cmf.T


def reflectances(n=600, graine=0):
    """ColorChecker (Ohta) + random smooth spectra (sums of Gaussians), to fit weightings."""
    import colour
    cc = colour.SDS_COLOURCHECKERS['ColorChecker N Ohta']
    R = [sd.copy().align(ms.FORME).values for sd in cc.values()]
    rng = np.random.default_rng(graine)
    for _ in range(n):
        r = np.full(len(LAMBDA), rng.uniform(0.02, 0.3))
        for _ in range(rng.integers(1, 4)):
            r += rng.uniform(0.1, 0.8) * np.exp(-0.5 * ((LAMBDA - rng.uniform(380, 740)) / rng.uniform(15, 90)) ** 2)
        R.append(np.clip(r, 0.01, 0.98))
    return np.array(R)


def poids(film, sens, illuminant='D65'):
    """Weighting (R, G, B) of the D40's balanced camera RGB that reproduces the film's response (white = 1, sum 1)."""
    import colour
    E = colour.SDS_ILLUMINANTS[illuminant].copy().align(ms.FORME).values
    R = reflectances()
    cam = (R * E) @ sens.T / (E @ sens.T)
    S = sensibilite(film)
    y = (R * E) @ S / (E @ S)
    # relative least squares, weightings ≥ 0 and sum = 1 (white stays white, no amplified noise)
    from scipy.optimize import minimize
    f = lambda w: np.mean(((cam @ w - y) / y) ** 2)
    r = minimize(f, np.full(3, 1 / 3), method='SLSQP', bounds=[(0, 1)] * 3,
                 constraints=[{'type': 'eq', 'fun': lambda w: w.sum() - 1}])
    w = r.x
    err = np.abs(cam @ w - y) / y
    return w, float(np.median(err))


def logistique_papier(logE, p=None):
    """Reflection density of the paper (grade 2 by default, PAPIER) as a function of log exposure (0 = middle of the
    curve); p: another paper (dmin, dmax, R = exposure range)."""
    p = PAPIER if p is None else p
    f0, f1 = 0.04 / (p['dmax'] - p['dmin']), 0.9
    s = p['R'] / (np.log(f1 / (1 - f1)) - np.log(f0 / (1 - f0)))
    return p['dmin'] + (p['dmax'] - p['dmin']) / (1 + np.exp(-logE / s))


def courbe(film, ref, gris_cible=118, papier=None):
    """Curve of 4,096 values (scale of the factory curves, 0..4095): input = linear signal of the D40 after
    the B&W matrix (sensor white = 1). The scene's mid-gray is the input where the reference curve
    `ref` (IIIa, Normal step) renders 118/255; it is placed 1.0 log above the film's ISO speed point.
    papier: keys of PAPIER to replace for the print (smaller R = harder grade; lower dmax = matte blacks)."""
    pap = {**PAPIER, **(papier or {})}
    cc = np.array(CC[film])
    voile = cc[:, 1].min()
    logH_vitesse = np.interp(voile + 0.1, cc[:, 1], cc[:, 0])
    logH_gris = logH_vitesse + 1.0
    ref = np.asarray(ref, float)
    v_gris = np.searchsorted(ref, gris_cible / 255 * 4095) / 4095
    v = np.arange(4096) / 4095
    logH = logH_gris + np.log10(np.maximum(v, 1e-6) / v_gris)
    # foot: below the digitized curve, fog density; above, linear extension of the slope
    # (FP4: the datasheet shows a shoulder, density held beyond it)
    pente = 0.0 if film == 'fp4' else (cc[-1, 1] - cc[-4, 1]) / (cc[-1, 0] - cc[-4, 0])
    D = np.where(logH > cc[-1, 0], cc[-1, 1] + pente * (logH - cc[-1, 0]), np.interp(logH, cc[:, 0], cc[:, 1]))
    D_gris = np.interp(logH_gris, cc[:, 0], cc[:, 1])

    def tirage(decal):
        Dp = logistique_papier(decal - D, pap)  # the denser the negative, the less the paper is exposed
        Rp = 10 ** -Dp
        r_blanc, r_noir = 10 ** -pap['dmin'], 10 ** -PAPIER['dmax']  # paper white; reference black: grade 2
        lin = np.clip((Rp - r_noir) / (r_blanc - r_noir), 0, 1)
        return np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * np.clip(lin, 0, None) ** (1 / 2.4) - 0.055)

    # print exposure: the scene's gray comes out at gris_cible
    from scipy.optimize import brentq
    k = int(round(v_gris * 4095))
    decal = brentq(lambda d: tirage(d)[k] * 255 - gris_cible, D_gris - 2, D_gris + 3)
    out = np.maximum.accumulate(tirage(decal)) * 4095
    return np.round(out).astype(int), {'logH_gris': round(float(logH_gris), 2), 'densite_gris': round(float(D_gris), 2),
                                       'v_gris': round(float(v_gris), 4)}


def cible_tonale(film, gris_cible=118):
    """Film + print curve independent of the camera: input = scene in linear sRGB (18% gray → gris_cible/255),
    output encoded sRGB. Returns the table per EV around gray, the table of 257 values (encoded sRGB input, if the
    camera rendered the scene in pure sRGB before the curve: hypothesis), and the markers of the negative's curve."""
    v = np.arange(4096) / 4095
    ref = np.round(oetf(v) * 4095)
    c, info = courbe(film, ref, gris_cible)
    c = c / 4095
    il = np.round(np.arange(-7, 4.01, 1 / 3), 2)
    lin = np.clip(0.18 * 2.0 ** il, 0, 1)
    x = np.linspace(0, 1, 257)
    cc = np.array(CC[film])
    voile = cc[:, 1].min()
    lv = np.interp(voile + 0.1, cc[:, 1], cc[:, 0])
    g = lambda d: (np.interp(lv + d, cc[:, 0], cc[:, 1]) - (voile + 0.1)) / d
    return {'film': film, 'gris_cible_8bits': gris_cible, **info,
            'negatif': {'voile': round(float(voile), 3), 'logH_point_vitesse': round(float(lv), 3),
                        'pente_moyenne_1_5_log': round(float(g(1.5)), 3), 'densite_max_lue': round(float(cc[:, 1].max()), 3)},
            'par_IL': [[float(a), round(float(np.interp(b, v, c)) * 255, 1)] for a, b in zip(il, lin)],
            'table_257_entree_srgb_codee': np.interp(eotf(x), v, c).round(4).tolist()}


# --- Lightroom Look profiles (read-only, internal use) ----------------------------------------------------
B85 = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.-:+=^!/*?`'|()[]{}@%$#"


def lire_look(xmp):
    """RGB table of a Look profile (.xmp): dict(lut (n, n, n, 3) in 0..1, primaires, gamma, div)."""
    import html
    import re
    import struct
    import zlib
    s = html.unescape(re.search(r'crs:Table_[0-9A-F]+="([^"]*)"', pathlib.Path(xmp).read_text(encoding='utf-8')).group(1))
    dec = {c: i for i, c in enumerate(B85)}
    raw = bytearray()
    for i in range(0, len(s), 5):
        ch = s[i:i + 5]
        v = sum(dec[c] * 85 ** k for k, c in enumerate(ch))
        raw += struct.pack('<I', v & 0xFFFFFFFF)[:4 if len(ch) == 5 else len(ch) - 1]
    d = zlib.decompress(bytes(raw[4:]))
    assert len(d) == struct.unpack('<I', raw[:4])[0]
    typ, ver, dims, div = struct.unpack('<4I', d[:16])
    assert typ == 1 and dims == 3
    v = np.frombuffer(d[16:16 + 6 * div ** 3], '<u2').astype(np.int64).reshape(div, div, div, 3)
    nom = (np.arange(div) * 0xFFFF + (div >> 1)) // (div - 1)
    ident = np.stack(np.meshgrid(nom, nom, nom, indexing='ij'), -1)
    prim, gam = struct.unpack('<2I', d[16 + 6 * div ** 3:24 + 6 * div ** 3])
    return {'lut': ((v + ident) & 0xFFFF) / 65535.0, 'primaires': prim, 'gamma': gam, 'div': div}


def eotf(v):
    return np.where(v <= 0.04045, v / 12.92, ((np.clip(v, 0, None) + 0.055) / 1.055) ** 2.4)


def oetf(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055)


def melange_look(xmp):
    """Channel mix of a B&W profile: output ≈ diag(Σ w_c · input_c) in linear sRGB; returns
    (linear sRGB w, diagonal (encoded input → encoded output), median relative difference)."""
    t = lire_look(xmp)
    assert t['primaires'] == 0 and t['gamma'] == 1, 'profile expected in sRGB'
    L = t['lut']
    assert np.ptp(L, -1).max() < 1e-3, 'profile expected in black and white (gray output)'
    L = L[..., 0]
    n = t['div']
    x = np.arange(n) / (n - 1)
    diag = np.maximum.accumulate(np.array([L[i, i, i] for i in range(n)]))
    R, G, B = np.meshgrid(x, x, x, indexing='ij')
    o = L.ravel()
    m = (o > 0.05) & (o < 0.95)
    A = eotf(np.c_[R.ravel(), G.ravel(), B.ravel()])[m]
    y = eotf(np.interp(o, diag + np.arange(n) * 1e-9, x))[m]
    w = np.linalg.lstsq(A, y, rcond=None)[0]
    w = w / w.sum()
    return w, (x, diag), float(np.median(np.abs(A @ w - y) / y))


def histogrammes(liste, fs, I, X, J, w_xyz, ref):
    """Tone curve read on the whole images (matching of the RAW → export quantiles), because uniform
    blocks are lacking in the shadows (noise): that is where the curve matters for the blacks.
    The RAW is brought to the export's exposure by a gain set on the blocks with the curve `ref`.
    Returns (x, y) grouped by classes of log x, and the % of pixels < 2% and < 10% of each export."""
    import os
    import rawpy
    from PIL import Image, ImageOps
    from scipy.optimize import minimize_scalar
    v = np.linspace(0, 1, 4096)
    paires = {}
    for l in pathlib.Path(liste).read_text().splitlines():
        if l.strip():
            raw, jp = l.split('\t')
            paires[os.path.splitext(os.path.basename(jp))[0]] = (raw, jp)
    q = np.r_[np.linspace(0.001, 0.02, 20), np.linspace(0.025, 0.99, 60)]
    XS, YS, noirs = [], [], []
    for k, fch in enumerate(fs):
        m = I == k
        if m.sum() < 300:
            continue
        raw, jp = paires[os.path.basename(fch)[:-4]]
        ys, yj = X[m] @ w_xyz, J[m].mean(1)
        lg = minimize_scalar(lambda lg: np.median(np.abs(np.interp(np.clip(ys * np.exp(lg), 0, 1), v, ref) - yj)),
                             bounds=(-4, 4), method='bounded').x
        x = rawpy.imread(raw).postprocess(half_size=True, output_color=rawpy.ColorSpace.XYZ, gamma=(1, 1), no_auto_bright=True,
                                          use_camera_wb=True, output_bps=16).astype(np.float32) / 65535
        x = np.clip((x @ w_xyz) * np.exp(lg), 0, 1)
        j = np.asarray(ImageOps.exif_transpose(Image.open(jp)).convert('L'), np.float32) / 255
        XS.append(np.quantile(x, q)); YS.append(np.quantile(j, q))
        noirs.append((100 * (j < .02).mean(), 100 * (j < .10).mean()))
    XS, YS = np.concatenate(XS), np.concatenate(YS)
    bords = np.geomspace(5e-4, 1, 30)
    xb, yb = [], []
    for a, b in zip(bords[:-1], bords[1:]):
        m = (XS >= a) & (XS < b)
        if m.sum() >= 3:
            xb.append(np.sqrt(a * b)); yb.append(np.median(YS[m]))
    return np.array(xb), np.maximum.accumulate(np.array(yb)), np.array(noirs)


def paires_preset(dossier, camspec, xmp, liste, par_image=1500):
    """Tri-X from the purchased preset: mix extracted from the profile, curve fitted on Thomas's exports (per-image gain).
    Also returns the fit with a free mix, as a check. 1 image out of 4 held out."""
    import colour
    import rendus
    from scipy.optimize import least_squares, minimize_scalar
    w_srgb, (xd, diag), e_look = melange_look(xmp)
    X, J, I, fs, espace = rendus.charger(dossier, par_image)
    S = colour.RGB_COLOURSPACES[espace]
    cible = colour.XYZ_to_Lab(colour.RGB_to_XYZ(eotf(J), S, ms.D65), ms.D65)
    test = np.arange(len(fs)) % 4 == 3
    tr = ~test[I]
    w_xyz_look = w_srgb @ colour.RGB_COLOURSPACES['sRGB'].matrix_XYZ_to_RGB
    lab = lambda g: colour.XYZ_to_Lab(colour.RGB_to_XYZ(eotf(np.repeat(g[:, None], 3, 1)), colour.RGB_COLOURSPACES['sRGB'], ms.D65), ms.D65)
    imgs = np.flatnonzero(~test)
    pos = np.full(len(fs), -1); pos[imgs] = np.arange(len(imgs))

    def sortie(q, libre, Xs, Is):
        w = q[:3] if libre else w_xyz_look
        o = 3 if libre else 0
        pc = q[o:o + rendus.NK]
        g = np.exp(q[o + rendus.NK:])[pos[Is]]
        return rendus.courbe(pc, (Xs @ w) * g)

    def ajuste(libre):
        q0 = np.r_[w_xyz_look if libre else [], np.zeros(rendus.NK), np.zeros(len(imgs))]
        f = lambda q: (lab(sortie(q, libre, X[tr], I[tr])) - cible[tr]).ravel()
        return least_squares(f, q0, loss='soft_l1', f_scale=3, max_nfev=200).x

    def ecarts(q, libre):
        e_tr = colour.delta_E(lab(sortie(q, libre, X[tr], I[tr])), cible[tr], method='CIE 2000')
        es = []
        for im in np.flatnonzero(test):
            m = I == im
            if not m.any():
                continue
            w = q[:3] if libre else w_xyz_look
            pc = q[(3 if libre else 0):(3 if libre else 0) + rendus.NK]
            e = lambda lg: colour.delta_E(lab(rendus.courbe(pc, (X[m] @ w) * np.exp(lg))), cible[m], method='CIE 2000')
            lg = minimize_scalar(lambda lg: np.median(e(lg)), bounds=(-3, 3), method='bounded').x
            es.append(e(lg))
        e_te = np.concatenate(es) if es else np.array([np.nan])
        st = lambda e: {'mediane': round(float(np.median(e)), 2), 'centile_90': round(float(np.percentile(e, 90)), 2)}
        return {'entrainement': st(e_tr), 'tenu_a_part': st(e_te)}

    q_look = ajuste(False)
    q_libre = ajuste(True)
    # median gain = 1 (mean brightness of Thomas's exports) carried over into the curve
    med = np.median(q_look[rendus.NK:])
    pc = q_look[:rendus.NK]
    v = np.linspace(0, 1, 4096)
    T = rendus.courbe(pc, v * np.exp(med))
    # D40 weightings: w_xyz · M_D40 (balanced camera → XYZ D65, camspec sensitivities)
    sens = ms.lire_camspec(camspec)
    rgb, xyz, _ = ms.donnees(sens, 'D65')
    M = ms.ajuster(rgb, xyz)
    w_d40 = w_xyz_look @ M
    w_libre_srgb = q_libre[:3] @ np.linalg.inv(colour.RGB_COLOURSPACES['sRGB'].matrix_XYZ_to_RGB)
    # delivered curve: diagonal of the profile applied to the D40's IIIa Normal curve (no. 17), scored on all the pairs
    import simulateur as sm
    c17 = np.asarray(sm.tables(sm.firmware())[1][17], float) / 4095
    v = np.linspace(0, 1, 4096)
    comp = np.interp(c17, xd, diag)
    # shadows: the composition (diagonal ∘ IIIa curve) blocks the shadows more than the exports (Lightroom and
    # Thomas's adjustments open them); below 0.18 the curve read on the histograms is taken, above it the
    # composition (the two agree within ±4/255 between 0.18 and 0.5), gradual join in log from 0.12 to 0.25
    xh, yh, noirs = histogrammes(liste, fs, I, X, J, w_xyz_look, comp)
    lx = np.log(np.maximum(v, 1e-6))
    hist = np.interp(lx, np.log(xh), yh)
    a = np.clip((lx - np.log(0.12)) / (np.log(0.25) - np.log(0.12)), 0, 1)
    livree = np.maximum.accumulate((1 - a) * hist + a * comp)

    def note(Tc):
        es = []
        for k in range(len(fs)):
            m = I == k
            if not m.any():
                continue
            e = lambda lg: colour.delta_E(lab(np.interp(np.clip((X[m] @ w_xyz_look) * np.exp(lg), 0, 1), v, Tc)), cible[m], method='CIE 2000')
            lg = minimize_scalar(lambda lg: np.median(e(lg)), bounds=(-4, 4), method='bounded').x
            es.append(e(lg))
        e = np.concatenate(es)
        return {'mediane': round(float(np.median(e)), 2), 'centile_90': round(float(np.percentile(e, 90)), 2)}
    return {'source': f'{len(fs)} RAW + JPEG export pairs ({dossier}), {len(X)} blocks; 1 image out of 4 held out',
            'melange_srgb_lineaire_profil': w_srgb.round(4).tolist(), 'ecart_median_relatif_profil': round(e_look, 3),
            'melange_srgb_lineaire_libre': (w_libre_srgb / w_libre_srgb.sum()).round(4).tolist(),
            'poids_D40': (w_d40 / w_d40.sum()).round(4).tolist(),
            'dE2000_melange_du_profil': ecarts(q_look, False), 'dE2000_melange_libre': ecarts(q_libre, True),
            'dE2000_courbe_composee': note(comp), 'dE2000_courbe_livree': note(livree),
            'dE2000_courbe_IIIa_sans_preset': note(c17),
            'exports_pct_pixels_sous_2_et_10_pourcent': np.median(noirs, 0).round(1).tolist(),
            'courbe_livree': livree.round(6).tolist(),
            'courbe_lineaire': T.round(6).tolist(),
            'diagonale_profil_8bits': [[int(round(a * 255)), int(round(b * 255))] for a, b in zip(xd[::4], diag[::4])]}


def noter_courbes_paires(dossier, xmp, courbes, seuil=2 ** -1.5, par_image=1500):
    """ΔE2000 on the pairs of the purchased preset (blocks) of B&W curves in D40 format (4,096 values 0..4095); per-image gain
    fitted with the first curve then kept. "Highlights": input of the curve above `seuil`."""
    import colour
    import rendus
    from scipy.optimize import minimize_scalar
    w_srgb, _, _ = melange_look(xmp)
    w_xyz = w_srgb @ colour.RGB_COLOURSPACES['sRGB'].matrix_XYZ_to_RGB
    X, J, I, fs, espace = rendus.charger(dossier, par_image)
    cible = colour.XYZ_to_Lab(colour.RGB_to_XYZ(eotf(J), colour.RGB_COLOURSPACES[espace], ms.D65), ms.D65)
    lab = lambda g: colour.XYZ_to_Lab(colour.RGB_to_XYZ(eotf(np.repeat(g[:, None], 3, 1)), colour.RGB_COLOURSPACES['sRGB'], ms.D65), ms.D65)
    v = np.arange(4096) / 4095
    C0 = np.asarray(courbes[next(iter(courbes))], float) / 4095
    y = X @ w_xyz
    g = np.ones(len(fs))
    for k in range(len(fs)):
        m = I == k
        if m.any():
            e = lambda lg: np.median(colour.delta_E(lab(np.interp(np.clip(y[m] * np.exp(lg), 0, 1), v, C0)), cible[m], method='CIE 2000'))
            g[k] = np.exp(minimize_scalar(e, bounds=(-4, 4), method='bounded').x)
    x = np.clip(y * g[I], 0, 1)
    haut = x > seuil
    res = {'part_hautes_lumieres': round(float(haut.mean()), 3)}
    for nom, C in courbes.items():
        e = colour.delta_E(lab(np.interp(x, v, np.asarray(C, float) / 4095)), cible, method='CIE 2000')
        res[nom] = {'tout': round(float(np.median(e)), 2), 'hors_hautes_lumieres': round(float(np.median(e[~haut])), 2),
                    'hautes_lumieres': round(float(np.median(e[haut])), 2) if haut.any() else None}
    return res


def courbe_d40(T, ref, gris_cible=118):
    """Curve T (linear input, white = 1, output 0..1 encoded) in the format of the factory curves, stretched at the input
    so that a gray the reference curve renders at 118/255 keeps that rendering (same exposure as the D40)."""
    T = np.asarray(T, float) * 4095
    ref = np.asarray(ref, float)
    v = np.arange(4096) / 4095
    k = int(np.searchsorted(ref, gris_cible / 255 * 4095))
    x_T = np.interp(gris_cible / 255 * 4095, T, v)
    return np.round(np.maximum.accumulate(np.clip(np.interp(v * x_T / (k / 4095), v, T), 0, 4095))).astype(int)


def self_test():
    for f in ['trix', 'hp5', 'fp4'] + fiches_exactes():
        s = sensibilite(f)
        assert s.shape == (33,) and abs(s.max() - 1) < 1e-9 and s[LAMBDA >= 680].max() < 0.01
    y = logistique_papier(np.array([-5.0, 0, 5]))
    assert y[0] < PAPIER['dmin'] + 0.01 and y[2] > PAPIER['dmax'] - 0.01
    print('self-test OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', nargs='?', choices=['poids', 'srgb', 'tonale', 'look', 'paires'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.action == 'look':
        w, (x, d), e = melange_look(a.args[0])
        print('linear sRGB mix', w.round(4), f'median relative difference {e:.3f}')
        print('diagonal (8 bits)', [(round(u * 255), round(o * 255)) for u, o in zip(x[::3], d[::3])])
        return
    if a.action == 'paires':
        import json
        print(json.dumps(paires_preset(*a.args), ensure_ascii=False))
        return
    if a.action == 'tonale':
        import json
        print(json.dumps([cible_tonale(f) for f in ['trix', 'hp5', 'fp4'] + fiches_exactes()], ensure_ascii=False))
        return
    if a.action == 'srgb':
        for f in ['trix', 'hp5', 'fp4'] + fiches_exactes()[:2]:
            w, e = poids(f, sens_srgb())
            print(f, 'linear sRGB mix (R, G, B):', w.round(4), f'median relative difference {e:.3f}')
        return
    sens = ms.lire_camspec(a.args[0])
    for f in ('trix', 'hp5', 'fp4'):
        w, e = poids(f, sens)
        print(f, 'D40 weightings (R, G, B):', w.round(4), f'median relative difference {e:.3f}')


if __name__ == '__main__':
    sys.exit(main())
