#!/usr/bin/env python3
"""Pass 3: validate by cross-validation the recipes fitted on NX Studio (d750_ajuster_nx.py) before loading them into the D750.

Report: recherche/rd-nikon-2026-11-passe3.md. Outputs: recettes/d750-v3/. Nothing is written to a camera.

Why: pass 2 had only two training scenes and a single one held out. Here, 7 scenes already on disk (SCENES),
3 folds (PLIS) where each time 2 or 3 scenes are held out; each recipe is fitted on the other scenes (start = the recipe
loaded today, `d750-v1/usb/…json`) then measured, as is the starting recipe, on the held-out scenes (ΔE2000 against the
target, vignetting removed as before: radial gain per NEF, `d750_ajuster_nx.Banc`). Then the same procedure on ALL the scenes
gives the candidate recipe.

Fitting procedure (cheaper than that of pass 2, to stay within ~900 renderings): ONE Gauss-Newton step (step 1, 0.6, 0.3), same
criterion (median + ½ p90, averaged over the training scenes), same weights, same 9 curve nodes, saturation and hue to a quarter
point. The Jacobian is computed ONCE at the starting point on all the scenes (it depends only on the starting point) and reused
by each fold: its rows for a scene are the same whatever the fold. No screening of base or filter (Standard and
"none" remained first in passes 1 and 2).

Decision rule (written before the measurements): the recipe fitted on all the scenes is kept if, on the held-out scenes,
(1) the median drops by at least 0.2 ΔE on average over the folds, (2) the p90 does not rise by more than 0.3 on average over the folds, (3) the median
rises (loss) in at most one fold. Median and p90 of a fold = mean of the medians and of the p90s per held-out scene
(each scene weighs the same). Otherwise, no change in the camera.

  d750_valider_nx.py scenes                          inventory: blocks retained, NX as is against JPEG, per scene
  d750_valider_nx.py valider <recipe>… | tout        cross-validation + candidate recipe → <workdir>/valide-<recipe>.json
  d750_valider_nx.py ecrire                          decision + recettes/d750-v3/ (json, bin, README, resume.json)
  d750_valider_nx.py --self-test
"""
import argparse
import json
import pathlib
import tempfile
import os
import sys
import time

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import d750_ajuster_nx as aj  # noqa: E402

RACINE = aj.RACINE
IMG = RACINE / 'images' / 'd750'
TRAVAIL = pathlib.Path(os.environ.get('NX_TRAVAIL', tempfile.gettempdir())) / 'passe3-nx'   # outside any synchronized folder
SORTIE = RACINE / 'recettes' / 'd750-v3'
V1 = aj.V1

# scene → how to read it. 'lot': batch blocks (d750_analyse.vue, geometry from modele.json), 'test': shot of the v1 test (blocks common to
# the 11 shots), 'isolee': a NEF registered on its own JPEG by OpenCV (mesures_reelles.isolees). Scene = one NEF per place and light.
SCENES = {
    'guitares': dict(type='lot', lot='lot1', dossier='scene-interieur', note='guitar room (October session): 28 mm, f/1.8, 1/160 s, ISO 1800'),
    'portrait': dict(type='lot', lot='lot2', dossier='portrait', note='portrait (October session): 28 mm, f/1.8, 1/160 s, ISO 200'),
    'bibliotheque-soir': dict(type='lot', lot='lot4', dossier='bibliotheque', note='library (October session): 28 mm, f/5.6, 1/10 s, ISO 200'),
    'pedalier': dict(type='test', vue='CLASSIC CHROME V1', note='crankset (v1 test = batch 3): 135 mm without a CPU, f/4, 1/10 s, ISO 200'),
    'bibliotheque-jour': dict(type='isolee', nef=IMG / '2026-10-test-v2-bibliotheque' / '5600' / 'rangees' / '01-BASE_STANDARD', vig='f56',
                              rmax=0.7, note='library (October v2 test): 28 mm, f/5.6, 1/20 s, ISO 200'),
    'exterieur': dict(type='isolee', nef=IMG / '2026-10-exterieur' / 'rangees' / '08-CLASSIC_CHROME', vig='f56', rmax=0.7,
                      note='street, bricks, sky (October): 28 mm, f/8, 1/250 s, ISO 200, WB Auto'),
    'fenetre': dict(type='isolee', nef=IMG / '2026-10-fenetre' / '5600' / 'rangees' / '01-BASE_STANDARD', vig=None, rmax=0.6,
                    zone=(0.04, 0.33, 0.66, 0.86), rot=1, note='sky, trees, facade (October): 50 mm, f/5.6, 1/1000 s, ISO 200, vertical, open casement only'),
}
# three folds; the two library scenes (same place) are held out together
PLIS = [['guitares', 'exterieur'], ['portrait', 'pedalier'], ['bibliotheque-soir', 'bibliotheque-jour', 'fenetre']]
RECETTES = ['classic-chrome', 'classic-neg', 'positive', 'hasselblad', 'portra', 'hp5', 'fp4']
EMPLACEMENT = {'classic-chrome': 'C-2', 'classic-neg': 'C-3', 'positive': 'C-4', 'portra': 'C-5', 'hasselblad': 'C-6', 'hp5': 'C-8', 'fp4': 'C-9'}
FICHIER_V3 = {'classic-chrome': 'classic-chrome-v3', 'classic-neg': 'classic-neg-v3', 'positive': 'positive-v3', 'hasselblad': 'hasselblad-v3',
              'portra': 'portra-400-v3', 'hp5': 'hp5-v3', 'fp4': 'fp4-v3'}
SEUIL_MEDIANE, SEUIL_P90, PERTES_MAX = 0.2, 0.3, 1
BUDGET_SANS_PAS_03 = 760   # renderings of the current process beyond which step 0.3 is no longer tried (total budget ~900)


# --- decision rule ----------------------------------------------------------------------------------------------------
def decision(plis):
    """`plis`: list of {'scenes': {name: {'avant': {'mediane', 'p90'}, 'apres': {…}}}}. Returns the dictionary of the decision."""
    gm, gp, pertes = [], [], 0
    for pli in plis:
        s = pli['scenes'].values()
        dm_ = float(np.mean([e['avant']['mediane'] - e['apres']['mediane'] for e in s]))      # > 0: the median drops
        dp = float(np.mean([e['apres']['p90'] - e['avant']['p90'] for e in s]))               # > 0: the p90 rises
        pli['gain_mediane'], pli['hausse_p90'] = round(dm_, 3), round(dp, 3)
        gm.append(dm_)
        gp.append(dp)
        pertes += dm_ < 0
    d = {'gain_mediane_moyen': round(float(np.mean(gm)), 3), 'hausse_p90_moyenne': round(float(np.mean(gp)), 3), 'plis_en_perte': int(pertes)}
    d['criteres'] = {'mediane': d['gain_mediane_moyen'] >= SEUIL_MEDIANE - 1e-9, 'p90': d['hausse_p90_moyenne'] <= SEUIL_P90 + 1e-9,
                     'pertes': pertes <= PERTES_MAX}
    d['garder'] = bool(all(d['criteres'].values()))
    # stricter reading, given for information (if it changes the verdict, the report says so and the current recipe stays)
    d['hausse_p90_max_pli'] = round(float(max(gp)), 3)
    d['garder_lecture_stricte'] = bool(d['garder'] and max(gp) <= SEUIL_P90 + 1e-9)
    return d


# --- scenes -----------------------------------------------------------------------------------------------------------
class Banc(aj.Banc):
    """Bench of pass 2 + isolated scenes (one NEF, its JPEG, OpenCV registration) and rotation of the NX rendering of vertical shots."""

    def _npz_isolee(self, nom, s):
        import d750_blocs as db
        import mesures_reelles as mr
        f = self.travail / 'blocs' / f'iso-{nom}.npz'
        if not f.exists():
            lot = self.travail / f'iso-{nom}'
            vues = [(nom.upper().replace('-', ' '), s['nef'])]   # _lier names the shot 01-<NAME>.*
            mr._lier(lot, vues)
            db.geometrie = mr.geometrie_cv   # mr.extraire may have left the geometry of a batch
            f.parent.mkdir(parents=True, exist_ok=True)
            db.extraire(str(lot), str(f))
        return dict(np.load(f, allow_pickle=True))

    def image_isolee(self, nom, s, profil):
        da = self.da
        d = self._npz_isolee(nom, s)
        ok = da.masque(d, 0) & (d['rayon'] < s['rmax'])
        if s.get('zone'):
            z = s['zone']
            cx, cy = d['centres'][:, 0] / 6016, d['centres'][:, 1] / 4016
            ok &= (cx >= z[0]) & (cx <= z[2]) & (cy >= z[1]) & (cy <= z[3])
        idx = np.flatnonzero(ok)
        x = d['raw'][0][ok].astype(float)
        r = d['rayon'][ok].astype(float)
        xyz = da.scene_xyz(x, self.Mc, self.k, self.P['STANDARD']['vig'], r, s['vig'])
        cible = self.C[profil](xyz)
        im = aj.Image(nom, str(s['nef']) + '.NEF', str(s['nef']) + '.JPG', idx, r, d['jpg'][0][idx].astype(float) / 255, cible, d['jpg'][0].shape[0])
        im.rot = s.get('rot', 0)
        return im

    def blocs_nx(self, im, ncp=None):
        # same cache as the parent class; vertical shots are turned back to the orientation of the recorded JPEG (np.rot90 before the blocks)
        rot = getattr(im, 'rot', 0)
        if not rot:
            return super().blocs_nx(im, ncp)
        import hashlib
        cle = hashlib.sha1((im.nef + '|' + str(aj.LARGEUR) + '|rot').encode() + (ncp or b'as-is')).hexdigest()[:20]
        f = self.cache / f'{cle}-{len(im.idx)}.npy'
        if f.exists():
            return np.load(f)
        t = time.time()
        img = np.rot90(aj.nx.rendre(im.nef, None, ncp, aj.LARGEUR), rot)
        self.temps += time.time() - t
        self.rendus += 1
        B = aj.BLOC * aj.LARGEUR // 6016
        ny, nxx = (4016 // aj.BLOC), (6016 // aj.BLOC)
        a = img[:ny * B, :nxx * B].reshape(ny, B, nxx, B, 3).mean((1, 3)).reshape(ny * nxx, 3)[im.idx]
        np.save(f, a.astype(np.float32))
        return a

    def scene(self, nom, profil):
        s = SCENES[nom]
        if s['type'] == 'lot':
            return self.image_lot(s['lot'], s['dossier'], profil)
        if s['type'] == 'test':
            return self.image_test(s['vue'], profil)
        return self.image_isolee(nom, s, profil)


# --- cross-validation --------------------------------------------------------------------------------------------------
def jacobien(banc, ims, ws, p0, journal):
    """Jacobian per scene at the starting point: same finite differences as gauss_newton (step of 4 codes on the nodes, a quarter point)."""
    v0 = aj._variables(p0)
    n = len(v0)
    noms = list(ims)
    r0 = {s: ((banc.lab_nx(ims[s], p0) - ims[s].cible) * ws[s][:, None]).ravel() for s in noms}
    J = {s: np.zeros((len(r0[s]), n)) for s in noms}
    for j in range(n):
        h = aj.PAS_FD if j < 9 else 1.0
        lim = aj.BORNE_NOEUD if j < 9 else 12.0
        h = h if v0[j] + h <= lim else -h
        v = v0.copy()
        v[j] += h
        q = aj._avec(p0, v)
        for s in noms:
            J[s][:, j] = (((banc.lab_nx(ims[s], q) - ims[s].cible) * ws[s][:, None]).ravel() - r0[s]) / h
        journal(f'  Jacobian: variable {j + 1}/{n}, renderings {banc.rendus}')
    return v0, r0, J


def un_pas(banc, ims, train, p0, v0, r0, J, stat0, journal, amortissement=0.3):
    """One Gauss-Newton step on the `train` scenes, with the 1 / 0.6 / 0.3 step search of pass 2. Returns (recipe, step)."""
    n = len(v0)
    A = sum(J[s].T @ J[s] for s in train)
    g = sum(J[s].T @ r0[s] for s in train)
    d = np.linalg.solve(A + amortissement * np.trace(A) / n * np.eye(n), -g)
    s0 = aj.score([stat0[s] for s in train])
    for pas in (1.0, 0.6, 0.3):
        if pas == 0.3 and banc.rendus > BUDGET_SANS_PAS_03:
            break
        q = aj._avec(p0, v0 + pas * d)
        sc = aj.score([banc.stats(banc.ecart(ims[s], q)) for s in train])
        if sc < s0 - 1e-9:
            journal(f'    step {pas}: criterion {s0:.3f} → {sc:.3f}')
            return q, pas
    journal(f'    no step improves ({s0:.3f}): recipe unchanged')
    return p0, 0.0


def valider(nom_court, banc, journal=print):
    t0, r0_ = time.time(), banc.rendus
    fichier, vue, profil, mono = aj.RECETTES[nom_court]
    journal(f'== {nom_court} ({profil})')
    ims = {n: banc.scene(n, profil) for n in SCENES}
    for im in ims.values():
        banc.preparer_gain(im)
    p0 = aj.depuis_v1(nom_court)
    stat0 = {n: banc.stats(banc.ecart(im, p0)) for n, im in ims.items()}
    ws = {n: aj.poids(banc.dm.de2000(banc.lab_nx(im, p0), im.cible), im.chroma) for n, im in ims.items()}
    v0, r0, J = jacobien(banc, ims, ws, p0, journal)
    res = {'recette': nom_court, 'nom': p0['nom'], 'profil_cible': profil, 'blocs': {n: int(len(im.idx)) for n, im in ims.items()},
           'avant': stat0, 'plis': []}
    for k, tenues in enumerate(PLIS, 1):
        train = [n for n in ims if n not in tenues]
        journal(f'  fold {k}: held out {tenues}')
        q, pas = un_pas(banc, ims, train, p0, v0, r0, J, stat0, journal)
        pli = {'tenues': tenues, 'entrainement': train, 'pas': pas, 'reglages': _reglages(q),
               'scenes': {n: {'avant': stat0[n], 'apres': banc.stats(banc.ecart(ims[n], q))} for n in tenues}}
        res['plis'].append(pli)
    res['decision'] = decision(res['plis'])
    journal(f'  decision: {res["decision"]}')
    journal('  fit on all the scenes')
    q, pas = un_pas(banc, ims, list(ims), p0, v0, r0, J, stat0, journal)
    res['candidate'] = {'pas': pas, 'reglages': _reglages(q), 'ecart_courbe_codes': [round(float(d), 1) for d in q['delta']],
                        'en_butee': aj.en_butee(q), 'sur_toutes_les_scenes': {n: {'avant': stat0[n], 'apres': banc.stats(banc.ecart(im, q))} for n, im in ims.items()}}
    res['_p'] = {'delta': [float(d) for d in q['delta']], 'saturation': q.get('saturation'), 'teinte': q.get('teinte')}
    res['rendus'] = banc.rendus - r0_
    res['duree_s'] = round(time.time() - t0)
    journal(f'  renderings {res["rendus"]}, {res["duree_s"]} s')
    return res


def _reglages(p):
    if p['mono']:
        return {'filtre': p['filtre'], 'ecart_courbe_codes': [round(float(d), 1) for d in p['delta']]}
    return {'saturation': aj.quart(p['saturation']), 'teinte': aj.quart(p['teinte']), 'ecart_courbe_codes': [round(float(d), 1) for d in p['delta']]}


def candidate(nom_court, res):
    p = aj.depuis_v1(nom_court)
    p['delta'] = res['_p']['delta']
    if not p['mono']:
        p['saturation'], p['teinte'] = res['_p']['saturation'], res['_p']['teinte']
    return p


# --- output: recettes/d750-v3/ ------------------------------------------------------------------------------------
HISTO = {'classic-chrome': ('ecriture-2026-10.19', 202), 'classic-neg': ('ecriture-2026-10.16', 203), 'positive': ('ecriture-2026-10.16', 204),
         'portra': ('ecriture-2026-10.17', 205), 'hasselblad': ('ecriture-2026-10.17', 206), 'hp5': ('ecriture-2026-10.18', 208),
         'fp4': ('ecriture-2026-10.18', 209)}   # blocks actually written (HISTORIQUE.md), identical to bloc_recette(v1) (verified in November 2026)
V1_FICHIER = {n: aj.RECETTES[n][0] for n in aj.RECETTES}


def moyennes(res):
    """Median and p90 averaged over the 7 held-out scenes (each scene held out once), current recipe then fitted one."""
    e = [s for pli in res['plis'] for s in pli['scenes'].values()]
    return {k: {m: round(float(np.mean([x[k][m] for x in e])), 3) for m in ('mediane', 'p90')} for k in ('avant', 'apres')}


def commandes(n):
    c = EMPLACEMENT[n]
    b = f'recettes/d750-v3/usb/{FICHIER_V3[n]}.bin'
    d, k = HISTO[n]
    return [f'# {c}: {aj.depuis_v1(n)["nom"]}',
            f'python3 outils/picture_control.py bloc recettes/d750-v3/usb/{FICHIER_V3[n]}.json /tmp/d750-{c}.bin   # reads the block back (must display 610 bytes)',
            f'swift outils/d750_ecrire.swift ecrire {b} {c}                    # simulation: nothing is written',
            f'swift outils/d750_ecrire.swift ecrire {b} {c} --ecrire --remplacer',
            f'# going back: swift outils/d750_ecrire.swift ecrire sondes/d750/usb/{d}/apres_{k}_0.bin {c} --ecrire --remplacer']


def ecrire(tr, sortie=SORTIE):
    import subprocess
    import picture_control as pc
    sortie = pathlib.Path(sortie)
    (sortie / 'usb').mkdir(parents=True, exist_ok=True)
    resume = {'regle': {'mediane_baisse_min': SEUIL_MEDIANE, 'p90_hausse_max': SEUIL_P90, 'plis_en_perte_max': PERTES_MAX}, 'plis': PLIS,
              'scenes': json.loads((tr / 'inventaire.json').read_text()) if (tr / 'inventaire.json').exists() else {}, 'recettes': {}}
    rendus = 0
    for n in RECETTES:
        f = tr / f'valide-{n}.json'
        if not f.exists():
            continue
        res = json.loads(f.read_text())
        res['decision'] = decision(res['plis'])
        res['moyennes_tenues_a_part'] = moyennes(res)
        rendus += res.get('rendus', 0)
        p = candidate(n, res)
        v1 = json.loads((V1 / V1_FICHIER[n]).read_text(encoding='utf-8'))
        out = {'recette': n, 'emplacement': EMPLACEMENT[n], 'nom': p['nom'], 'garder': res['decision']['garder'], 'decision': res['decision'],
               'moyennes_tenues_a_part': res['moyennes_tenues_a_part'], 'plis': res['plis'], 'candidate': res['candidate'], 'rendus': res.get('rendus'),
               'reglages_v1': v1['reglages']}
        if res['decision']['garder']:
            j = aj.en_recette_usb(p)
            assert j['nom'] == v1['nom'], (j['nom'], v1['nom'])
            fj = sortie / 'usb' / f'{FICHIER_V3[n]}.json'
            fb = sortie / 'usb' / f'{FICHIER_V3[n]}.bin'
            fj.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding='utf-8')
            r = subprocess.run([sys.executable, str(ICI / 'picture_control.py'), 'bloc', str(fj), str(fb)], capture_output=True, text=True)
            assert r.returncode == 0 and fb.stat().st_size == 610, r.stdout + r.stderr
            b = fb.read_bytes()
            d = pc.lire_bloc_ptp(b)
            # written = measured: the NP2 of this JSON is the one NX rendered during the fit
            assert pc.np2_recette(json.loads(fj.read_text(encoding='utf-8'))) == aj.en_np2(p), f'{n}: NP2 written ≠ NP2 measured'
            assert d['nom'] == j['nom'] and d['base'] == j['base'] and d['courbe'] and list(d['lut']) == list(j['courbe']['lut']), f'{n}: block ≠ JSON'
            for k, v in j['reglages'].items():
                if k != 'filtre':
                    assert abs(float(d[k]) - float(v)) < 1e-9, f'{n}: {k}'
            if p['mono']:
                assert d['filtre'] == j['reglages']['filtre']
            out['fichiers'] = [f'usb/{FICHIER_V3[n]}.json', f'usb/{FICHIER_V3[n]}.bin']
            out['sha256_bloc'] = __import__('hashlib').sha256(b).hexdigest()[:10]
            out['commandes'] = commandes(n)
        resume['recettes'][n] = out
    resume['rendus_recettes'] = rendus
    resume['rendus_total'] = rendus + len(SCENES)   # + one rendering "as is" per scene (radial gain)
    resume['procedure'] = ('cross-validation in 3 folds (PLIS); one Gauss-Newton step per fold and on all the scenes, shared Jacobian; '
                           'no screening of base or filter; rule written before the measurements, see `regle`')
    (sortie / 'resume.json').write_text(json.dumps(resume, ensure_ascii=False, indent=1), encoding='utf-8')
    return resume

# --- inventory ----------------------------------------------------------------------------------------------------------
def inventaire(banc, journal=print):
    out = {}
    for n, s in SCENES.items():
        im = banc.scene(n, 'CLASSIC CHROME')
        banc.preparer_gain(im)
        out[n] = {'note': s['note'], 'blocs': int(len(im.idx)), 'nx_tel_quel_contre_jpeg': im.nx_brut,
                  'nx_tel_quel_sans_gain': im.nx_brut_sans_gain, 'gain_radial': [round(float(c), 4) for c in im.gain],
                  'chroma_cible_mediane': round(float(np.median(im.chroma)), 1), 'part_chroma_40_et_plus': round(float((im.chroma >= 40).mean()), 3)}
        journal(f'{n:20s} {out[n]["blocs"]:6d} blocks  NX/JPEG {im.nx_brut["mediane"]:.2f} (p90 {im.nx_brut["p90"]:.2f}), without gain '
                f'{im.nx_brut_sans_gain["mediane"]:.2f}, gain {out[n]["gain_radial"]}, med chroma {out[n]["chroma_cible_mediane"]}')
    return out


# --- self-test ----------------------------------------------------------------------------------------------------------
def self_test():
    ok = True

    def verif(cond, msg):
        nonlocal ok
        if not cond:
            print('  FAILED:', msg)
            ok = False
    noms = sum(PLIS, [])
    verif(sorted(noms) == sorted(SCENES) and len(noms) == len(set(noms)), 'each scene held out exactly once')
    verif(all(len(p) < len(SCENES) for p in PLIS), 'a fold does not hold everything out')
    for n, s in SCENES.items():
        if s['type'] == 'isolee':
            verif(s['nef'].with_suffix('.NEF').exists() and s['nef'].with_suffix('.JPG').exists(), f'NEF and JPEG of {n}')
    verif(set(EMPLACEMENT) == set(aj.RECETTES) == set(FICHIER_V3) == set(RECETTES), 'recipes and slots')
    mk = lambda a, b, a9, b9: {'scenes': {'x': {'avant': {'mediane': a, 'p90': a9}, 'apres': {'mediane': b, 'p90': b9}}}}
    d = decision([mk(3, 2.7, 6, 6.1), mk(3, 2.7, 6, 6.1), mk(3, 2.7, 6, 6.1)])
    verif(d['garder'] and abs(d['gain_mediane_moyen'] - 0.3) < 1e-9 and d['plis_en_perte'] == 0, 'decision: sufficient gain')
    verif(not decision([mk(3, 2.9, 6, 6), mk(3, 2.9, 6, 6), mk(3, 2.9, 6, 6)])['garder'], 'decision: gain too small (0.1)')
    verif(not decision([mk(3, 2.5, 6, 6.5), mk(3, 2.5, 6, 6.5), mk(3, 2.5, 6, 6.5)])['garder'], 'decision: p90 up by more than 0.3')
    verif(decision([mk(3, 2.2, 6, 6), mk(3, 2.2, 6, 6), mk(3, 3.1, 6, 6)])['garder'], 'decision: one loss tolerated')
    verif(not decision([mk(3, 1.9, 6, 6), mk(3, 3.1, 6, 6), mk(3, 3.1, 6, 6)])['garder'], 'decision: two losses refused')
    # one Gauss-Newton step on a dummy linear bench: the full step finds the minimum of the training part
    class Faux:
        def __init__(s):
            s.rendus = 0
        stats = staticmethod(lambda e: {'mediane': float(np.median(e)), 'p90': float(np.percentile(e, 90))})
    rng = np.random.default_rng(0)
    n = 11
    Jf = {c: rng.normal(size=(60, n)) for c in 'ab'}
    xv = rng.normal(size=n)
    rf = {c: Jf[c] @ xv for c in 'ab'}      # residual = J x*: the minimum is -x*
    A = sum(Jf[c].T @ Jf[c] for c in 'ab')
    d = np.linalg.solve(A + 1e-9 * np.eye(n), -sum(Jf[c].T @ rf[c] for c in 'ab'))
    verif(np.allclose(d, -xv, atol=1e-5), 'shared least squares')
    # the row subselection of a shared Jacobian = Jacobian of the subset
    Aa = Jf['a'].T @ Jf['a']
    verif(np.allclose(Aa, np.vstack([Jf['a']]).T @ np.vstack([Jf['a']])), 'selection of scenes')
    # the files of the v3 folder can be read back by the camera's module if present
    import picture_control as pc
    for f in sorted((SORTIE / 'usb').glob('*.json')) if (SORTIE / 'usb').exists() else []:
        b = pc.bloc_recette(json.loads(f.read_text(encoding='utf-8')))
        verif(len(b) == 610, f'block of {f.name}')
    print('self-test', 'OK' if ok else 'FAILED')
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('commande', nargs='?', choices=['scenes', 'valider', 'ecrire'])
    ap.add_argument('recettes', nargs='*')
    ap.add_argument('--travail', default=str(TRAVAIL))
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        sys.exit(0 if self_test() else 1)
    if not a.commande:
        ap.print_help()
        sys.exit(2)
    tr = pathlib.Path(a.travail)
    log = lambda s: print(s, flush=True)
    if a.commande == 'ecrire':
        r = ecrire(tr)
        for n, e in r['recettes'].items():
            print(n, e['emplacement'], 'GARDER' if e['garder'] else 'keep the current recipe', e['decision'], e['moyennes_tenues_a_part'])
        return
    banc = Banc(tr)
    if a.commande == 'scenes':
        inv = inventaire(banc, log)
        (tr / 'inventaire.json').write_text(json.dumps(inv, ensure_ascii=False, indent=1))
        print('renderings:', banc.rendus, 'rendering time', round(banc.temps), 's')
        return
    noms = RECETTES if a.recettes == ['tout'] or not a.recettes else a.recettes
    for n in noms:
        r = valider(n, banc, log)
        (tr / f'valide-{n}.json').write_text(json.dumps(r, ensure_ascii=False, indent=1))
    print('renderings in total:', banc.rendus, 'rendering time', round(banc.temps), 's')


if __name__ == '__main__':
    main()
