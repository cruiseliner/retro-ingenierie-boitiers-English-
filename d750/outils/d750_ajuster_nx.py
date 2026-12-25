#!/usr/bin/env python3
"""Re-fit the D750's recipes on Nikon's REAL engine (NX Studio, SaveProcess) instead of our model.

November 2026 prototype (veille-picture-control-2026-11.md, §2 idea no. 2; report: recherche/rd-nikon-2026-11-ajustement-nx.md).
Method inspired by gerard662/nikon-picture-control-matcher (MIT, Copyright (c) Gerard Needham): bounded Gauss-Newton, Jacobian
by finite differences on real renderings, weights that reduce the worst blocks, step 1 / 0.6 / 0.3, stop if the gain is
below 0.005, list of the settings at their limit. The code is written here.

Chain, for a recipe R and a NEF:
  NEF --NX Studio (Picture Control R imposed by an NCP, outils/nx_rendu.py)--> sRGB TIFF --24 px blocks (JPEG grid)-->
  radial gain (the camera's vignetting, fitted once per NEF: NX as is against the camera JPEG) --> ΔE2000 against the look's
  target, computed from the scene read in the same NEF (blocks from mesures_reelles / d750_analyse, imported, not modified).

Training: BASE STANDARD shots of the calibration batches `lot1` (guitar room, 28 mm f/1.8) and `lot4` (library,
28 mm f/5.6). Held out: the shot of the v1 test (crankset, 135 mm, batch 3: same scene as the test): `lot3` is therefore not
part of the training. The NEF of a v1 test shot is that of its own recipe: only the scene matters, the recipe is
imposed by the NCP.

Fitted parameters: base (screened once, one recipe per candidate), saturation and hue (to a quarter point, in NP2; pass 1 in NCP
had them as integers), custom curve = 9 nodes of difference added to the v1 curve
(monotonic interpolation), in B&W: filter and curve.

  d750_ajuster_nx.py ajuster <recipe> [<recipe>…] [--sortie folder] [--travail folder]   (recipes: see RECETTES)
  d750_ajuster_nx.py tout
  d750_ajuster_nx.py --self-test
"""
import argparse
import hashlib
import json
import os
import pathlib
import tempfile
import sys
import time

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
RACINE = ICI.parent
sys.path.insert(0, str(ICI))
os.environ.setdefault('D750_LOOKS', str(RACINE / 'images' / 'd750' / 'portra-cibles' / 'preset'))

import picture_control as pc  # noqa: E402
import nx_rendu as nx  # noqa: E402

TRAVAIL = pathlib.Path(os.environ.get('NX_TRAVAIL', tempfile.gettempdir())) / 'ajuster-nx'   # outside any synchronized folder
V1 = RACINE / 'recettes' / 'd750-v1' / 'usb'
SORTIE = RACINE / 'recettes' / 'd750-nx' / 'usb'
LARGEUR = 3008          # SaveProcess at half resolution: same duration (decoding dominates), blocks of 12 px instead of 24
BLOC = 24               # px of the JPEG
NOEUDS_X = np.array([0.06, 0.15, 0.25, 0.37, 0.50, 0.62, 0.75, 0.87, 0.95]) * 255   # 9 nodes of difference for the curve
BORNE_NOEUD = 40.0      # codes 0..255, maximum difference from the v1 curve
PAS_FD = 4.0            # codes, finite difference step (the curve is written as 20 integer points on 8 bits)
BASES_COULEUR = {'Standard': 0x0001, 'Neutral': 0x03C2, 'Portrait': 0x0486}
FILTRES = ['none', 'yellow', 'orange', 'red', 'green']

# short name → (v1 file, v1 test shot, target profile (d750_cibles), mono)
RECETTES = {
    'classic-chrome': ('classic-chrome-v1.json', 'CLASSIC CHROME V1', 'CLASSIC CHROME', False),
    'classic-neg': ('classic-neg-v1.json', 'CLASSIC NEG V1', 'CLASSIC NEG', False),
    'positive': ('positive-v1.json', 'POSITIVE V1', 'POSITIVE', False),
    'hasselblad': ('hasselblad-v1.json', 'HASSELBLAD V1', 'HASSELBLAD', False),
    'portra': ('portra-400-v2.json', 'PORTRA 400 V1', 'PORTRA ESPRIT', False),
    'hp5': ('hp5-v1.json', 'HP5 V1', 'HP5', True),
    'fp4': ('fp4-v1.json', 'FP4 V1', 'FP4', True),
}
JPEG_RECETTE = {'portra': 'portra-400-v1 (the shot was taken with v1, the fitted recipe starts from the v2 written to the camera: not comparable)'}
ENTRAINEMENT = [('lot1', 'scene-interieur'), ('lot4', 'bibliotheque')]


# --- parameters ↔ NCP ---------------------------------------------------------------------------------------------
def courbe_decalee(lut0, delta):
    """v1 curve + difference at 9 nodes (codes 0..255, monotonic PCHIP interpolation, zero at the ends).

    NX Studio does NOT read the 257-value table of an NCP but its 20 integer anchor points (verified in November 2026: a
    table modified between the points, with the anchors unchanged, gives a byte-identical rendering): the curve is therefore defined
    by those 20 points, and the 257-value table is derived from them by `lut_points` (monotonic, like the camera's)."""
    from scipy.interpolate import PchipInterpolator
    pts = pc.points_courbe([int(v) for v in lut0])
    xs = np.array([x for x, _ in pts], float)
    y0 = np.array([y for _, y in pts], float)
    d = np.clip(np.asarray(delta, float), -BORNE_NOEUD, BORNE_NOEUD)
    y = y0 + PchipInterpolator(np.r_[0, NOEUDS_X, 255], np.r_[0, d, 0])(xs)
    y = np.maximum.accumulate(np.clip(np.round(y), 0, 255))
    return pc.lut_points(list(zip(xs.tolist(), y.tolist())))


def quart(v):
    """Rounded to a quarter point (the camera's step), within the limits of BORNES_PTP (saturation, teinte)."""
    return float(np.clip(round(float(v) * 4) / 4, -3, 3))


def en_ncp(p):
    """Parameters → bytes of an .NCP (integer sliders; contrast and brightness "handled by the curve"). Pass 1, kept for comparison."""
    lut = courbe_decalee(p['lut0'], p['delta'])
    cur = {'accentuation': p.get('accentuation', 0), 'contraste': 'courbe', 'luminosite': 'courbe'}
    if p['mono']:
        cur.update(saturation=None, teinte=None, filtre=FILTRES.index(p['filtre']), virage=0, force_virage=None)
        base = 0x064D
    else:
        cur.update(saturation=int(round(p['saturation'])), teinte=int(round(p['teinte'])), filtre=None, virage=None, force_virage=None)
        base = BASES_COULEUR[p['base']]
    return pc.ecrire_ncp(p['nom'][:19], base, cur, lut)


def en_np2(p):
    """Parameters → bytes of a .NP2 (quarter points, clarity, 257-value table): NX renders it like the NEF that carries the same settings."""
    lut = courbe_decalee(p['lut0'], p['delta'])
    reg = {'accentuation': p.get('accentuation', 0), 'clarte': p.get('clarte', 0)}
    if p['mono']:
        reg.update(filtre=FILTRES.index(p['filtre']))
        base = 0x064D
    else:
        reg.update(saturation=quart(p['saturation']), teinte=quart(p['teinte']))
        base = BASES_COULEUR[p['base']]
    return pc.ecrire_np2(p['nom'][:19], base, reg, lut)


def en_pc(p):
    return en_ncp(p) if p.get('fmt') == 'ncp' else en_np2(p)


def en_recette_usb(p):
    """Same format as d750-v1/usb/*.json (257-value lut, sliders in points)."""
    reg = {'accentuation': p.get('accentuation', 0), 'clarte': p.get('clarte', 0)}
    if p['mono']:
        reg['filtre'] = p['filtre']
    else:
        reg.update(saturation=quart(p['saturation']), teinte=quart(p['teinte']))
    return {'nom': p['nom'], 'base': 'Monochrome' if p['mono'] else p['base'], 'reglages': reg,
            'courbe': {'lut': courbe_decalee(p['lut0'], p['delta'])}}


def depuis_v1(nom_court):
    fichier, vue, profil, mono = RECETTES[nom_court]
    r = json.loads((V1 / fichier).read_text(encoding='utf-8'))
    reg = r['reglages']
    p = {'nom': r['nom'], 'mono': mono, 'base': r['base'], 'lut0': list(r['courbe']['lut']), 'delta': [0.0] * 9,
         'accentuation': reg.get('accentuation', 0), 'clarte': reg.get('clarte', 0), 'vue': vue, 'profil': profil}
    if mono:
        p['filtre'] = reg.get('filtre', 'none')
    else:
        p.update(saturation=reg.get('saturation', 0), teinte=reg.get('teinte', 0))
    return p


def np2_du_bloc(vue):
    """NP2 of the recipe actually sent to the camera for this v1 test shot (blocs/NN.bin), decoded then rewritten as an NP2: used to
    prove that the NX path reproduces the camera with the loaded recipe (for Portra, it is not the v2 written today)."""
    import mesures_reelles as mr
    r = pc.lire_bloc_ptp((mr.TEST / mr.VUES[vue][2]).read_bytes())
    reg = {'accentuation': r['accentuation'], 'clarte': r['clarte']}
    if r['monochrome']:
        reg['filtre'] = FILTRES.index(r['filtre'])
        base = 0x064D
    else:
        reg.update(saturation=r['saturation'], teinte=r['teinte'])
        base = BASES_COULEUR[r['base']]
    return pc.ecrire_np2(r['nom'][:19], base, reg, r['lut'] if r['courbe'] else None)


def en_butee(p):
    """Settings at the end of their range: nodes of the curve, saturation, hue (the camera's BORNES_PTP)."""
    out = []
    for i, d in enumerate(p['delta']):
        if abs(d) >= BORNE_NOEUD - 0.5:
            out.append(f'curve, node {i + 1} (x = {NOEUDS_X[i]:.0f}): {d:+.0f} codes')
    if not p['mono']:
        for k in ('saturation', 'teinte'):
            b = pc.BORNES_PTP[k]
            if quart(p[k]) in (b[0], b[1]):
                out.append(f'{k}: {p[k]:+g} (camera limit {b[0]:+g} to {b[1]:+g})')
    return out


# --- color -----------------------------------------------------------------------------------------------------------
def _lin(v):
    return np.where(v <= 0.04045, v / 12.92, ((np.clip(v, 0, None) + 0.055) / 1.055) ** 2.4)


def _enc(v):
    return np.where(v <= 0.0031308, 12.92 * v, 1.055 * np.clip(v, 0, None) ** (1 / 2.4) - 0.055)


def ajuster_gain(A, B, r):
    """Radial gain c0 + c1 r² + c2 r⁴ (linear) such that A·gain ≈ B (same fit as nx_rendu.comparer)."""
    la, lb = _lin(A).mean(-1), _lin(B).mean(-1)
    X = np.stack([np.ones_like(r), r ** 2, r ** 4], 1)
    return np.linalg.lstsq(X * la[:, None], lb, rcond=None)[0]


def appliquer_gain(A, r, c):
    X = np.stack([np.ones_like(r), r ** 2, r ** 4], 1)
    return np.clip(_enc(_lin(A) * (X @ c)[:, None]), 0, 1)


def poids(dE, chroma):
    """Weights from gerard662: everyday colors (1 below 45, 0.6 below 60, 0.3 beyond), worst blocks reduced."""
    wc = np.where(chroma < 45, 1.0, np.where(chroma < 60, 0.6, 0.3))
    return np.sqrt(wc) / np.sqrt(dE + 0.5)


def score(s):
    """Criterion for fitting and for accepting a step: median + half of the p90 (averaged over the images)."""
    return float(np.mean([e['mediane'] + 0.5 * e['p90'] for e in s]))


# --- one image: blocks, target, rendering ----------------------------------------------------------------------------
class Image:
    """NEF + camera JPEG + retained blocks + target: everything needed to score an NX rendering."""

    def __init__(self, nom, nef, jpg, idx, rayon, jpeg_blocs, cible_lab, grille):
        self.nom, self.nef, self.jpg, self.idx, self.rayon = nom, str(nef), str(jpg), idx, rayon
        self.jpeg_blocs, self.cible, self.grille = jpeg_blocs, cible_lab, grille
        self.gain = None
        self.chroma = np.hypot(cible_lab[:, 1], cible_lab[:, 2])


class Banc:
    """Common context: targets, geometry, cache and rendering counter."""

    def __init__(self, travail=TRAVAIL):
        import d750_analyse as da
        import d750_cibles as dc
        import d750_modele as dm
        self.da, self.dc, self.dm = da, dc, dm
        self.travail = pathlib.Path(travail)
        self.cache = self.travail / 'cache'
        if not (self.travail / 'blocs' / 'lot4.npz').exists():   # blocks (JPEG, NEF) of the batches: geometry by OpenCV, once
            import mesures_reelles as mr
            mr.extraire(self.travail)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.rendus = 0
        self.temps = 0.0
        m = json.loads((RACINE / 'recherche' / 'donnees-films' / 'd750-seances' / 'modele.json').read_text())
        self.m = m
        self.P = {b: m['bases'][b]['parametres'] for b in da.BASES}
        self.Mc, self.k, self.st = da.matrice_camera()
        C = dc.toutes(None)     # without Kodachrome: the target (Status A from agx-emulsion, spektrafilm) is not on this disk
        C.update({'TRI-X': dc.cible_nb('preset_trix', dc.courbe_trix_preset()),
                  'HP5': dc.cible_nb('hp5_fiche', da.courbe_hp5_scans(m, self.k)), 'FP4': dc.cible_nb('fp4_fiche', dc.courbe_film('fp4'))})
        self.C = C
        self._test = None

    # -- images -----------------------------------------------------------------------------------------------------
    def _jpeg_blocs(self, k, idx, d):
        return d['jpg'][k][idx].astype(float) / 255

    def image_test(self, vue, profil):
        da, dm = self.da, self.dm
        if self._test is None:
            d = dict(np.load(self.travail / 'blocs' / 'test.npz', allow_pickle=True))
            noms = [str(n) for n in d['noms']]
            commun = np.logical_and.reduce([da.masque(d, i) for i in range(len(noms))])   # same blocks as mesures_reelles
            self._test = (d, noms, commun)
        d, noms, commun = self._test
        i = noms.index(vue)
        ref = d['wb'][noms.index('CLASSIC CHROME V1')]
        x = d['raw'][i][commun].astype(float) * (ref / d['wb'][i])
        cible = self.C[profil](self.k * da.cam_xyz(x, self.Mc))
        plan = json.loads((RACINE / 'images' / 'd750' / '2026-10-test-v1' / 'plan-complet.json').read_text())['vues']
        n = next(v['numero'] for v in plan if v['nom'] == vue)
        base = RACINE / 'images' / 'd750' / '2026-10-test-v1' / 'rangees' / f"{n:02d}-{vue.replace(' ', '_')}"
        idx = np.flatnonzero(commun)
        return Image(vue, str(base) + '.NEF', str(base) + '.JPG', idx, d['rayon'][commun].astype(float),
                     self._jpeg_blocs(i, idx, d), cible, d['jpg'][i].shape[0])

    def image_lot(self, lot, dossier, profil):
        da = self.da
        v = da.vue(str(self.travail / 'blocs'), lot, 'BASE STANDARD')
        d = da.charger(str(self.travail / 'blocs'), lot)
        J = {'x': v['x'], 'r': v['r'], 'vig': np.array([v['vig'] or ''] * len(v['x']))}
        xyz = da.xyz_jeu(J, self.Mc, self.k, self.P['STANDARD']['vig'])
        cible = self.C[profil](xyz)
        base = RACINE / 'images' / 'd750' / f'2026-10-seance-{dossier}' / 'rangees' / '01-BASE_STANDARD'
        return Image(f'{lot} BASE STANDARD', str(base) + '.NEF', str(base) + '.JPG', v['idx'], v['r'],
                     self._jpeg_blocs(0, v['idx'], d), cible, d['jpg'][0].shape[0])

    # -- rendering -------------------------------------------------------------------------------------------------------
    def blocs_nx(self, im, ncp=None):
        """Block means of the NX rendering (codes 0..1) at the retained blocks of `im`, without gain. Disk cache by (NEF, NCP)."""
        cle = hashlib.sha1((im.nef + '|' + str(LARGEUR)).encode() + (ncp or b'as-is')).hexdigest()[:20]
        f = self.cache / f'{cle}-{len(im.idx)}.npy'
        if f.exists():
            return np.load(f)
        t = time.time()
        img = nx.rendre(im.nef, None, ncp, LARGEUR)   # an NP2 sets SavedPicConProcess=1 by itself (nx_rendu.options_pc)
        self.temps += time.time() - t
        self.rendus += 1
        B = BLOC * LARGEUR // 6016
        H, W = img.shape[:2]
        ny, nxx = (4016 // BLOC), (6016 // BLOC)
        a = img[:ny * B, :nxx * B].reshape(ny, B, nxx, B, 3).mean((1, 3)).reshape(ny * nxx, 3)[im.idx]
        np.save(f, a.astype(np.float32))
        return a

    def preparer_gain(self, im):
        """Radial gain of this NEF: NX as is (the NEF's settings) against the camera JPEG."""
        A = self.blocs_nx(im, None)
        im.gain = ajuster_gain(A, im.jpeg_blocs, im.rayon)
        im.nx_brut = self.stats(self.dm.de2000(self.dm.code_lab(appliquer_gain(A, im.rayon, im.gain)), self.dm.code_lab(im.jpeg_blocs)))
        im.nx_brut_sans_gain = self.stats(self.dm.de2000(self.dm.code_lab(A), self.dm.code_lab(im.jpeg_blocs)))

    def stats(self, e):
        return {'mediane': float(np.median(e)), 'p90': float(np.percentile(e, 90)), 'blocs': int(len(e))}

    def lab_nx(self, im, p_ou_ncp):
        ncp = p_ou_ncp if isinstance(p_ou_ncp, (bytes, type(None))) else en_pc(p_ou_ncp)
        A = appliquer_gain(self.blocs_nx(im, ncp), im.rayon, im.gain)
        return self.dm.code_lab(A)

    def ecart(self, im, p):
        L = self.lab_nx(im, p)
        return self.dm.de2000(L, im.cible)

    def noter(self, ims, p):
        return [self.stats(self.ecart(im, p)) for im in ims]

    def reference_boitier(self, im):
        """Camera JPEG against the target, same blocks."""
        return self.stats(self.dm.de2000(self.dm.code_lab(im.jpeg_blocs), im.cible))


# --- fitting ------------------------------------------------------------------------------------------------------
def residus(banc, ims, p):
    """Weighted vector (L, a, b of the NX − target difference), gerard662's weights recomputed on the current state."""
    r = []
    for im in ims:
        L = banc.lab_nx(im, p)
        dE = banc.dm.de2000(L, im.cible)
        r.append(((L - im.cible) * poids(dE, im.chroma)[:, None]).ravel())
    return np.concatenate(r)


def residus_avec_poids(banc, ims, p, ws):
    return np.concatenate([((banc.lab_nx(im, p) - im.cible) * w[:, None]).ravel() for im, w in zip(ims, ws)])


def poids_courants(banc, ims, p):
    return [poids(banc.dm.de2000(banc.lab_nx(im, p), im.cible), im.chroma) for im in ims]


def _variables(p):
    """Fitted vector: 9 curve nodes (codes) then, in color, saturation and hue in quarter points (4 per point: same order
    of magnitude as the codes)."""
    v = list(p['delta'])
    if not p['mono']:
        v += [4 * p['saturation'], 4 * p['teinte']]
    return np.array(v, float)


def _avec(p, v):
    q = dict(p, delta=[float(x) for x in np.clip(v[:9], -BORNE_NOEUD, BORNE_NOEUD)])
    if not p['mono']:
        q['saturation'], q['teinte'] = quart(v[9] / 4), quart(v[10] / 4)
    return q


def gauss_newton(banc, ims, p, iters=2, amortissement=0.3, journal=print):
    """Curve (9 nodes) and, in color, saturation and hue to a quarter point. Jacobian by finite differences on real
    NX renderings (step of 4 codes, 1 quarter point), step 1, 0.6, 0.3, stop if the gain is < 0.005."""
    s0 = score(banc.noter(ims, p))
    for it in range(iters):
        v0 = _variables(p)
        n = len(v0)
        ws = poids_courants(banc, ims, p)
        r0 = residus_avec_poids(banc, ims, _avec(p, v0), ws)
        J = np.zeros((len(r0), n))
        for j in range(n):
            h = PAS_FD if j < 9 else 1.0
            lim = BORNE_NOEUD if j < 9 else 12.0
            h = h if v0[j] + h <= lim else -h
            v = v0.copy()
            v[j] += h
            J[:, j] = (residus_avec_poids(banc, ims, _avec(p, v), ws) - r0) / h
        A = J.T @ J
        lam = amortissement * np.trace(A) / n
        d = np.linalg.solve(A + lam * np.eye(n), -J.T @ r0)
        mieux = None
        for pas in (1.0, 0.6, 0.3):
            q = _avec(p, v0 + pas * d)
            s = score(banc.noter(ims, q))
            if s < s0 - 1e-9:
                mieux = (q, s, pas)
                break
        if mieux is None:
            journal(f'  GN {it + 1}: no step improves ({s0:.3f}), stopping')
            break
        gain = s0 - mieux[1]
        journal(f'  GN {it + 1}: step {mieux[2]} → criterion {s0:.3f} → {mieux[1]:.3f} (gain {gain:.3f}), renderings {banc.rendus}')
        p, s0 = mieux[0], mieux[1]
        if gain < 0.005:
            break
    return p


def pas_entiers(banc, ims, p, journal=print):
    """Saturation and hue (integers): one round of ±1 neighbors, the best is kept if it improves the criterion."""
    s0 = score(banc.noter(ims, p))
    meilleur = (s0, p)
    for k in ('saturation', 'teinte'):
        for dv in (-1, 1):
            v = p[k] + dv
            if not pc.BORNES_PTP[k][0] <= v <= pc.BORNES_PTP[k][1]:
                continue
            q = dict(p, **{k: v})
            s = score(banc.noter(ims, q))
            if s < meilleur[0] - 1e-9:
                meilleur = (s, q)
    journal(f'  integers: {s0:.3f} → {meilleur[0]:.3f} (saturation {meilleur[1]["saturation"]:+d}, hue {meilleur[1]["teinte"]:+d})')
    return meilleur[1]


def cribler_base(banc, ims, p, journal=print):
    """One recipe per candidate base (curve, saturation, hue of v1); changed only if the difference gains more than 0.3."""
    s0 = score(banc.noter(ims, p))
    essais = {p['base']: s0}
    meilleur = (s0, p)
    for b in BASES_COULEUR:
        if b == p['base']:
            continue
        q = dict(p, base=b)
        s = essais[b] = score(banc.noter(ims, q))
        if s < meilleur[0] - 0.3:
            meilleur = (s, q)
    journal(f'  bases: { {k: round(v, 2) for k, v in essais.items()} } → {meilleur[1]["base"]}')
    return meilleur[1], essais


def cribler_filtre(banc, ims, p, journal=print):
    s0 = score(banc.noter(ims, p))
    essais = {p['filtre']: s0}
    meilleur = (s0, p)
    for f in FILTRES:
        if f == p['filtre']:
            continue
        q = dict(p, filtre=f)
        s = essais[f] = score(banc.noter(ims, q))
        if s < meilleur[0] - 0.3:
            meilleur = (s, q)
    journal(f'  filters: { {k: round(v, 2) for k, v in essais.items()} } → {meilleur[1]["filtre"]}')
    return meilleur[1], essais


def ajuster(nom_court, banc, sortie, journal=print):
    fichier, vue, profil, mono = RECETTES[nom_court]
    t0, r0 = time.time(), banc.rendus
    journal(f'== {nom_court} ({profil})')
    ims = [banc.image_lot(lot, dos, profil) for lot, dos in ENTRAINEMENT]
    tenue = banc.image_test(vue, profil)
    for im in ims + [tenue]:
        banc.preparer_gain(im)
    p = depuis_v1(nom_court)
    res = {'recette': nom_court, 'nom': p['nom'], 'profil_cible': profil, 'fichier_v1': fichier, 'entrainement': [im.nom for im in ims],
           'tenue_a_part': vue, 'blocs_tenue_a_part': int(len(tenue.idx)),
           'blocs_entrainement': [int(len(im.idx)) for im in ims], 'verification_NX_contre_JPEG': {
               im.nom: {'avec_gain': im.nx_brut, 'sans_gain': im.nx_brut_sans_gain, 'gain_radial': [round(float(c), 4) for c in im.gain]} for im in ims + [tenue]}}
    res['boitier_v1_contre_cible_tenue'] = banc.reference_boitier(tenue)
    res['recette_du_jpeg_de_la_vue'] = JPEG_RECETTE.get(nom_court, 'v1 (the one being fitted)')
    jl = banc.dm.code_lab(tenue.jpeg_blocs)
    res['nx_np2_v1_contre_jpeg_tenue'] = banc.stats(banc.dm.de2000(banc.lab_nx(tenue, p), jl))
    res['nx_ncp_v1_contre_jpeg_tenue'] = banc.stats(banc.dm.de2000(banc.lab_nx(tenue, dict(p, fmt='ncp')), jl))
    res['nx_tel_quel_contre_jpeg_tenue'] = tenue.nx_brut
    res['nx_np2_recette_chargee_contre_jpeg_tenue'] = banc.stats(banc.dm.de2000(banc.dm.code_lab(
        appliquer_gain(banc.blocs_nx(tenue, np2_du_bloc(vue)), tenue.rayon, tenue.gain)), jl))
    res['avant'] = {'tenue': banc.noter([tenue], p)[0], 'entrainement': dict(zip([im.nom for im in ims], banc.noter(ims, p)))}
    journal(f'  before: held out {res["avant"]["tenue"]}  training {res["avant"]["entrainement"]}')
    if mono:
        p, res['filtres'] = cribler_filtre(banc, ims, p, journal)
    else:
        p, res['bases'] = cribler_base(banc, ims, p, journal)
    p = gauss_newton(banc, ims, p, journal=journal)
    # AFTER: final rounded recipe (the one that will be written), re-rendered
    res['apres'] = {'tenue': banc.noter([tenue], p)[0], 'entrainement': dict(zip([im.nom for im in ims], banc.noter(ims, p)))}
    res['reglages'] = {k: (quart(p[k]) if k in ('saturation', 'teinte') else p[k]) for k in (('filtre',) if mono else ('base', 'saturation', 'teinte'))}
    res['ecart_courbe_codes'] = [round(float(d), 1) for d in p['delta']]
    res['en_butee'] = en_butee(p)
    res['rendus'] = banc.rendus - r0
    res['duree_s'] = round(time.time() - t0)
    journal(f'  after: held out {res["apres"]["tenue"]}  training {res["apres"]["entrainement"]}  renderings {res["rendus"]}')
    sortie = pathlib.Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    out = en_recette_usb(p)
    (sortie / f'{nom_court}-nx.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    (sortie / f'{nom_court}-nx.NP2').write_bytes(en_np2(p))
    res['fichier'] = f'usb/{nom_court}-nx.json'
    return res


# --- auto-test -------------------------------------------------------------------------------------------------------
def self_test():
    ok = True

    def verif(cond, msg):
        nonlocal ok
        if not cond:
            print('  FAILED:', msg)
            ok = False
    p = depuis_v1('classic-chrome')
    # 1. round trip parameters ↔ NCP
    r = pc.lire(en_ncp(p))
    verif(r['base'] == 'Standard' and r['curseurs']['saturation'] == p['saturation'] and r['curseurs']['teinte'] == p['teinte']
          and r['curseurs']['contraste'] == 'courbe', 'NCP sliders')
    verif(max(abs(a - b) for a, b in zip(r['courbe']['lut'], p['lut0'])) * 255 / 32767 < 3, 'v1 curve recovered (zero difference) to within 3 codes')
    verif(len(r['courbe']['points']) == 20, '20 anchor points written')
    # 1 bis. NP2: quarter points, clarity, base, curve
    q = pc.lire(en_np2(dict(p, saturation=-0.75, teinte=1.25, clarte=1)))
    verif(q['format'] == 'NP2' and q['cartes']['base'] == 'Standard' and len(q['courbe']['lut']) == 257, 'NP2 base and curve')
    verif(abs(q['cartes']['saturation'] + 0.75) < 1e-9 and abs(q['cartes']['teinte'] - 1.25) < 1e-9 and q['cartes']['clarte'] == 1, 'quarter points in the NP2')
    verif(quart(0.6) == 0.5 and quart(9) == 3 and quart(-9) == -3, 'rounding to a quarter point and limits')
    verif(pc.lire(en_np2(depuis_v1('hp5')))['cartes']['base'] == 'Monochrome', 'NP2 mono')
    v = _variables(p)
    verif(len(v) == 11 and len(_variables(depuis_v1('hp5'))) == 9 and _avec(p, v)['saturation'] == p['saturation'], 'fitting variables')
    # 2. curve: monotonic, bounded, difference applied
    rng = np.random.default_rng(1)
    for _ in range(50):
        d = rng.uniform(-80, 80, 9)
        l = courbe_decalee(p['lut0'], d)
        verif(len(l) == 257 and min(l) >= 0 and max(l) <= 32767 and all(b >= a for a, b in zip(l, l[1:])), 'curve monotonic and bounded')
        pc.ecrire_ncp('X', 1, {}, l)   # must not raise
    q = dict(p, delta=[0, 0, 0, 0, 20, 0, 0, 0, 0])
    verif(abs(courbe_decalee(p['lut0'], q['delta'])[128] - p['lut0'][128] - 20 * 32767 / 255) < 700, 'difference at the central node')
    # 3. limit
    verif(en_butee(dict(p, delta=[40] + [0] * 8, saturation=3)) != [], 'limit detected')
    verif(en_butee(p) == [] or 'saturation' not in ' '.join(en_butee(p)), 'no limit reported wrongly')
    # 4. USB recipe readable by the camera's module
    b = pc.bloc_recette(en_recette_usb(dict(p, delta=[5] * 9)))
    verif(len(b) == 610 and pc.lire_bloc_ptp(b)['base'] == 'Standard', 'USB block')
    pm = depuis_v1('hp5')
    verif(pc.lire(en_ncp(pm))['base'] == 'Monochrome', 'NCP mono')
    verif(pc.lire_bloc_ptp(pc.bloc_recette(en_recette_usb(pm)))['filtre'] == 'none', 'mono USB block')
    # 5. weights and gain
    verif(poids(np.array([0.0, 5.0]), np.array([10.0, 70.0]))[0] > poids(np.array([0.0, 5.0]), np.array([10.0, 70.0]))[1], 'worst blocks reduced')
    A = np.random.default_rng(0).uniform(0.2, 0.8, (500, 3))
    rr = np.random.default_rng(1).uniform(0, 1, 500)
    c = np.array([0.95, 0.02, 0.1])
    B = appliquer_gain(A, rr, c)
    verif(np.allclose(ajuster_gain(A, B, rr), c, atol=0.01), 'radial gain recovered')
    # 6. with NX: a quick rendering
    if os.path.exists(nx.SAVEPROCESS):
        nef = RACINE / 'images' / 'd750' / '2026-10-test-v1' / 'rangees' / '01-CLASSIC_CHROME_V1.NEF'
        if nef.exists():
            a = nx.rendre(str(nef), None, en_np2(p), 1504)
            b2 = nx.rendre(str(nef), None, en_np2(dict(p, saturation=p['saturation'] + 2)), 1504)
            verif(a.shape[1] == 1504 and 0.05 < a.mean() < 0.95, 'plausible NX rendering')
            verif(np.abs(a - b2).mean() > 1e-3, "the NP2's saturation changes the NX rendering")
            print('  quick NX rendering: OK')
    else:
        print('  NX missing: rendering not tested')
    print('self-test', 'OK' if ok else 'FAILED')
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('commande', nargs='?', choices=['ajuster', 'tout'])
    ap.add_argument('recettes', nargs='*')
    ap.add_argument('--sortie', default=str(SORTIE))
    ap.add_argument('--travail', default=str(TRAVAIL))
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        sys.exit(0 if self_test() else 1)
    if not a.commande:
        ap.print_help()
        sys.exit(2)
    noms = list(RECETTES) if a.commande == 'tout' else a.recettes
    banc = Banc(a.travail)
    resume = pathlib.Path(a.sortie).parent / 'resume.json'
    tous = json.loads(resume.read_text(encoding='utf-8')) if resume.exists() else {}
    p1 = resume.parent / 'resume-ncp.json'
    passe1 = json.loads(p1.read_text(encoding='utf-8')) if p1.exists() else {}
    for n in noms:
        tous[n] = ajuster(n, banc, a.sortie, lambda s: print(s, flush=True))
        if n in passe1:
            tous[n]['passe_1_ncp'] = {k: passe1[n].get(k) for k in ('avant', 'apres', 'reglages', 'en_butee', 'rendus', 'fichier')}
        resume.parent.mkdir(parents=True, exist_ok=True)
        resume.write_text(json.dumps(tous, ensure_ascii=False, indent=1), encoding='utf-8')
    print('renderings in total:', banc.rendus, 'rendering time', round(banc.temps), 's')


if __name__ == '__main__':
    main()
