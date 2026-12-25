#!/usr/bin/env python3
"""Targets of the D750's nine Picture Controls, as functions of the scene.

Common input: XYZ of the scene (D65, white balanced by the shot's white balance), at the exposure scale
of the D750's light meter: Y = 0.18 for a mid-gray exposed like the Imaging Resource chart (see d750_analyse.py,
`echelle_scene`). Output: CIELAB D65 of the rendered image (sRGB display).

- CLASSIC-CHROME, CLASSIC-Neg.: official Fujifilm F-Log2 LUTs (fuji-lut/), scene in linear BT.709 → BT.2020 →
  F-Log2 → LUT. 18% gray at the LUT's gray (F-Log2 setting, verified in fuji_lut.py).
- POSITIVE, HASSELBLAD: matrix + curve models measured on RAW + JPEG pairs (recettes/mesures/positive-film.json,
  hncs.json: `sRGB code = T(K · XYZ)`). Their exposure scale is that of the original cameras (GR III, X2D):
  it is set so that the 18% gray comes out at 118/255, the convention of the D40's V1 recipes (hypothesis).
- KODACHROME: spectral model of kodachrome.py (E-55 datasheet, agx-emulsion's Status A to be given as an argument).
  The reflectance of each color is reconstructed from its linear RGB with the three basis spectra of
  Mallett and Yuksel (2019); a color outside the sRGB gamut is brought back to the edge (limit named in the report).
  Light meter setting (18% gray at log H = log10(q·K/S)): dense slide, like v0.
- TRI-X, HP5, FP4: channel mix (linear sRGB) and curve; see `cible_nb`.
"""
import json
import pathlib
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import d750_modele as dm  # noqa: E402

RACINE = ICI.parent
M_XYZ_709 = np.linalg.inv(dm.M709)


def _lab_affichage(code):
    return dm.code_lab(np.clip(code, 0, 1))


# --- Fujifilm -----------------------------------------------------------------------------------------------
def fuji(nom):
    import fuji_lut as fl
    lut = fl.lire_cube(nom)
    return lambda xyz: _lab_affichage(fl.rendre(lut, np.clip(np.asarray(xyz) @ M_XYZ_709.T, 0, None)))


# --- measured renderings (rendus.py) -----------------------------------------------------------------------
def rendu_mesure(fichier, gris=118 / 255):
    m = json.loads((RACINE / 'recettes' / 'mesures' / fichier).read_text(encoding='utf-8'))
    K = np.array(m['K_XYZ_vers_lineaire'])
    T = np.array(m['courbe'])
    v = np.linspace(0, 1, len(T))
    g = m['gain_blanc']
    f = lambda lin: np.interp(lin / g, v, T)
    # exposure: 18% gray → `gris` (mean of the three channels)
    from scipy.optimize import brentq
    blanc = dm.M709.sum(1)
    e = brentq(lambda e: f(e * K @ (0.18 * blanc)).mean() - gris, 1e-3, 1e3)
    return lambda xyz: _lab_affichage(f(e * np.asarray(xyz) @ K.T)), {'gain_exposition': e}


# --- Kodachrome --------------------------------------------------------------------------------------------
def kodachrome(status_a, film='kodachrome_64'):
    import colour
    import kodachrome as k
    km = k.charger(film, status_a)
    a = k.analytiques(km)
    base = colour.recovery.MSDS_BASIS_FUNCTIONS_sRGB_MALLETT2019.copy().align(colour.SpectralShape(400, 700, 5)).values
    # white of the scene (D55 adapted to D65): the RGB (1, 1, 1) of the bases gives back reflectance 1, to within 1%

    def f(xyz):
        rgb = np.clip(np.asarray(xyz, float) @ M_XYZ_709.T, 0, None)
        R = rgb @ base.T
        return k.lab(k.rendu(km, a, R)[0])
    return f


# --- black and white --------------------------------------------------------------------------------------
MELANGES = {   # linear sRGB, sum 1 (perspectives-d200-xt4-d750.md §3.3, fp4-cibles.json)
    'preset_trix': [0.284, 0.521, 0.194],
    'trix_fiche': [0.167, 0.312, 0.521],
    'hp5_fiche': [0.097, 0.236, 0.667],
    'fp4_fiche': [0.122, 0.272, 0.606],
}


def courbe_trix_preset():
    """Tri-X curve of the V1 recipes (Tri-X preset verified on Thomas's exports): input = linear signal
    of the D40 where the IIIa Normal curve renders gray at 118/255. Returns scene Y (gray = 0.18) → code."""
    tx = np.array(json.loads((RACINE / 'recettes' / 'v1' / 'tri-x.json').read_text(encoding='utf-8'))['courbe']) / 4095
    nk = np.array(json.loads((RACINE / 'recettes' / 'v1' / 'nikon.json').read_text(encoding='utf-8'))['courbe']) / 4095
    v = np.linspace(0, 1, 4096)
    v_gris = float(np.interp(118 / 255, nk, v))
    return lambda Y: np.interp(np.asarray(Y) / 0.18 * v_gris, v, tx)


def courbe_film(film):
    """Film + print curve (films_nb.cible_tonale): scene Y (gray = 0.18 → 118/255) → code."""
    import films_nb as fn
    fn.fiches_exactes()
    t = fn.cible_tonale(film)
    il = np.array(t['par_IL'])
    return lambda Y: np.interp(np.log2(np.maximum(np.asarray(Y), 1e-6) / 0.18), il[:, 0], il[:, 1] / 255)


def cible_nb(melange, T):
    w = np.asarray(MELANGES[melange] if isinstance(melange, str) else melange, float)

    def f(xyz):
        Y = np.clip(np.asarray(xyz) @ M_XYZ_709.T, 0, None) @ w
        c = T(Y)
        return _lab_affichage(np.repeat(np.asarray(c)[..., None], 3, -1))
    return f


def paires(chemin):
    """Rendering measured on NEF + export pairs (d750_analyse.py cible-paires), e.g. the Portra preset. If the rendering was
    fitted with a Look, its .xmp is looked for in the folder of the environment variable D750_LOOKS (it is not
    in the repository: personal use)."""
    import os
    m = json.loads(pathlib.Path(chemin).read_text(encoding='utf-8'))
    K = np.array(m['K'])
    if m.get('look'):
        d = os.environ.get('D750_LOOKS')
        if not d or not (pathlib.Path(d) / m['look']).exists():
            raise FileNotFoundError(f"profile {m['look']} not found: D750_LOOKS must point to its folder")
        table = table_look(pathlib.Path(d) / m['look'])
        return lambda xyz: _lab_affichage(appliquer_look(table, dm.courbe(np.array(m['courbe']), np.asarray(xyz) @ K.T)))
    return lambda xyz: _lab_affichage(dm.etage(np.array(m['etage']), dm.courbe(np.array(m['courbe']), np.asarray(xyz) @ K.T)))


PORTRA = RACINE / 'recherche' / 'donnees-films' / 'd750-seances' / 'portra-preset.json'

# Adobe RGB (1998), D65
M_ARGB_XYZ = np.array([[0.5767309, 0.1855540, 0.1881852], [0.2973769, 0.6273491, 0.0752741], [0.0270343, 0.0706872, 0.9911085]])


def table_look(xmp):
    """RGB table of a Look profile (films_nb.lire_look), in the order of fuji_lut.appliquer; Adobe RGB gamma 2.2 required."""
    import films_nb as fn
    t = fn.lire_look(xmp)
    if (t['primaires'], t['gamma']) != (1, 3):
        raise ValueError(f"table expected in Adobe RGB gamma 2.2 (primaries {t['primaires']}, gamma {t['gamma']})")
    return t['lut'].transpose(2, 1, 0, 3)


def appliquer_look(table, code_argb):
    """Adobe RGB gamma 2.2 codes → table → display sRGB codes."""
    import fuji_lut as fl
    lin = fl.appliquer(table, np.clip(code_argb, 0, 1)) ** 2.2
    return dm.oetf(lin @ M_ARGB_XYZ.T @ M_XYZ_709.T)


def look_preset(xmp, courbe_base, gris=None):
    """Lightroom Look profile (3D RGB table, e.g. the Portra preset) applied to a neutral base: scene (XYZ D65) →
    linear Adobe RGB → base curve on each channel → gamma 2.2 encoding → table → display.
    The table is read by films_nb.lire_look (nothing is copied from it). The base Lightroom puts under a Look (the camera's
    profile and its curve) is not known here: `courbe_base` (Y → sRGB code) replaces it (hypothesis)."""
    import films_nb as fn
    import fuji_lut as fl
    t = fn.lire_look(xmp)
    if (t['primaires'], t['gamma']) != (1, 3):
        raise ValueError(f"table expected in Adobe RGB gamma 2.2 (primaries {t['primaires']}, gamma {t['gamma']})")
    lut = t['lut'].transpose(2, 1, 0, 3)   # [r][g][b] → [b][g][r] (order of fuji_lut.appliquer)

    def f(xyz):
        lin = np.clip(np.asarray(xyz) @ np.linalg.inv(M_ARGB_XYZ).T, 0, None)
        code = dm.eotf(courbe_base(lin)) ** (1 / 2.2)
        out = fl.appliquer(lut, np.clip(code, 0, 1)) ** 2.2
        return dm.xyz_lab(out @ M_ARGB_XYZ.T)
    return f


PORTRA_REGLE = RACINE / 'recherche' / 'donnees-films' / 'd750-seances' / 'portra-preset-regle.json'
TONALITE_SCANS = RACINE / 'recherche' / 'donnees-films' / 'd750-seances' / 'portra-tonalite-scans.json'


def remap_clarte(f, src, dst):
    """Target f whose lightness L* is brought, percentile by percentile, from distribution `src` to `dst` (a*, b* kept)."""
    xs, ys = np.r_[0, src, 100], np.r_[0, dst, 100]

    def g(xyz):
        L = f(xyz)
        return np.stack([np.interp(L[..., 0], xs, ys), L[..., 1], L[..., 2]], -1)
    return g


PORTRA_ESPRIT = RACINE / 'recherche' / 'donnees-films' / 'd750-seances' / 'portra-esprit.json'


def melange_film(f, m):
    """"Portra spirit" (Thomas, October 2026): rendering f (the Portra preset as Thomas adjusts it) pulled towards Thomas's scanned
    Portras, with weight m['poids_film']: lightness brought percentile by percentile (exports → scans) and tint of the neutral
    tones (a*, b* per lightness band, exports → scans); saturated colors keep those of f."""
    w = m['poids_film']
    xs, ys = np.r_[0, m['src'], 100], np.r_[0, m['dst'], 100]
    centres = np.array(m['tranches_centres'])
    da = np.array(m['teinte_dst'])[:, 0] - np.array(m['teinte_src'])[:, 0]
    db = np.array(m['teinte_dst'])[:, 1] - np.array(m['teinte_src'])[:, 1]

    def g(xyz):
        L = f(xyz)
        Lf = np.interp(L[..., 0], xs, ys)
        neutre = np.exp(-np.hypot(L[..., 1], L[..., 2]) / 12)
        return np.stack([(1 - w) * L[..., 0] + w * Lf,
                         L[..., 1] + w * neutre * np.interp(L[..., 0], centres, da),
                         L[..., 2] + w * neutre * np.interp(L[..., 0], centres, db)], -1)
    return g


def toutes(status_a=None):
    out = {'CLASSIC CHROME': fuji('CLASSIC-CHROME'), 'CLASSIC NEG': fuji('CLASSIC-Neg.'),
           'POSITIVE': rendu_mesure('positive-film.json')[0], 'HASSELBLAD': rendu_mesure('hncs.json')[0]}
    if status_a:
        out['KODACHROME'] = kodachrome(status_a)
    if PORTRA.exists():
        out['PORTRA'] = paires(PORTRA)
        if TONALITE_SCANS.exists():   # option 2: colors of the Portra preset, tonality of Thomas's retouched Portra scans
            t = json.loads(TONALITE_SCANS.read_text(encoding='utf-8'))
            out['PORTRA SCANS'] = remap_clarte(out['PORTRA'], t['src'], t['dst'])
    if PORTRA_REGLE.exists():   # option 1: the Portra preset with Thomas's usual adjustments, measured on pairs
        out['PORTRA REGLE'] = paires(PORTRA_REGLE)
        if PORTRA_ESPRIT.exists():
            out['PORTRA ESPRIT'] = melange_film(out['PORTRA REGLE'], json.loads(PORTRA_ESPRIT.read_text(encoding='utf-8')))
    import os
    spk = os.environ.get('D750_SPEKTRAFILM')   # tables from d750_spektrafilm.py, outside the repository (personal use)
    if spk and (pathlib.Path(spk) / 'kodak_kodachrome_64.npz').exists():
        import d750_spektrafilm as sp
        t = pathlib.Path(spk) / 'kodak_kodachrome_64.npz'
        out['KODACHROME SPK'] = sp.cible(t)
        out['KODACHROME VIF'] = sp.cible(t, chroma=1.2)   # choice of taste: +20% chroma, nothing measured
        t = pathlib.Path(spk) / 'kodak_kodachrome_64_ev-0.5.npz'   # underexposed by 1/2 EV, common practice with slides
        if t.exists():
            out['KODACHROME DENSE'] = sp.cible(t)
    return out
