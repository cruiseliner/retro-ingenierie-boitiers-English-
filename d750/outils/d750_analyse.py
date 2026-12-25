#!/usr/bin/env python3
"""Analysis of the D750 calibration sessions (October 2026): model of the JPEG processing, choice of the bases, v1 recipes.

Data: uniform blocks of each shot, produced by d750_blocs.py from the session batches
(batch 1 guitar room, auto ISO; batch 2 portrait; batch 3 crankset; batch 4 library; batch 5 complement).
Each JPEG is compared with its own NEF. The differences are ΔE2000 (median, 90th percentile).

  d750_analyse.py modele <folder of the .npz> <output.json>        bases, sliders, custom curve, Monochrome, filters
  d750_analyse.py bases <folder> <modele.json> <status_A/> <output.json>    best base per color profile
  d750_analyse.py nb <folder> <modele.json> <output.json>                    Tri-X, HP5, FP4: filter, WB (Tri-X), curve
  d750_analyse.py balance <folder> <modele.json> <status_A/> <output.json> "PROFILE:BASE,..." [--kelvins …] [--vm …]
      effect of a fixed WB (kelvins) and of green-magenta fine-tuning
  d750_analyse.py validation <folder> <modele.json> <status_A/> <output.json>    photographed v0, current Portra
  d750_analyse.py cible-paires <pairs.npz> <output.json> [--wb-libre] [--look <profile.xmp>] [--lisse 0.3] [--grain]   measured software rendering
      (Portra: the Portra preset; with --look, the profile's table is applied as is, only its base is fitted)
  d750_analyse.py recettes <bases.json> <nb.json> <validation.json> <balance.json> <recettes/d750-v1/>

Conventions:
- x = sensor RGB, black subtracted, fraction of full scale, the shot's white balance applied (green = 1);
- rendering of a base: code = CbCr_stage(T(V(r) · x · Mᵀ)), T same curve on R, G, B (d750_modele);
- saturation and hue: global gain and rotation in the CbCr plane (BT.601); custom curve: table of 257 values
  applied to the luma Y' (BT.601) at the output of the base, Cb and Cr unchanged (measured, see the report);
- scene: XYZ = k · M_cam · V(r) · x, M_cam fitted on the Imaging Resource chart (D750, 164 patches), k such that the
  18% gray of that chart is at Y = 0.18 (light meter setting).
"""
import json
import pathlib
import sys

import numpy as np
from scipy.optimize import least_squares

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import d750_modele as dm  # noqa: E402

RACINE = ICI.parent
LOTS = {'lot1': {'nom': 'guitar room', 'vig': 'f18'}, 'lot2': {'nom': 'portrait', 'vig': 'f18'},
        'lot3': {'nom': 'crankset', 'vig': None}, 'lot4': {'nom': 'library', 'vig': 'f56'},
        'lot5': {'nom': 'complement (library)', 'vig': 'f56'}}
BASES = ['STANDARD', 'NEUTRE', 'SATURE', 'MONOCHROME', 'PORTRAIT', 'PAYSAGE', 'UNIFORME']
COULEUR = [b for b in BASES if b != 'MONOCHROME']
COURT = {b: b[:8] for b in BASES}
APPRENTISSAGE = ['lot1', 'lot3', 'lot4']
# critical pass: at 28 mm, the fitted radial distortion diverges beyond 0.7 of the half diagonal (factor 1.04 at 0.8,
# 1.26 at the corner) and the blocks there are badly registered (model difference 0.9 in the center, 5 beyond 0.8 in batch 4): discarded
RAYON_MAX_28MM = 0.7   # batch 2 (skin) stays apart for checking the bases
NE = len(dm.ETAGE_NEUTRE)


# --- data ---------------------------------------------------------------------------------------------------
_CACHE = {}


def charger(dossier, lot):
    cle = (str(dossier), lot)
    if cle not in _CACHE:
        f = pathlib.Path(dossier) / f'{lot}.npz'
        if not f.exists():
            return None
        d = dict(np.load(f, allow_pickle=True))
        d['noms'] = [str(n) for n in d['noms']]
        _CACHE[cle] = d
    return _CACHE[cle]


def masque(d, k):
    """Uniform, unclipped blocks of shot k (on the JPEG side as well as on the NEF side)."""
    j, js, r, rs, rm = d['jpg'][k], d['jpg_std'][k], d['raw'][k], d['raw_std'][k], d['raw_max'][k]
    ok = d['dedans'] & (rm < 0.9) & (j.min(1) > 2) & (j.max(1) < 253) & (r.min(1) > 2e-4)
    ok &= js.max(1) < np.maximum(2.5, 0.04 * j.mean(1))
    ok &= (rs / np.maximum(r, 1e-4)).max(1) < 0.08
    return ok


def vue(dossier, lot, nom, ref=None):
    d = charger(dossier, lot)
    if d is None or nom not in d['noms']:
        return None
    k = d['noms'].index(nom)
    m = masque(d, k)
    if LOTS[lot]['vig']:   # 28 mm, distortion corrected by the camera: registration reliable only in the center (report §1.2)
        m &= d['rayon'] < RAYON_MAX_28MM
    for rnom in ([ref] if ref else []):
        if rnom in d['noms']:
            m &= masque(d, d['noms'].index(rnom))
    return dict(lot=lot, nom=nom, x=d['raw'][k][m].astype(float), j=d['jpg'][k][m].astype(float) / 255,
                r=d['rayon'][m].astype(float), vig=LOTS[lot]['vig'], idx=np.flatnonzero(m), centres=d['centres'][m])


def sous_ech(D, n, graine=0):
    rng = np.random.default_rng(graine)
    out = []
    for d in D:
        s = np.sort(rng.choice(len(d['x']), min(n, len(d['x'])), replace=False))
        out.append({**d, 'x': d['x'][s], 'j': d['j'][s], 'r': d['r'][s]})
    return out


# --- model of a base ------------------------------------------------------------------------------------------
GROUPES_VIG = ['f18', 'f56']


def base_rendu(p, x, r=None, vig=None, mono=False):
    """p = dict(M (6) | w (3, Monochrome), courbe (28), etage (NE), vig {group: (a, b)}) → sRGB code (not clipped)."""
    if vig and r is not None:
        x = x * dm.vignetage(p['vig'][vig], r)[:, None]
    if mono:
        y = dm.courbe(p['courbe'], x @ np.asarray(p['w']))
        return np.repeat(y[:, None], 3, 1)
    code = dm.courbe(p['courbe'], x @ dm.matrice(p['M']).T)
    return dm.etage(p['etage'], code)


def _paquet(q, mono, vig_fixe=None):
    i = 3 if mono else 6
    p = {'w': q[:3].tolist()} if mono else {'M': q[:6].tolist()}
    p['courbe'] = q[i:i + 28].tolist()
    i += 28
    if not mono:
        p['etage'] = q[i:i + NE].tolist()
        i += NE
    if vig_fixe is None:
        p['vig'] = {g: q[i + 2 * k:i + 2 * k + 2].tolist() for k, g in enumerate(GROUPES_VIG)}
    else:
        p['vig'] = vig_fixe
    return p


def ajuster_base(D, mono=False, vig_fixe=None, iters=500):
    cible = [dm.code_lab(d['j']) for d in D]
    q0 = np.r_[np.array([0.25, 0.65, 0.1]) if mono else np.zeros(6), dm.courbe_init(), [] if mono else np.zeros(NE),
               [] if vig_fixe else np.zeros(2 * len(GROUPES_VIG))]

    def res(q):
        p = _paquet(q, mono, vig_fixe)
        return np.concatenate([(dm.code_lab(np.clip(base_rendu(p, d['x'], d['r'], d['vig'], mono), 0, 1)) - c).ravel()
                               for d, c in zip(D, cible)])
    r = least_squares(res, q0, loss='soft_l1', f_scale=2, max_nfev=iters)
    return _paquet(r.x, mono, vig_fixe)


def ecart(p, d, mono=False, ops=None):
    code = base_rendu(p, d['x'], d['r'], d['vig'], mono)
    if ops:
        code = ops(code)
    return dm.de2000(dm.code_lab(np.clip(code, 0, 1)), dm.code_lab(d['j']))


# --- Picture Control operators -----------------------------------------------------------------------------
def op_cbcr(code, gain=1.0, rot_deg=0.0):
    ycc = code @ dm.YCC.T
    t = np.radians(rot_deg)
    cb, cr = ycc[:, 1], ycc[:, 2]
    return np.c_[ycc[:, 0], gain * (np.cos(t) * cb - np.sin(t) * cr), gain * (np.sin(t) * cb + np.cos(t) * cr)] @ dm.YCC_INV.T


def op_courbe_luma(code, lut):
    """Custom curve (257 values 0..1) on the luma Y' (BT.601), Cb and Cr unchanged."""
    ycc = np.clip(code, 0, 1) @ dm.YCC.T
    y2 = np.interp(np.clip(ycc[:, 0], 0, 1), np.linspace(0, 1, 257), lut)
    return np.c_[y2, ycc[:, 1:]] @ dm.YCC_INV.T


def op_courbe_canaux(code, lut):
    return np.interp(np.clip(code, 0, 1), np.linspace(0, 1, 257), lut)


def ajuster_op_cbcr(code, j):
    cl = dm.code_lab(j)
    r = least_squares(lambda q: (dm.code_lab(np.clip(op_cbcr(code, np.exp(q[0]), q[1]), 0, 1)) - cl).ravel(), [0, 0],
                      loss='soft_l1', f_scale=2)
    return float(np.exp(r.x[0])), float(r.x[1])


def lut_libre(code, j, mode='luma', n=16):
    """Monotonic curve (n regular nodes in code) that takes `code` to `j`: effect of a measured tonal slider."""
    xs = np.linspace(0, 1, n)
    cl = dm.code_lab(j)
    op = op_courbe_luma if mode == 'luma' else op_courbe_canaux

    def lut(q):
        y = np.cumsum(np.r_[np.exp(q[0]) - 1e-3, np.exp(q[1:])])
        return np.interp(np.linspace(0, 1, 257), xs, y)
    q0 = np.r_[np.log(1e-3), np.log(np.full(n - 1, 1 / (n - 1)))]
    r = least_squares(lambda q: (dm.code_lab(np.clip(op(code, lut(q)), 0, 1)) - cl).ravel(), q0, loss='soft_l1', f_scale=2)
    return lut(r.x)


def lut_recette(recette_json):
    """Table of 257 values (0..1) of a USB recipe's curve, or None."""
    import picture_control as pc
    f = pathlib.Path(recette_json)
    b = pc.bloc_recette(json.loads(f.read_text(encoding='utf-8')), str(f.parent))
    r = pc.lire_bloc_ptp(b)
    return r, (np.array(r['lut']) / 32767 if r.get('courbe') else None)


S_POINTS = [[0, 0], [64, 44], [128, 128], [192, 212], [255, 255]]


def modele(dossier, sortie):
    import picture_control as pc
    out = {'lots': {}, 'bases': {}, 'curseurs': {}, 'courbe_perso': [], 'contraste': [], 'filtres': {}, 'v0': []}
    for lot in LOTS:
        d = charger(dossier, lot)
        if d is not None:
            out['lots'][lot] = {**LOTS[lot], 'vues': len(d['noms']), 'blocs_grille': int(d['dedans'].sum()),
                                'geometrie': np.round(d['geometrie'], 5).tolist(), 'recalage': json.loads(str(d['qualite']))}
    # 1. Standard first: it sets the vignetting (same lens, same aperture for all the bases)
    P = {}
    for b in ['STANDARD'] + [b for b in BASES if b != 'STANDARD']:
        mono = b == 'MONOCHROME'
        D = [v for lot in APPRENTISSAGE if (v := vue(dossier, lot, f'BASE {b}'))]
        p = ajuster_base(sous_ech(D, 2500), mono=mono, vig_fixe=None if b == 'STANDARD' else P['STANDARD']['vig'])
        P[b] = p
        ev = {}
        for lot in LOTS:
            v = vue(dossier, lot, f'BASE {b}')
            if v:
                ev[lot] = {**dm.stats(ecart(p, v, mono)), 'n': len(v['x'])}
        out['bases'][b] = {'parametres': p, 'ecart_modele': ev}
        print(b, json.dumps(ev), flush=True)
    # 2. saturation and hue: CbCr gain and rotation applied to the modeled output of the base, shot by shot
    for b in COULEUR:
        rows = []
        for lot in LOTS:
            for cle, crans in (('SAT', (-3, -1, 1, 3)), ('TEI', (-3, -1, 1, 3))):
                for c in crans:
                    v = vue(dossier, lot, f'{COURT[b]} {cle}{c:+d}')
                    if not v:
                        continue
                    code = base_rendu(P[b], v['x'], v['r'], v['vig'])
                    g, t = ajuster_op_cbcr(code, v['j'])
                    e0 = dm.de2000(dm.code_lab(np.clip(code, 0, 1)), dm.code_lab(v['j']))
                    e1 = dm.de2000(dm.code_lab(np.clip(op_cbcr(code, g, t), 0, 1)), dm.code_lab(v['j']))
                    rows.append({'lot': lot, 'curseur': cle, 'cran': c, 'gain_cbcr': round(g, 3), 'rotation_deg': round(t, 2),
                                 'ecart_sans': dm.stats(e0), 'ecart_avec': dm.stats(e1)})
        out['curseurs'][b] = rows
        print(b, [(r['lot'], r['curseur'], r['cran'], r['gain_cbcr'], r['rotation_deg'], r['ecart_avec']['mediane']) for r in rows], flush=True)
    # 3. custom curve: identity and S, applied to the output of the base, on the luma or per channel
    luts = {'ID': np.linspace(0, 1, 257), 'S': np.array(pc.lut_points(S_POINTS)) / 32767}
    for b in ('STANDARD', 'NEUTRE', 'MONOCHROME', 'PORTRAIT'):
        for lot in LOTS:
            for c, lut in luts.items():
                v = vue(dossier, lot, f'{COURT[b]} COURBE {c}')
                if not v:
                    continue
                mono = b == 'MONOCHROME'
                code = base_rendu(P[b], v['x'], v['r'], v['vig'], mono)
                row = {'base': b, 'lot': lot, 'courbe': c, 'sans_courbe': dm.stats(ecart(P[b], v, mono))}
                for mode, op in (('luma', op_courbe_luma), ('canaux', op_courbe_canaux)):
                    row[mode] = dm.stats(dm.de2000(dm.code_lab(np.clip(op(code, lut), 0, 1)), dm.code_lab(v['j'])))
                out['courbe_perso'].append(row)
                print('curve', row, flush=True)
    # 4. contrast: the free curve that explains each step (luma or channels)
    for b in ('STANDARD', 'MONOCHROME'):
        for lot in APPRENTISSAGE:
            for c in (-3, 3):
                v = vue(dossier, lot, f'{COURT[b]} CON{c:+d}')
                if not v:
                    continue
                mono = b == 'MONOCHROME'
                code = base_rendu(P[b], v['x'], v['r'], v['vig'], mono)
                row = {'base': b, 'lot': lot, 'cran': c, 'sans': dm.stats(ecart(P[b], v, mono))}
                for mode, op in (('luma', op_courbe_luma), ('canaux', op_courbe_canaux)):
                    lut = lut_libre(code, v['j'], mode)
                    row[mode] = dm.stats(dm.de2000(dm.code_lab(np.clip(op(code, lut), 0, 1)), dm.code_lab(v['j'])))
                    row[f'lut_{mode}_par_32'] = np.round(lut[::32] * 255, 1).tolist()
                out['contraste'].append(row)
                print('contrast', {k: v for k, v in row.items() if 'lut' not in k}, flush=True)
    # 5. Monochrome: mix of each filter (weights on x, the balanced sensor), curve common to the base
    for f in ('NONE', 'YELLOW', 'ORANGE', 'RED', 'GREEN'):
        nom = 'BASE MONOCHROME' if f == 'NONE' else f'MONOCHRO {f}'
        D = [v for lot in (['lot4'] if f == 'NONE' else ['lot5']) if (v := vue(dossier, lot, nom))]
        if not D:
            continue
        cible = [dm.code_lab(d['j']) for d in D]
        pm = P['MONOCHROME']

        def res(w):
            q = {**pm, 'w': w.tolist()}
            return np.concatenate([(dm.code_lab(np.clip(base_rendu(q, d['x'], d['r'], d['vig'], True), 0, 1)) - c).ravel()
                                   for d, c in zip(D, cible)])
        w = least_squares(res, np.asarray(pm['w']), loss='soft_l1', f_scale=2).x
        e = np.concatenate([ecart({**pm, 'w': w.tolist()}, d, True) for d in D])
        out['filtres'][f] = {'poids_capteur': np.round(w, 4).tolist(), 'somme': round(float(w.sum()), 4), 'ecart': dm.stats(e),
                             'lot': D[0]['lot']}
        print('filter', f, out['filtres'][f], flush=True)
    pathlib.Path(sortie).write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    return out



# --- scene: colorimetry and exposure scale -----------------------------------------------------------------
def mire_ir():
    """Imaging Resource chart (D750, 164 patches): x (same convention as the blocks), reference XYZ (D65)."""
    d = json.loads((RACINE / 'recherche' / 'donnees-films' / 'd750-standard-ir.json').read_text(encoding='utf-8'))
    X, R = np.array(d['XYZ']), np.array(d['raw_equilibre'])
    w = R[18]
    k = X[18, 1] / (d['blanc_mire_fraction_pleine_echelle'] * w[1] / w.max())   # Y per fraction of full scale (G)
    return R / k, X, k, d['noms']


COLORIMETRIE = 'poly'   # critical pass: the root-polynomial beats the 3 × 3 in cross-validation on the chart (1.20 against 1.62)


def traits(x):
    """Terms of the root-polynomial of order 2 (Finlayson et al., 2015): R, G, B, √RG, √GB, √RB (homogeneous of degree 1:
    same rendering at any exposure)."""
    x = np.clip(np.asarray(x, float), 0, None)
    return np.c_[x, np.sqrt(x[:, 0] * x[:, 1]), np.sqrt(x[:, 1] * x[:, 2]), np.sqrt(x[:, 0] * x[:, 2])]


def cam_xyz(x, Mc):
    """x (balanced sensor) → XYZ, by the 3 × 3 matrix or the 3 × 6 root-polynomial."""
    return x @ Mc.T if Mc.shape[1] == 3 else traits(x) @ Mc.T


def matrice_camera(forme=None):
    """M_cam: balanced x → XYZ D65 (Y = fraction · k), fitted in CIELAB on the chart, a neutral staying neutral.
    forme '3x3' (matrix) or 'poly' (root-polynomial, 3 × 6, by default: COLORIMETRIE)."""
    xm, X, k, _ = mire_ir()
    lab = dm.xyz_lab(X)
    blanc = dm.M709.sum(1)
    n = 3 if (forme or COLORIMETRIE) == '3x3' else 6

    def M(q):
        A = q.reshape(3, n - 1)
        return np.c_[A, blanc - A.sum(1)]   # rows: a neutral (all terms equal) → D65 white
    q0 = np.array([[0.73, 0.16], [0.24, 1.0], [0.03, -0.26]])
    q0 = np.c_[q0, np.zeros((3, n - 3))] if n == 6 else q0
    q0 = np.c_[q0[:, :2], q0[:, 2:]] if n == 3 else np.c_[q0[:, :2], np.zeros((3, 1)), q0[:, 2:4]]
    q0 = q0[:, :n - 1].ravel()
    r = least_squares(lambda q: (dm.xyz_lab(k * cam_xyz(xm, M(q))) - lab).ravel(), q0, loss='soft_l1', f_scale=2)
    Mc = M(r.x)
    return Mc, k, dm.stats(dm.de2000(dm.xyz_lab(k * cam_xyz(xm, Mc)), lab))


def scene_xyz(x, Mc, k, vigp=None, r=None, vig=None):
    if vig and vigp is not None:
        x = x * dm.vignetage(vigp[vig], r)[:, None]
    return k * cam_xyz(x, Mc)


def peau(d):
    """Skin blocks of batch 2: box of the face (read on shot 1) and skin color in the Standard JPEG."""
    c = d['centres']
    lab = dm.code_lab(d['j'])
    h = np.degrees(np.arctan2(lab[:, 2], lab[:, 1]))
    C = np.hypot(lab[:, 1], lab[:, 2])
    boite = (c[:, 0] > 2400) & (c[:, 0] < 3750) & (c[:, 1] > 1250) & (c[:, 1] < 2450)
    return boite & (h > 25) & (h < 80) & (C > 8) & (C < 50) & (lab[:, 0] > 25)



# --- rendering of a recipe ----------------------------------------------------------------------------------
LOTS_CURSEURS = ('lot1', 'lot3', 'lot4', 'lot5')   # batch 2: face with little color, gain and rotation poorly determined


def tables_curseurs(m):
    """Per base: CbCr gain per saturation step, rotation (degrees) per hue step; median of the batches, 0 → neutral,
    unmeasured steps interpolated (ln of the gain, rotation) between the neighboring measured steps."""
    out = {}
    for b, rows in m['curseurs'].items():
        rows = [r for r in rows if r['lot'] in LOTS_CURSEURS]
        t = {}
        for cle, champ in (('SAT', 'gain_cbcr'), ('TEI', 'rotation_deg')):
            mes = {0: 0.0}
            for c in sorted({r['cran'] for r in rows if r['curseur'] == cle}):
                v = [r[champ] for r in rows if r['curseur'] == cle and r['cran'] == c]
                mes[c] = float(np.median(np.log(v) if cle == 'SAT' else v))
            cr = np.array(sorted(mes))
            val = np.array([mes[c] for c in cr])
            t[cle] = {'crans_mesures': cr.tolist(), 'valeurs': val.tolist()}
        out[b] = t
    return out


def curseur(tab, b, cle, c):
    t = tab[b][cle]
    v = float(np.interp(c, t['crans_mesures'], t['valeurs']))
    return float(np.exp(v)) if cle == 'SAT' else v


def lut_q(q):
    """Custom curve: 16 regular nodes (codes), increasing, in [0, 1]; 257 values."""
    y = np.minimum(np.cumsum(np.r_[np.exp(q[0]) - 1e-3, np.exp(q[1:])]), 1)
    return np.interp(np.linspace(0, 1, 257), np.linspace(0, 1, len(q)), y)


def q_lut(lut, n=16):
    y = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, 257), lut)
    d = np.maximum(np.diff(y), 1e-4)
    return np.log(np.r_[max(y[0], 0) + 1e-3, d])


def rendu_recette(code_base, gain=1.0, rot=0.0, lut=None):
    c = op_cbcr(code_base, gain, rot)
    return np.clip(op_courbe_luma(c, lut) if lut is not None else c, 0, 1)



# --- evaluation sets --------------------------------------------------------------------------------------
SECTEURS = [('red', 0, 45), ('orange, skin', 45, 75), ('yellow', 75, 105), ('yellow-green', 105, 135), ('green', 135, 165),
            ('cyan-green', 165, 200), ('cyan', 200, 235), ('blue', 235, 290), ('violet', 290, 330), ('magenta', 330, 360)]
JEUX = ('scene', 'peau', 'mire')


def jeux(dossier, m, n_scene=2500, graine=0):
    """x (and radius, vignetting) of the three sets: scene (batches 3, 4, 1: BASE STANDARD shot), skin (batch 2), IR chart."""
    out = {}
    sc = [v for lot in ('lot3', 'lot4', 'lot1') if (v := vue(dossier, lot, 'BASE STANDARD'))]
    sc = sous_ech(sc, n_scene, graine)
    out['scene'] = {'x': np.concatenate([v['x'] for v in sc]), 'r': np.concatenate([v['r'] for v in sc]),
                    'vig': np.concatenate([[v['vig'] or ''] * len(v['x']) for v in sc]), 'lot': np.concatenate([[v['lot']] * len(v['x']) for v in sc])}
    v = vue(dossier, 'lot2', 'BASE STANDARD')
    k = peau(v)
    out['peau'] = {'x': v['x'][k], 'r': v['r'][k], 'vig': np.array([v['vig']] * int(k.sum())), 'lot': np.array(['lot2'] * int(k.sum()))}
    xm, X, kk, noms = mire_ir()
    out['mire'] = {'x': xm, 'r': np.zeros(len(xm)), 'vig': np.array([''] * len(xm)), 'lot': np.array(['ir'] * len(xm)), 'XYZ': X}
    return out


def base_jeu(P, b, J):
    """Modeled output of base b for a set (vignetting by group)."""
    mono = b == 'MONOCHROME'
    out = np.zeros((len(J['x']), 3))
    for g in set(J['vig']):
        k = J['vig'] == g
        out[k] = base_rendu(P[b], J['x'][k], J['r'][k], g or None, mono)
    return out


def xyz_jeu(J, Mc, k, vigp):
    if 'XYZ' in J:
        return J['XYZ']
    out = np.zeros((len(J['x']), 3))
    for g in set(J['vig']):
        s = J['vig'] == g
        out[s] = scene_xyz(J['x'][s], Mc, k, vigp, J['r'][s], g or None)
    return out


EQUILIBRE = 0   # critical pass: 0.5 (weight of a block = blocks in its sector^−0.5) tested, rejected (report §7); 0 = every block weighs the same


def secteur(L, chroma_min=10):
    """Index of the hue sector (SECTEURS) of each Lab color, len(SECTEURS) for the neutrals."""
    h = np.degrees(np.arctan2(L[:, 2], L[:, 1])) % 360
    i = np.searchsorted([b for _, _, b in SECTEURS], h, side='right')
    return np.where(np.hypot(L[:, 1], L[:, 2]) > chroma_min, np.minimum(i, len(SECTEURS) - 1), len(SECTEURS))


def poids_jeu(L, alpha=None):
    """Weight per block of a set (sum of squares = 1: every set weighs the same), higher for the rare hues."""
    alpha = EQUILIBRE if alpha is None else alpha
    s = secteur(L)
    n = np.bincount(s, minlength=len(SECTEURS) + 1)[s].astype(float)
    w = n ** -alpha
    return w / np.sqrt((w ** 2).sum())


def optimiser(codes, cibles, gain0=1.0, rot0=0.0, fixer=False, lut0=None, n=16):
    """Saturation (gain), hue (rotation) and custom curve (luma) that bring the base outputs `codes` (list per
    set) closer to the Lab targets; every set weighs the same, and within a set the rare hues weigh more (EQUILIBRE).
    fixer=True: gain and rotation imposed (integer steps)."""
    poids = [poids_jeu(L)[:, None] for L in cibles]
    q0 = q_lut(np.linspace(0, 1, 257) if lut0 is None else lut0, n)

    def res(q):
        g, t, l = (gain0, rot0, q) if fixer else (np.exp(q[0]), q[1], q[2:])
        lut = lut_q(l)
        return np.concatenate([(w * (dm.code_lab(rendu_recette(c, g, t, lut)) - L)).ravel() for c, L, w in zip(codes, cibles, poids)])
    x0 = q0 if fixer else np.r_[np.log(gain0), rot0, q0]
    r = least_squares(res, x0, loss='soft_l1', f_scale=2, max_nfev=300)
    if fixer:
        return gain0, rot0, lut_q(r.x)
    return float(np.exp(r.x[0])), float(r.x[1]), lut_q(r.x[2:])


def noter(codes, cibles, g, t, lut):
    return {j: dm.stats(dm.de2000(dm.code_lab(rendu_recette(c, g, t, lut)), L)) for j, c, L in zip(JEUX, codes, cibles)}


def score(n):
    return float(np.mean([n[j]['mediane'] for j in JEUX]) + 0.25 * np.mean([n[j]['p90'] for j in JEUX]))


def cran_le_plus_proche(tab, b, cle, v):
    crans = np.arange(-3, 4)
    vals = np.array([curseur(tab, b, cle, c) for c in crans])
    if cle == 'SAT':
        vals, v = np.log(vals), np.log(v)
    o = np.argsort(np.abs(vals - v))[:2]
    return [int(crans[i]) for i in o]


def bases(dossier, chemin_modele, status_a, sortie, profils=None):
    import d750_cibles as dc
    m = json.loads(pathlib.Path(chemin_modele).read_text(encoding='utf-8'))
    P = {b: m['bases'][b]['parametres'] for b in BASES}
    tab = tables_curseurs(m)
    Mc, k, st = matrice_camera()
    J = jeux(dossier, m)
    xyz = {j: xyz_jeu(J[j], Mc, k, P['STANDARD']['vig']) for j in JEUX}
    cibles = dc.toutes(status_a)
    out = {'camera': {'M_cam': Mc.round(5).tolist(), 'k': k, 'ecart_mire': st}, 'n': {j: len(J[j]['x']) for j in JEUX},
           'curseurs': tab, 'profils': {}}
    for nom, f in cibles.items():
        if profils and nom not in profils:
            continue
        L = [f(xyz[j]) for j in JEUX]
        rows = []
        for b in COULEUR:
            codes = [base_jeu(P, b, J[j]) for j in JEUX]
            brut = noter(codes, L, 1, 0, None)
            g, t, lut = optimiser(codes, L)
            cont = noter(codes, L, g, t, lut)
            best = None
            for cs in cran_le_plus_proche(tab, b, 'SAT', g):
                for ch in cran_le_plus_proche(tab, b, 'TEI', t):
                    gg, tt = curseur(tab, b, 'SAT', cs), curseur(tab, b, 'TEI', ch)
                    _, _, l2 = optimiser(codes, L, gg, tt, fixer=True, lut0=lut)
                    n = noter(codes, L, gg, tt, l2)
                    if best is None or score(n) < best[0]:
                        best = (score(n), cs, ch, l2, n)
            _, cs, ch, l2, n = best
            rows.append({'base': b, 'brut': brut, 'continu': {'gain': round(g, 3), 'rotation_deg': round(t, 2), **cont},
                         'saturation': cs, 'teinte': ch, 'ecarts': n, 'score': round(best[0], 3),
                         'lut_257': np.round(l2, 5).tolist()})
            print(nom, b, cs, ch, json.dumps(n), flush=True)
        rows.sort(key=lambda r: r['score'])
        out['profils'][nom] = rows
        pathlib.Path(sortie).write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    return out



# --- black and white ---------------------------------------------------------------------------------------
def gains_kelvin(K, Mc, ref=5600):
    """Gains (R, G, B) that the WB set at K applies on top of that at `ref`, on x: c(ref) / c(K), c = balanced sensor
    RGB of the illuminant (CIE daylight above 4,000 K, blackbody below). Computation, to be verified on
    the coefficients recorded in a NEF taken at K (WB_RBLevels)."""
    import colour

    def xyz(T):
        xy = colour.temperature.CCT_to_xy_CIE_D(T) if T >= 4000 else colour.temperature.CCT_to_xy_Planck(T) \
            if hasattr(colour.temperature, 'CCT_to_xy_Planck') else colour.temperature.CCT_to_xy_Kang2002(T)
        return colour.xy_to_XYZ(xy)
    M3 = Mc if Mc.shape[1] == 3 else matrice_camera('3x3')[0]
    c = lambda T: np.linalg.solve(M3, xyz(T))
    g = c(ref) / c(K)
    return g / g[1]


def lut_trix_actuel(m):
    """Thomas's current "TRI-X": Monochrome, orange filter, contrast +3 (measured curve of the step, luma)."""
    rows = [r for r in m['contraste'] if r['base'] == 'MONOCHROME' and r['cran'] == 3]
    t = np.median([r['lut_luma_par_32'] for r in rows], 0) / 255
    return np.interp(np.linspace(0, 1, 257), np.arange(0, 257, 32) / 256, t)   # table read every 32 steps


CENTILES = {   # perspectives-d200-xt4-d750.md §3.3 (L*, median per image): current "TRI-X" JPEG → retouched scans
    'jpeg_trix_actuel': [2, 11, 37, 64, 80, 90], 'hp5_scans': [8, 32, 60, 79, 90, 94], 'trix_scans': [5, 23, 50, 72, 89, 96]}


def courbe_hp5_scans(m, k):
    """HP5 tonal target "Thomas's way": the tonality of the current TRI-X (Monochrome + contrast +3, without D-Lighting)
    brought percentile by percentile to Thomas's retouched HP5 scans. Returns scene Y → code."""
    pm = m['bases']['MONOCHROME']['parametres']
    w = np.array(m['filtres']['ORANGE']['poids_capteur'])
    lut = lut_trix_actuel(m)
    Lq = np.array(CENTILES['jpeg_trix_actuel'], float)
    Lh = np.array(CENTILES['hp5_scans'], float)

    def f(Y):
        c = dm.courbe(pm['courbe'], np.asarray(Y) / k * w.sum())
        c = np.interp(np.clip(c, 0, 1), np.linspace(0, 1, 257), lut)
        L = dm.code_lab(np.repeat(c[..., None], 3, -1))[..., 0]
        L2 = np.interp(L, np.r_[0, Lq, 100], np.r_[0, Lh, 100])
        return dm.lab_code(np.stack([L2, 0 * L2, 0 * L2], -1))[..., 0]
    return f


def noir_et_blanc(dossier, chemin_modele, sortie):
    import d750_cibles as dc
    m = json.loads(pathlib.Path(chemin_modele).read_text(encoding='utf-8'))
    P = {b: m['bases'][b]['parametres'] for b in BASES}
    Mc, k, _ = matrice_camera()
    J = jeux(dossier, m)
    xyz = {j: xyz_jeu(J[j], Mc, k, P['STANDARD']['vig']) for j in JEUX}
    pm = P['MONOCHROME']
    cibles = {
        'TRI-X': (dc.cible_nb('preset_trix', dc.courbe_trix_preset()), 'mix and curve of the Tri-X preset'),
        'HP5': (dc.cible_nb('hp5_fiche', courbe_hp5_scans(m, k)), "mix from the Ilford datasheet, tonality of Thomas's HP5 scans"),
        'FP4': (dc.cible_nb('fp4_fiche', dc.courbe_film('fp4')), 'mix and curve from the Ilford datasheet (Ilfotec HC)'),
    }
    kelvins = [5000, 5600, 6250, 7100, 8000, 9100, 10000]
    out = {'kelvins': kelvins, 'gains_kelvin': {K: gains_kelvin(K, Mc).round(4).tolist() for K in kelvins}, 'profils': {}}
    for nom, (f, desc) in cibles.items():
        L = [f(xyz[j]) for j in JEUX]
        rows = []
        for filt, fd in m['filtres'].items():
            for K in (kelvins if nom == 'TRI-X' else [5600]):
                g = gains_kelvin(K, Mc)
                p = {**pm, 'w': (np.array(fd['poids_capteur']) * g).tolist()}
                codes = [base_jeu({**P, 'MONOCHROME': p}, 'MONOCHROME', J[j]) for j in JEUX]
                _, _, lut = optimiser(codes, L, 1, 0, fixer=True)
                n = {j: {**dm.stats(dm.de2000(dm.code_lab(rendu_recette(c, 1, 0, lut)), Lj))} for j, c, Lj in zip(JEUX, codes, L)}
                rows.append({'filtre': filt, 'kelvin': K, 'ecarts': n, 'score': round(score(n), 3), 'lut_257': np.round(lut, 5).tolist()})
                print(nom, filt, K, json.dumps(n), flush=True)
        rows.sort(key=lambda r: r['score'])
        out['profils'][nom] = {'cible': desc, 'essais': rows}
        pathlib.Path(sortie).write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    return out



# --- validation: the v0 recipes and the current Portra, photographed -----------------------------------------
V0 = {'CHROME V0': ('chrome', 'CLASSIC CHROME'), 'CLASSIC NEG V0': ('classic-neg', 'CLASSIC NEG'),
      'KODACHROME V0': ('kodachrome', 'KODACHROME'), 'TRI-X DDX V0': ('tri-x', None), 'HP5 DDX V0': ('hp5', None),
      'FP4 DDX V0': ('fp4', None)}


def rendu_complet(P, tab, r, v):
    """Modeled rendering of a recipe as read (decoded block r) on shot v."""
    b = {v: k for k, v in NOM_BASE.items()}.get(r['base'], r['base'].upper().replace('É', 'E'))
    mono = b == 'MONOCHROME'
    p = P[b]
    if mono:
        f = ['NONE', 'YELLOW', 'ORANGE', 'RED', 'GREEN'][['none', 'yellow', 'orange', 'red', 'green'].index(r['filtre'])]
        p = {**p, 'w': P['_filtres'][f]}
    code = base_rendu(p, v['x'], v['r'], v['vig'], mono)
    g = 1.0 if mono else curseur(tab, b, 'SAT', r['saturation'])
    t = 0.0 if mono else curseur(tab, b, 'TEI', r['teinte'])
    lut = np.array(r['lut']) / 32767 if r.get('courbe') else None
    return rendu_recette(code, g, t, lut), b


def validation(dossier, chemin_modele, status_a, sortie):
    import d750_cibles as dc
    import picture_control as pc
    m = json.loads(pathlib.Path(chemin_modele).read_text(encoding='utf-8'))
    P = {b: m['bases'][b]['parametres'] for b in BASES}
    P['_filtres'] = {f: d['poids_capteur'] for f, d in m['filtres'].items()}
    tab = tables_curseurs(m)
    Mc, k, _ = matrice_camera()
    cibles = dc.toutes(status_a)
    out = {'v0': [], 'portra_actuel': {}}
    for lot in ('lot1', 'lot2', 'lot3', 'lot4'):
        for nom, (fich, cible) in V0.items():
            v = vue(dossier, lot, nom)
            if not v:
                continue
            r, _ = lut_recette(RACINE / 'recettes' / 'd750-v0' / 'usb' / f'{fich}.json')
            pred, b = rendu_complet(P, tab, r, v)
            row = {'lot': lot, 'vue': nom, 'modele_contre_jpeg': dm.stats(dm.de2000(dm.code_lab(pred), dm.code_lab(v['j'])))}
            if cible:
                L = cibles[cible](scene_xyz(v['x'], Mc, k, P['STANDARD']['vig'], v['r'], v['vig']))
                row['jpeg_contre_cible'] = dm.stats(dm.de2000(dm.code_lab(v['j']), L))
                row['base_brute_contre_cible'] = dm.stats(dm.de2000(dm.code_lab(np.clip(base_rendu(P['STANDARD'], v['x'], v['r'], v['vig']), 0, 1)), L))
            out['v0'].append(row)
            print(json.dumps(row), flush=True)
    # current Portra: Portrait, saturation +1, hue −1, brightness +1 (not measured: free curve fitted)
    v = vue(dossier, 'lot2', 'PORTRA ACTUEL')
    r = pc.lire_bloc_ptp((pathlib.Path(dossier).parent / 'data' / 'lot2' / 'blocs' / '24.bin').read_bytes()) \
        if (pathlib.Path(dossier).parent / 'data' / 'lot2' / 'blocs' / '24.bin').exists() else \
        {'base': 'Portrait', 'saturation': 1.0, 'teinte': -1.0, 'courbe': False}
    code = base_rendu(P['PORTRAIT'], v['x'], v['r'], v['vig'])
    g, t = curseur(tab, 'PORTRAIT', 'SAT', r['saturation']), curseur(tab, 'PORTRAIT', 'TEI', r['teinte'])
    c = op_cbcr(code, g, t)
    e0 = dm.de2000(dm.code_lab(np.clip(c, 0, 1)), dm.code_lab(v['j']))
    lut = lut_libre(c, v['j'], 'luma')
    e1 = dm.de2000(dm.code_lab(np.clip(op_courbe_luma(c, lut), 0, 1)), dm.code_lab(v['j']))
    out['portra_actuel'] = {'reglages': {k2: r[k2] for k2 in ('base', 'saturation', 'teinte', 'accentuation', 'contraste', 'luminosite', 'clarte') if k2 in r},
                            'sans_luminosite': dm.stats(e0), 'avec_courbe_luminosite': dm.stats(e1),
                            'lut_luminosite_plus1_257': np.round(lut, 5).tolist()}
    print('portra', out['portra_actuel']['sans_luminosite'], out['portra_actuel']['avec_courbe_luminosite'], np.round(lut[::32] * 255, 1))
    pathlib.Path(sortie).write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    return out



KELVINS = (4000, 4500, 5000, 5300, 5600, 6250, 7100, 8000, 10000)


def balance(dossier, chemin_modele, status_a, sortie, essais, kelvins=KELVINS, vm=(0.0,)):
    """Effect of a fixed WB other than 5,600 K (the scene itself does not change): essais = [(profile, base or filter)].
    vm: green-magenta shifts, in ln of the gain of the sensor's green (> 0: more green, image more magenta), the G-M axis of
    fine-tuning (size of a step: to be read in the WB_RBLevels of a NEF). For the B&W profiles, targets from noir_et_blanc."""
    import d750_cibles as dc
    m = json.loads(pathlib.Path(chemin_modele).read_text(encoding='utf-8'))
    P = {b: m['bases'][b]['parametres'] for b in BASES}
    tab = tables_curseurs(m)
    Mc, k, _ = matrice_camera()
    J = jeux(dossier, m)
    xyz = {j: xyz_jeu(J[j], Mc, k, P['STANDARD']['vig']) for j in JEUX}
    nb = {'HP5': lambda: dc.cible_nb('hp5_fiche', courbe_hp5_scans(m, k)), 'FP4': lambda: dc.cible_nb('fp4_fiche', dc.courbe_film('fp4')),
          'TRI-X': lambda: dc.cible_nb('preset_trix', dc.courbe_trix_preset())}
    out = []
    for profil, b in essais:
        f = nb[profil]() if profil in nb else dc.toutes(status_a)[profil]
        L = [f(xyz[j]) for j in JEUX]
        for K, v in [(K, v) for K in kelvins for v in vm]:
            g = gains_kelvin(K, Mc) * np.array([1, np.exp(v), 1])
            if profil in nb:
                p = {**P['MONOCHROME'], 'w': (np.array(m['filtres'][b]['poids_capteur']) * g).tolist()}
                codes = [base_jeu({**P, 'MONOCHROME': p}, 'MONOCHROME', {**J[j]}) for j in JEUX]
                gg, tt, lut = optimiser(codes, L, 1, 0, fixer=True)
                cs = ch = None
            else:
                codes = [base_jeu(P, b, {**J[j], 'x': J[j]['x'] * g}) for j in JEUX]
                g0, t0, lut = optimiser(codes, L)
                cs = int(np.clip(np.round(np.interp(np.log(g0), tab[b]['SAT']['valeurs'], tab[b]['SAT']['crans_mesures'])), -3, 3))
                ch = int(np.clip(np.round(np.interp(t0, tab[b]['TEI']['valeurs'], tab[b]['TEI']['crans_mesures'])), -3, 3))
                gg, tt = curseur(tab, b, 'SAT', cs), curseur(tab, b, 'TEI', ch)
                _, _, lut = optimiser(codes, L, gg, tt, fixer=True, lut0=lut)
            n = noter(codes, L, gg, tt, lut)
            out.append({'profil': profil, 'base': b, 'kelvin': K, 'vert_magenta': v, 'saturation': cs, 'teinte': ch, 'ecarts': n,
                        'score': round(score(n), 3), 'lut_257': np.round(lut, 5).tolist()})
            print(profil, b, K, v, cs, ch, json.dumps(n), flush=True)
        pathlib.Path(sortie).write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    return out



# --- v1 recipes ---------------------------------------------------------------------------------------------
# sharpening and clarity: not measured by the sessions (uniform blocks); taken from Thomas's current Picture Controls
# when there is one (October 2026 USB probe), otherwise sharpening 3 (Standard's default) and clarity 0
# (slot, target, name in the camera, file, sharpening and clarity). Thomas wants names without a version in the
# camera (October 2026): the version is in the file name and in resume.json.
EMPLACEMENTS = [
    ('C-1', 'KODACHROME VIF', 'KODACHROME', 'kodachrome-v2', {'accentuation': 4, 'clarte': 1}),   # report §3.5 bis
    ('C-2', 'CLASSIC CHROME', 'CLASSIC CHROME', 'classic-chrome-v1', {'accentuation': 3, 'clarte': 0}),
    ('C-3', 'CLASSIC NEG', 'CLASSIC NEG', 'classic-neg-v1', {'accentuation': 3, 'clarte': 0}),
    ('C-4', 'POSITIVE', 'POSITIVE', 'positive-v1', {'accentuation': 3, 'clarte': 0}),
    ('C-5', 'PORTRA ESPRIT', 'PORTRA 400', 'portra-400-v2', {'accentuation': 4, 'clarte': 0}),   # report §3.6 bis
    ('C-6', 'HASSELBLAD', 'HASSELBLAD', 'hasselblad-v1', {'accentuation': 3, 'clarte': 0}),
    ('C-7', 'TRI-X', 'TRI-X', 'tri-x-v1', {'accentuation': 5, 'clarte': 1}),
    ('C-8', 'HP5', 'HP5+', 'hp5-v1', {'accentuation': 4, 'clarte': -1}),
    ('C-9', 'FP4', 'FP4+', 'fp4-v1', {'accentuation': 4, 'clarte': 0}),
]
VARIANTES = []   # first delivery (October 2026): no variant; e.g. ('PORTRA SCANS', 'PORTRA SCANS V1', {...})
NOM_BASE = {'STANDARD': 'Standard', 'NEUTRE': 'Neutral', 'SATURE': 'Vivid', 'MONOCHROME': 'Monochrome', 'PORTRAIT': 'Portrait',
            'PAYSAGE': 'Landscape', 'UNIFORME': 'Flat'}


def lut_entiers(lut):
    v = np.round(np.clip(np.asarray(lut), 0, 1) * 32767).astype(int)
    return np.maximum.accumulate(v).tolist()


# recommended WB and recipe computed for it (balance.json). v1: Mallett Kodachrome, Neutral at 5,000 K; v2: spektrafilm
# target +20%, Standard at 6,250 K (report §3.5 bis)
WB_CHOIX = {'KODACHROME VIF': ('STANDARD', 6250)}
# Tri-X (U1): "green" and "none" at 10,000 K are within 0.05 of score (1.26 and 1.31), below the precision of the model; "none" is kept
NB_CHOIX = {'TRI-X': ('NONE', 10000)}


def recettes(chemin_bases, chemin_nb, chemin_validation, dossier_sortie, choix=None, chemin_balance=None):
    """Writes one USB recipe per slot (format of recettes/d750-v0/usb) and resume.json (predicted differences).
    choix: {profile: base} to impose a base (otherwise the best of the ranking); chemin_balance: recipes
    computed for another WB (WB_CHOIX), the 5,600 K recipe is then written as a variant."""
    import picture_control as pc
    B = {'profils': {}}   # chemin_bases: one `bases` file, or several separated by commas
    for c in str(chemin_bases).split(','):
        B['profils'].update(json.loads(pathlib.Path(c).read_text(encoding='utf-8'))['profils'])
    N = json.loads(pathlib.Path(chemin_nb).read_text(encoding='utf-8'))
    V = json.loads(pathlib.Path(chemin_validation).read_text(encoding='utf-8'))
    Wb = json.loads(pathlib.Path(chemin_balance).read_text(encoding='utf-8')) if chemin_balance else []
    choix = choix or {}
    sortie = pathlib.Path(dossier_sortie)
    (sortie / 'usb').mkdir(parents=True, exist_ok=True)
    resume = []
    for slot, profil, nom, fichier, fixes in EMPLACEMENTS:
        info = {'emplacement': slot, 'profil': profil, 'nom': nom, 'fichier': f'usb/{fichier}.json',
                'version': fichier.rsplit('-', 1)[1]}
        if profil in WB_CHOIX and Wb:
            bw, K = WB_CHOIX[profil]
            r = next(x for x in Wb if x['profil'] == profil and x['base'] == bw and x['kelvin'] == K and not x.get('vert_magenta'))
            rec = {'nom': nom, 'base': NOM_BASE[bw], 'reglages': {**fixes, 'saturation': r['saturation'], 'teinte': r['teinte']},
                   'courbe': {'lut': lut_entiers(r['lut_257'])}}
            info.update(base=bw, saturation=r['saturation'], teinte=r['teinte'], kelvin=K, ecarts_prevus=r['ecarts'])
            if profil in B['profils']:   # 5,600 K variant, if the target was also passed to `bases`
                r5 = B['profils'][profil][0]
                var = {'nom': f'{nom} 5600K'[:19], 'base': NOM_BASE[r5['base']],
                       'reglages': {**fixes, 'saturation': r5['saturation'], 'teinte': r5['teinte']}, 'courbe': {'lut': lut_entiers(r5['lut_257'])}}
                fv = f"{fichier}-variante-5600k.json"
                (sortie / 'usb' / fv).write_text(json.dumps(var, ensure_ascii=False), encoding='utf-8')
                info['variante_5600K'] = {'fichier': f'usb/{fv}', 'base': r5['base'], 'saturation': r5['saturation'],
                                          'teinte': r5['teinte'], 'ecarts_prevus': r5['ecarts']}
        elif profil in B['profils']:
            rows = B['profils'][profil]
            r = next(x for x in rows if x['base'] == choix[profil]) if profil in choix else rows[0]
            rec = {'nom': nom, 'base': NOM_BASE[r['base']],
                   'reglages': {**fixes, 'saturation': r['saturation'], 'teinte': r['teinte']},
                   'courbe': {'lut': lut_entiers(r['lut_257'])}}
            info.update(base=r['base'], saturation=r['saturation'], teinte=r['teinte'], ecarts_prevus=r['ecarts'], base_brute=r['brut'])
        elif profil in N['profils']:
            f0, K0 = NB_CHOIX.get(profil, (None, 5600))
            r = next(x for x in N['profils'][profil]['essais'] if x['kelvin'] == K0 and (f0 is None or x['filtre'] == f0))
            rec = {'nom': nom, 'base': 'Monochrome', 'reglages': {**fixes, 'filtre': r['filtre'].lower()},
                   'courbe': {'lut': lut_entiers(r['lut_257'])}}
            info.update(base='MONOCHROME', filtre=r['filtre'], kelvin=r['kelvin'], ecarts_prevus=r['ecarts'], cible=N['profils'][profil]['cible'])
        else:   # Portra: faithful translation of the current Portra, for lack of a target (see the report)
            pa = V['portra_actuel']['reglages']
            rec = {'nom': nom, 'base': 'Portrait', 'reglages': {**fixes, 'saturation': pa.get('saturation', 1), 'teinte': pa.get('teinte', -1),
                                                               'contraste': pa.get('contraste', 0), 'luminosite': pa.get('luminosite', 1)}}
            info.update(base='PORTRAIT', reprise_du_portra_actuel=pa)
        b = pc.bloc_recette(rec)
        r2 = pc.lire_bloc_ptp(b)
        info['octets'] = len(b)
        (sortie / 'usb' / f"{fichier}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding='utf-8')
        resume.append(info)
        print(slot, nom, len(b), {k: r2[k] for k in r2 if k not in ('lut', 'courbe_entete')}, flush=True)
    # variants to be decided between in the control batch (Portra: options 1 and 2, report §3.6)
    for profil, nom, fixes in VARIANTES:
        if profil not in B['profils']:
            continue
        r = B['profils'][profil][0]
        rec = {'nom': nom, 'base': NOM_BASE[r['base']], 'reglages': {**fixes, 'saturation': r['saturation'], 'teinte': r['teinte']},
               'courbe': {'lut': lut_entiers(r['lut_257'])}}
        pc.bloc_recette(rec)
        f = f"{nom.lower().replace(' ', '-')}.json"
        (sortie / 'usb' / f).write_text(json.dumps(rec, ensure_ascii=False), encoding='utf-8')
        resume.append({'emplacement': 'variante', 'profil': profil, 'nom': nom, 'base': r['base'], 'saturation': r['saturation'],
                       'teinte': r['teinte'], 'ecarts_prevus': r['ecarts'], 'base_brute': r['brut'], 'fichier': f'usb/{f}'})
        print('variant', nom, r['base'], r['saturation'], r['teinte'], flush=True)
    (sortie / 'resume.json').write_text(json.dumps(resume, ensure_ascii=False, indent=1), encoding='utf-8')
    return resume



def detail_lots(dossier, chemin_modele, chemin_bases, status_a, profil):
    """Differences per batch (scene) of each base's optimized recipes for a profile: is the retained base the best everywhere?"""
    import d750_cibles as dc
    m = json.loads(pathlib.Path(chemin_modele).read_text(encoding='utf-8'))
    B = json.loads(pathlib.Path(chemin_bases).read_text(encoding='utf-8'))['profils'][profil]
    P = {b: m['bases'][b]['parametres'] for b in BASES}
    tab = tables_curseurs(m)
    Mc, k, _ = matrice_camera()
    f = dc.toutes(status_a)[profil]
    out = {}
    for lot in ('lot1', 'lot3', 'lot4', 'lot5'):
        v = vue(dossier, lot, 'BASE STANDARD') or vue(dossier, lot, 'STANDARD SAT-1')
        L = f(scene_xyz(v['x'], Mc, k, P['STANDARD']['vig'], v['r'], v['vig']))
        for r in B:
            code = base_rendu(P[r['base']], v['x'], v['r'], v['vig'])
            pred = rendu_recette(code, curseur(tab, r['base'], 'SAT', r['saturation']), curseur(tab, r['base'], 'TEI', r['teinte']),
                                 np.array(r['lut_257']))
            out.setdefault(r['base'], {})[lot] = dm.stats(dm.de2000(dm.code_lab(pred), L))
    return out



# --- target measured on NEF + export pairs (Portra: the Portra preset) ---------------------------------------
def cible_paires(chemin_npz, sortie, wb_libre=False, graine=0, par_image=1500, look=None, lisse=0.0, grain=False):
    """Model of a software rendering from pairs of D750 NEF + exported JPEG:
    Lab = CbCr_stage(T(K · XYZ_scene · g_image)), K 3 × 3, T increasing curve (same on the three channels), g_image an
    exposure gain per photo. With `look` (known Lightroom Look profile, e.g. the Portra preset): only the base that
    Lightroom puts under the Look is fitted (T(K · XYZ) in Adobe RGB gamma 2.2, without the stage), then the real table is
    applied; the target then holds on all colors, even those missing from the pairs. Other parameters:
    exposure gain per photo (the software's exposure adjustments), and if wb_libre an R and B gain per photo (WB changed
    in the software). One photo out of four is held out (only its gains are fitted). The median gain is carried over into
    K: the mean brightness of the exports becomes that of the target.
    lisse: penalty on the changes of slope of the curve from one node to the next (without it, the curve may jump in
    the tones where the pairs have few blocks, e.g. a jump from L* 5 to 44 over one stop in the shadows).
    grain: exports with grain (e.g. the Portra preset); the uniformity threshold of the JPEG goes from 2.5 to 8 levels, otherwise almost
    all the blocks below mid-gray are rejected (uniformity is still ensured by the criterion on the NEF)."""
    d = dict(np.load(chemin_npz, allow_pickle=True))
    Mc, k, _ = matrice_camera()
    j, js, x, xs, xm, img = d['jpg'], d['jpg_std'], d['raw'], d['raw_std'], d['raw_max'], d['image']
    ok = (xm < 0.9) & (j.min(1) > 2) & (j.max(1) < 253) & (x.min(1) > 2e-4)
    ok &= js.max(1) < np.maximum(8 if grain else 2.5, 0.04 * j.mean(1))
    ok &= (xs / np.maximum(x, 1e-4)).max(1) < 0.08
    rng = np.random.default_rng(graine)
    ids = np.unique(img[ok])
    garde = np.concatenate([rng.choice(np.flatnonzero(ok & (img == i)), min(par_image, int((ok & (img == i)).sum())), replace=False)
                            for i in ids])
    X = k * cam_xyz(x[garde], Mc)
    L = dm.code_lab(j[garde] / 255)
    I = np.searchsorted(ids, img[garde])
    test = ids[3::4]
    tr = ~np.isin(ids[I], test)
    nI = len(ids)
    nw = 2 * nI if wb_libre else 0
    if look:
        import d750_cibles as dc
        table = dc.table_look(look)
        K0 = np.linalg.inv(dc.M_ARGB_XYZ)
    else:
        K0 = np.linalg.inv(dm.M709)

    def sortie_(q, X, I):
        K = q[:9].reshape(3, 3)
        g = np.exp(q[9 + 28 + NE:9 + 28 + NE + nI])[I]
        lin = (X @ K.T) * g[:, None]
        if wb_libre:
            w = q[9 + 28 + NE + nI:].reshape(nI, 2)[I]
            lin = lin * np.c_[np.exp(w[:, 0]), np.ones(len(I)), np.exp(w[:, 1])]
        if look:
            return dc.appliquer_look(table, dm.courbe(q[9:9 + 28], lin))
        return dm.etage(q[9 + 28:9 + 28 + NE], dm.courbe(q[9:9 + 28], lin))

    q0 = np.r_[K0.ravel(), dm.courbe_init(), np.zeros(NE), np.zeros(nI), np.zeros(nw)]
    res = lambda q, m: (dm.code_lab(np.clip(sortie_(q, X[m], I[m]), 0, 1)) - L[m]).ravel()
    utiles = dm.NOEUDS * 2.5 < 1   # nodes under the clipping of the starting curve
    pen = lambda q: lisse * np.sqrt(tr.sum()) * np.diff(q[9:9 + 28][utiles])
    q = least_squares(lambda q: np.r_[res(q, tr), pen(q)], q0, loss='soft_l1', f_scale=2, max_nfev=600).x
    # held-out photos: only their gains (and WB) move
    libres = np.r_[9 + 28 + NE + np.flatnonzero(np.isin(ids, test))]
    if wb_libre:
        libres = np.r_[libres, [9 + 28 + NE + nI + 2 * i + c for i in np.flatnonzero(np.isin(ids, test)) for c in (0, 1)]]

    def res_test(v):
        qq = q.copy()
        qq[libres] = v
        return res(qq, ~tr)
    if (~tr).any():   # start at the median gain of the fitting photos (otherwise clipped images, zero gradient)
        g0 = 9 + 28 + NE + np.flatnonzero(np.isin(ids, test))
        q[g0] = np.median(np.delete(q[9 + 28 + NE:9 + 28 + NE + nI], np.flatnonzero(np.isin(ids, test))))
        q[libres] = least_squares(res_test, q[libres], loss='soft_l1', f_scale=2).x
    med = np.median(q[9 + 28 + NE:9 + 28 + NE + nI])
    q[:9] *= np.exp(med)
    q[9 + 28 + NE:9 + 28 + NE + nI] -= med
    e = dm.de2000(dm.code_lab(np.clip(sortie_(q, X, I), 0, 1)), L)
    out = {'source': pathlib.Path(chemin_npz).name, 'photos': int(nI), 'blocs': int(len(X)), 'wb_libre': wb_libre,
           'look': pathlib.Path(look).name if look else None, 'lisse': lisse, 'grain': grain,
           'ajustement': dm.stats(e[tr]), 'tenu_a_part': dm.stats(e[~tr]) if (~tr).any() else None,
           'K': q[:9].reshape(3, 3).round(6).tolist(), 'courbe': q[9:9 + 28].tolist(), 'etage': q[9 + 28:9 + 28 + NE].tolist(),
           'gains_il': (q[9 + 28 + NE:9 + 28 + NE + nI] / np.log(2)).round(2).tolist()}
    pathlib.Path(sortie).write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({c: out[c] for c in ('photos', 'blocs', 'ajustement', 'tenu_a_part', 'gains_il')}), flush=True)
    return out



def scans(dossier, sortie=None, cote=600):
    """Signature of a film on scans (e.g. Thomas's Portra 400): percentiles of L* and tint of the neutral tones
    (chroma < 12) per lightness band, median per image then median of the images. No reference scene: this is a
    trend check (cold or warm shadows, highlights, density), not a color-by-color target."""
    import glob
    from d750_blocs import jpeg_srgb
    fs = sorted(glob.glob(str(pathlib.Path(dossier) / '*.jp*g')) + glob.glob(str(pathlib.Path(dossier) / '*.JP*G')))
    tranches = [(5, 25), (25, 45), (45, 65), (65, 85), (85, 98)]
    C, T = [], []
    for f in fs:
        a = jpeg_srgb(f)
        k = max(1, int(max(a.shape[:2]) / cote))
        lab = dm.code_lab(a[::k, ::k].reshape(-1, 3) / 255)
        C.append(np.percentile(lab[:, 0], [5, 25, 50, 75, 95, 99]))
        ch = np.hypot(lab[:, 1], lab[:, 2])
        row = []
        for lo, hi in tranches:
            m = (lab[:, 0] >= lo) & (lab[:, 0] < hi) & (ch < 12)
            row.append(np.median(lab[m, 1:], 0) if m.sum() > 200 else [np.nan, np.nan])
        T.append(row)
    C, T = np.array(C), np.array(T, float)
    out = {'images': len(fs), 'L_centiles_5_25_50_75_95_99': np.round(np.median(C, 0), 1).tolist(),
           'neutres_a_b_par_tranche_L': {f'{lo}-{hi}': np.round(np.nanmedian(T[:, i], 0), 2).tolist() for i, (lo, hi) in enumerate(tranches)}}
    print(json.dumps(out, ensure_ascii=False))
    if sortie:
        pathlib.Path(sortie).write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    return out



# --- critical pass -------------------------------------------------------------------------------------------
def ecarts_par_teinte(Lp, Lt, chroma_min=10):
    """Predicted difference against the target per hue sector of the target: median ΔE2000, hue shift (degrees, predicted −
    target), chroma ratio, difference in L*."""
    Ct, Cp = np.hypot(*Lt[:, 1:].T), np.hypot(*Lp[:, 1:].T)
    ht = np.degrees(np.arctan2(Lt[:, 2], Lt[:, 1])) % 360
    dh = (np.degrees(np.arctan2(Lp[:, 2], Lp[:, 1])) - ht + 180) % 360 - 180
    e = dm.de2000(Lp, Lt)
    out = []
    for nom, a, b in SECTEURS:
        m = (Ct > chroma_min) & (ht >= a) & (ht < b)
        if m.sum() >= 15:
            out.append({'secteur': nom, 'n': int(m.sum()), 'dE': round(float(np.median(e[m])), 2),
                        'teinte_deg': round(float(np.median(dh[m])), 1), 'chroma_x': round(float(np.median(Cp[m] / Ct[m])), 2),
                        'dL': round(float(np.median(Lp[m, 0] - Lt[m, 0])), 1)})
    m = Ct <= chroma_min
    out.append({'secteur': 'neutrals', 'n': int(m.sum()), 'dE': round(float(np.median(e[m])), 2),
                'da': round(float(np.median(Lp[m, 1] - Lt[m, 1])), 1), 'db': round(float(np.median(Lp[m, 2] - Lt[m, 2])), 1),
                'dL': round(float(np.median(Lp[m, 0] - Lt[m, 0])), 1)})
    return out



def evaluer_recettes(dossier, chemin_modele, status_a, recettes):
    """Differences of a list of recipes (dicts: profil, base, saturation, teinte, lut_257, kelvin, vert_magenta, filtre)
    against their target, with the current colorimetry and sets: per set, and per hue sector (scene + chart)."""
    import d750_cibles as dc
    m = json.loads(pathlib.Path(chemin_modele).read_text(encoding='utf-8'))
    P = {b: m['bases'][b]['parametres'] for b in BASES}
    tab = tables_curseurs(m)
    Mc, k, _ = matrice_camera()
    J = jeux(dossier, m)
    xyz = {j: xyz_jeu(J[j], Mc, k, P['STANDARD']['vig']) for j in JEUX}
    C = dc.toutes(status_a)
    C.update({'TRI-X': dc.cible_nb('preset_trix', dc.courbe_trix_preset()),
              'HP5': dc.cible_nb('hp5_fiche', courbe_hp5_scans(m, k)), 'FP4': dc.cible_nb('fp4_fiche', dc.courbe_film('fp4'))})
    out = []
    for r in recettes:
        g = gains_kelvin(r.get('kelvin') or 5600, Mc) * np.array([1, np.exp(r.get('vert_magenta') or 0), 1])
        L, Lp = {}, {}
        for j in JEUX:
            L[j] = C[r['profil']](xyz[j])
            if r['base'] == 'MONOCHROME':
                pm = {**P['MONOCHROME'], 'w': (np.array(m['filtres'][r['filtre']]['poids_capteur']) * g).tolist()}
                code = base_jeu({**P, 'MONOCHROME': pm}, 'MONOCHROME', J[j])
                Lp[j] = dm.code_lab(rendu_recette(code, 1, 0, np.array(r['lut_257'])))
            else:
                code = base_jeu(P, r['base'], {**J[j], 'x': J[j]['x'] * g})
                Lp[j] = dm.code_lab(rendu_recette(code, curseur(tab, r['base'], 'SAT', r['saturation']),
                                                  curseur(tab, r['base'], 'TEI', r['teinte']), np.array(r['lut_257'])))
        res = {j: dm.stats(dm.de2000(Lp[j], L[j])) for j in JEUX}
        sect = ecarts_par_teinte(np.r_[Lp['scene'], Lp['mire']], np.r_[L['scene'], L['mire']])
        out.append({**{c: r.get(c) for c in ('nom', 'profil', 'base', 'saturation', 'teinte', 'filtre', 'kelvin', 'vert_magenta')},
                    'ecarts': res, 'score': round(score(res), 3), 'secteurs': sect})
    return out


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == 'modele':
        modele(a[1], a[2])
    elif a and a[0] == 'validation':
        validation(a[1], a[2], a[3], a[4])
    elif a and a[0] == 'balance':
        balance(a[1], a[2], a[3], a[4], [tuple(e.split(':')) for e in a[5].split(',')],
                kelvins=[int(v) for v in a[a.index('--kelvins') + 1].split(',')] if '--kelvins' in a else KELVINS,
                vm=[float(v) for v in a[a.index('--vm') + 1].split(',')] if '--vm' in a else (0.0,))
    elif a and a[0] == 'recettes':
        recettes(a[1], a[2], a[3], a[5], chemin_balance=a[4])
    elif a and a[0] == 'cible-paires':
        cible_paires(a[1], a[2], wb_libre='--wb-libre' in a, look=a[a.index('--look') + 1] if '--look' in a else None,
                     lisse=float(a[a.index('--lisse') + 1]) if '--lisse' in a else 0.0, grain='--grain' in a)
    elif a and a[0] == 'scans':
        scans(a[1], a[2] if len(a) > 2 else None)
    elif a and a[0] == 'nb':
        noir_et_blanc(a[1], a[2], a[3])
    elif a and a[0] == 'bases':
        bases(a[1], a[2], a[3], a[4], a[5].split(',') if len(a) > 5 else None)
    else:
        print(__doc__)
        sys.exit(2)
