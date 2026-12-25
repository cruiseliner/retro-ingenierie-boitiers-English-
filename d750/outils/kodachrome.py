#!/usr/bin/env python3
"""Kodachrome 25, 64, 200: rendering of a scene reconstructed from the Kodak E-55 datasheet (December 1996), then
translated into targets for a Picture Control (neutral curve, saturation, hue drifts, cast of the neutrals).

Data: recherche/donnees-films/kodachrome-e55-1996.json (curves extracted from the vector PDF by
fiches_vectorielles.py). Status A responses: digitization of Giorgianni, Madden and Kriss, *Digital Color
Management* (Wiley, 2009), p. 335, published in agx-emulsion (A. Volpato, GPL-3.0, R&D repository,
agx_emulsion/data/densitometer/status_A/responsivity_{r,g,b}.csv); not copied here, folder as an argument:
  git clone --filter=blob:none --no-checkout https://github.com/andreavolpato/agx-emulsion
  git -C agx-emulsion show e418a25:agx_emulsion/data/densitometer/status_A/responsivity_r.csv > status_A/responsivity_r.csv (same for g, b)

Model (spectral, one layer = one dye, without interlayer effects):
1. exposure of each layer: reflectance × D55 daylight × spectral sensitivity of the layer (datasheet,
   curves at D = 1.0; zero outside the plot), relative to that of a neutral gray; 18% gray receives
   log H = log10(q·K/S) (ISO 2720 light meter calibration, q = 0.65, K = 12.5: hypothesis for the setting);
2. Status A characteristic curves (integral, neutral exposure) converted into dye amounts
   (analytical densities) by solving, for each log H, D_StatusA(Σ a_j · dye_j) = (R, G, B);
3. each layer follows its analytical curve according to its own exposure; spectral density = Σ a_j · dye_j;
4. viewed on a 5,000 K light box (D50), white = film at minimum density (like a scan balanced on the
   film's white), Bradford adaptation to D65; comparison in CIELAB D65 with the scene seen under D55 adapted to D65.

  kodachrome.py <status_A/> [--film kodachrome_64|tous] [--json output.json]
  kodachrome.py <status_A/> --self-test
"""
import argparse
import json
import pathlib
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent.parent
DONNEES = ICI / 'recherche' / 'donnees-films' / 'kodachrome-e55-1996.json'
L = np.arange(400, 701, 5).astype(float)  # common spectral grid
ISO = {'kodachrome_25': 25, 'kodachrome_64': 64, 'kodachrome_200': 200}
Q, K = 0.65, 12.5


def charger(film, statusA):
    import colour
    d = json.loads(DONNEES.read_text(encoding='utf-8'))[film]
    cc = d['courbes_caracteristiques']
    ss = d['sensibilites_spectrales']
    dd = d['densites_colorants']
    log_h = np.arange(-3.2, 1.21, 0.01)
    courbes = np.stack([np.interp(log_h, *np.array(cc[c]).T) for c in 'RGB'], 1)  # held at the ends
    sens = np.stack([10 ** np.interp(L, *np.array(ss[k]).T, left=-np.inf, right=-np.inf)
                     for k in ('couche_cyan_rouge', 'couche_magenta_vert', 'couche_jaune_bleu')], 1)
    colorants = np.stack([np.interp(L, *np.array(dd[k]).T) for k in ('cyan', 'magenta', 'jaune')], 1)
    neutre = np.interp(L, *np.array(dd['neutre_visuel']).T)
    rep = []
    for c in 'rgb':
        a = np.loadtxt(pathlib.Path(statusA) / f'responsivity_{c}.csv', delimiter=',')
        a = a[np.argsort(a[:, 0])]
        rep.append(np.interp(L, a[:, 0], a[:, 1], left=0, right=0))
    D55 = colour.SDS_ILLUMINANTS['D55'].copy().align(colour.SpectralShape(400, 700, 5)).values
    D50 = colour.SDS_ILLUMINANTS['D50'].copy().align(colour.SpectralShape(400, 700, 5)).values
    cmf = colour.MSDS_CMFS['CIE 1931 2 Degree Standard Observer'].copy().align(colour.SpectralShape(400, 700, 5)).values
    return {'log_h': log_h, 'courbes': courbes, 'sens': sens, 'colorants': colorants, 'neutre': neutre,
            'statusA': np.stack(rep, 1), 'D55': D55, 'D50': D50, 'cmf': cmf, 'iso': ISO[film]}


def status_a(m, dens):
    """Status A densities (R, G, B) of spectral densities (..., n_lambda)."""
    T = 10 ** -np.asarray(dens)
    R = m['statusA']
    return -np.log10((T @ R) / R.sum(0))


def analytiques(m):
    """Dye amounts (C, M, Y) along the neutral scale, for each log H of the datasheet."""
    from scipy.optimize import least_squares
    C = m['colorants']
    a = np.zeros((len(m['log_h']), 3))
    x0 = m['courbes'][0] * 0.8
    for i, cible in enumerate(m['courbes']):
        r = least_squares(lambda x: status_a(m, C @ x) - cible, x0, bounds=(0, 10), xtol=1e-10, ftol=1e-10)
        a[i] = x0 = r.x
    return a


def exposition_relative(m, R):
    """log10 of the exposure of each layer (C, M, Y) relative to 18% gray, under D55."""
    E = m['D55']
    return np.log10(((R * E) @ m['sens']) / ((0.18 * E) @ m['sens']))


def rendu(m, a_courbes, R, decalage_il=0.0, visee='D50'):
    """XYZ (D65, Y of the film's white = 1) of the transparencies of reflectances R (n, n_lambda), viewed under `visee`
    (D50: the datasheet's 5,000 K light box; P3200: 3,200 K blackbody, halogen projector)."""
    import colour
    S = m['D50'] if visee == 'D50' else colour.sd_blackbody(3200, colour.SpectralShape(400, 700, 5)).values
    log_gris = np.log10(Q * K / m['iso']) + decalage_il * np.log10(2)
    lh = log_gris + exposition_relative(m, R)
    a = np.stack([np.interp(lh[:, j], m['log_h'], a_courbes[:, j]) for j in range(3)], 1)
    dens = a @ m['colorants'].T
    T = 10 ** -dens
    xyz = (T * S) @ m['cmf']
    a_min = a_courbes[np.argmax(m['log_h'])]
    blanc = (10 ** -(a_min @ m['colorants'].T) * S) @ m['cmf']
    xyz, blanc = xyz / blanc[1], blanc / blanc[1]
    D65 = colour.xy_to_XYZ(colour.CCS_ILLUMINANTS['CIE 1931 2 Degree Standard Observer']['D65'])
    return colour.adaptation.chromatic_adaptation_VonKries(xyz, blanc, D65, 'Bradford'), a


def scene(m, R):
    import colour
    xyz = (R * m['D55']) @ m['cmf']
    blanc = m['D55'] @ m['cmf']
    xyz, blanc = xyz / blanc[1], blanc / blanc[1]
    D65 = colour.xy_to_XYZ(colour.CCS_ILLUMINANTS['CIE 1931 2 Degree Standard Observer']['D65'])
    return colour.adaptation.chromatic_adaptation_VonKries(xyz, blanc, D65, 'Bradford')


def lab(xyz):
    import colour
    return colour.XYZ_to_Lab(xyz, colour.CCS_ILLUMINANTS['CIE 1931 2 Degree Standard Observer']['D65'])


def srgb8(xyz):
    import colour
    rgb = colour.XYZ_to_RGB(xyz, 'sRGB', apply_cctf_encoding=True)
    return np.clip(rgb, 0, 1) * 255


def reflectances_test(n=600, graine=0):
    """ColorChecker (Ohta, 24) then random smooth spectra, like films_nb.reflectances (same seed)."""
    import colour
    forme = colour.SpectralShape(400, 700, 5)
    cc = colour.SDS_COLOURCHECKERS['ColorChecker N Ohta']
    noms = list(cc.keys())
    R = [sd.copy().align(forme).values for sd in cc.values()]
    rng = np.random.default_rng(graine)
    for _ in range(n):
        r = np.full(len(L), rng.uniform(0.02, 0.3))
        for _ in range(rng.integers(1, 4)):
            r += rng.uniform(0.1, 0.8) * np.exp(-0.5 * ((L - rng.uniform(380, 740)) / rng.uniform(15, 90)) ** 2)
        R.append(np.clip(r, 0.01, 0.98))
    return np.array(R), noms


SECTEURS = [('red', 0, 45), ('orange, skin', 45, 75), ('yellow', 75, 105), ('yellow-green', 105, 135),
            ('green', 135, 165), ('cyan-green', 165, 200), ('cyan', 200, 235), ('blue', 235, 290),
            ('violet', 290, 330), ('magenta', 330, 360)]


def analyser(statusA, film='kodachrome_64'):
    m = charger(film, statusA)
    a = analytiques(m)
    res = {'film': film, 'iso': m['iso'], 'log_h_gris_18': round(float(np.log10(Q * K / m['iso'])), 3)}

    # check of the dye model: Status A of the reconstructed scale against the datasheet, and sum of the
    # normalized dyes against the datasheet's "visual neutral"
    err = np.abs(status_a(m, a @ m['colorants'].T) - m['courbes'])
    res['controle'] = {'ecart_statusA_max': round(float(err.max()), 4),
                       'somme_colorants_contre_neutre_visuel_ecart_max': round(float(np.abs(m['colorants'].sum(1) - m['neutre']).max()), 3)}

    # 1. gray scale: from -7 to +4 EV around 18% gray
    il = np.arange(-7, 4.01, 1 / 3)
    gris = np.repeat((0.18 * 2.0 ** il)[:, None], len(L), 1)
    for visee in ('D50', 'P3200'):
        xyz_g, _ = rendu(m, a, gris, visee=visee)
        lab_g, s8 = lab(xyz_g), srgb8(xyz_g)
        res[f'echelle_de_gris_{visee}'] = [
            {'IL': round(float(e), 2), 'L': round(float(p[0]), 1), 'a': round(float(p[1]), 1), 'b': round(float(p[2]), 1),
             'srgb8': [round(float(v), 1) for v in q], 'densite_visuelle_sur_dmin': round(float(-np.log10(max(x[1], 1e-9))), 3)}
            for e, p, q, x in zip(il, lab_g, s8, xyz_g)]
    # fine scale for the neutral curve (film Y as a function of the scene's exposure)
    il_f = np.arange(-9, 5.001, 0.05)
    xyz_gf, _ = rendu(m, a, np.repeat((0.18 * 2.0 ** il_f)[:, None], len(L), 1))
    res['courbe_neutre'] = {'IL': il_f.round(2).tolist(), 'Y_film_sur_blanc': xyz_gf[:, 1].round(6).tolist()}
    res['cible_tonale'] = cible_tonale(il_f, xyz_gf[:, 1])

    # 2. colors: chart and 600 smooth spectra
    R, noms = reflectances_test()
    expo = 0.18 / R[noms.index('neutral 5 (.70 D)')].mean()  # the chart's gray brought to 18%
    Rt = np.clip(R * expo, 0, 1)
    xyz_s = scene(m, Rt)
    ls = lab(xyz_s)
    # "same tonality" reference: chromaticity of the scene, luminance passed through the film's neutral curve
    Yref = np.interp(np.log2(np.maximum(xyz_s[:, 1], 1e-6) / 0.18), il_f, xyz_gf[:, 1])
    lt = lab(xyz_s * (Yref / np.maximum(xyz_s[:, 1], 1e-6))[:, None])
    for visee in ('D50', 'P3200'):
        for de_il in (0.0, -1 / 3, 1 / 3):
            xyz_f, _ = rendu(m, a, Rt, de_il, visee)
            lf = lab(xyz_f)
            cle = visee + ('' if de_il == 0 else f'_{de_il:+.2f}IL')
            res[f'comparaison_{cle}'] = {'contre_scene': _comparer(ls, lf, noms), 'contre_scene_meme_tonalite': _comparer(lt, lf, noms)}
    lf = lab(rendu(m, a, Rt)[0])

    # 3. what a global setting can carry, starting from the same-tonality reference (the Picture Control already has
    #    its curve): a uniform chroma factor and hue rotation; the remaining difference is noted
    ct, ht = np.hypot(lt[:, 1], lt[:, 2]), np.degrees(np.arctan2(lt[:, 2], lt[:, 1]))
    def modele(k, rot):
        h = np.radians(ht + rot)
        return np.stack([lt[:, 0], k * ct * np.cos(h), k * ct * np.sin(h)], 1)
    from scipy.optimize import minimize
    r = minimize(lambda p: np.median(_de(modele(*p), lf)), [1.1, 0.0], method='Nelder-Mead')
    k_opt, rot_opt = r.x
    res['reglage_global'] = {'chroma_x': round(float(k_opt), 2), 'rotation_teinte_deg': round(float(rot_opt), 1),
                             'dE2000_courbe_seule': _stats(_de(modele(1.0, 0.0), lf)),
                             'dE2000_courbe_saturation_teinte': _stats(_de(modele(k_opt, rot_opt), lf))}
    return res


def cible_tonale(il_f, Y):
    """Neutral curve as encoded sRGB output (luminance alone, film white = 255). Two settings: light meter (18% gray
    exposed at q·K/S, the dense rendering of the slide) and 18% gray brought to 118/255 (shifted exposure).
    Table of 257 values: encoded sRGB input of the scene (white 1.0 = 18% gray + 2.47 EV), if the camera rendered the
    scene in pure sRGB before the curve (hypothesis, to be replaced by the D750's measured base curve)."""
    oetf = lambda y: np.where(y <= 0.0031308, 12.92 * y, 1.055 * np.clip(y, 0, None) ** (1 / 2.4) - 0.055)
    eotf = lambda v: np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    lY = np.log2(np.maximum(Y, 1e-9))
    il_118 = float(np.interp(np.log2(eotf(118 / 255)), lY, il_f))  # EV of the scene that comes out at 118 with the light meter setting
    x = np.linspace(0, 1, 257)
    il_x = np.log2(np.maximum(eotf(x), 1e-9) / 0.18)
    out = {'surexposition_IL_pour_gris_118': round(il_118, 2)}
    for cle, dec in (('calage_posemetre', 0.0), ('gris_118', il_118)):
        f = lambda e: oetf(np.interp(e + dec, il_f, Y))
        out[cle] = {'par_IL': [[round(float(e), 2), round(float(f(e)) * 255, 1)] for e in np.arange(-7, 4.01, 1 / 3)],
                    'table_257_entree_srgb_codee': f(il_x).round(4).tolist()}
    return out


def _comparer(ref, lf, noms):
    """Film - reference differences: chart (24 patches), then hue sectors (600 spectra + chart, chroma > 10)."""
    cr, cf = np.hypot(ref[:, 1], ref[:, 2]), np.hypot(lf[:, 1], lf[:, 2])
    hr, hf = np.degrees(np.arctan2(ref[:, 2], ref[:, 1])) % 360, np.degrees(np.arctan2(lf[:, 2], lf[:, 1])) % 360
    dh = (hf - hr + 180) % 360 - 180
    out = {'mire': [{'patch': n, 'ref_Lab': [round(float(v), 1) for v in s], 'kodachrome_Lab': [round(float(v), 1) for v in f],
                     'dL': round(float(f[0] - s[0]), 1), 'chroma_x': round(float(c1 / c0), 2) if c0 > 5 else None,
                     'teinte_deg': round(float(h), 1) if c0 > 5 else None, 'dE2000': round(float(e), 1)}
                    for n, s, f, c0, c1, h, e in zip(noms, ref[:24], lf[:24], cr[:24], cf[:24], dh[:24], _de(ref[:24], lf[:24]))]}
    ok = cr > 10
    out['secteurs'] = []
    for nom, h0, h1 in SECTEURS:
        k = ok & (hr >= h0) & (hr < h1)
        if k.sum() >= 3:
            out['secteurs'].append({'secteur': nom, 'teinte_ref': [h0, h1], 'n': int(k.sum()),
                                    'decalage_teinte_median': round(float(np.median(dh[k])), 1),
                                    'chroma_x_median': round(float(np.median(cf[k] / cr[k])), 2),
                                    'dL_median': round(float(np.median(lf[k, 0] - ref[k, 0])), 1)})
    out['global'] = {'chroma_x_median': round(float(np.median(cf[ok] / cr[ok])), 2),
                     'decalage_teinte_median_abs': round(float(np.median(np.abs(dh[ok]))), 1),
                     'dE2000': _stats(_de(ref, lf))}
    return out


def _de(a, b):
    import colour
    return colour.delta_E(a, b, method='CIE 2000')


def _stats(e):
    return {'mediane': round(float(np.median(e)), 1), 'centile_90': round(float(np.percentile(e, 90)), 1)}


def self_test(statusA):
    m = charger('kodachrome_64', statusA)
    assert m['sens'].shape == (len(L), 3) and np.isfinite(m['courbes']).all()
    a = analytiques(m)
    assert np.abs(status_a(m, a @ m['colorants'].T) - m['courbes']).max() < 0.01
    xyz, _ = rendu(m, a, np.full((1, len(L)), 0.18))
    assert 30 < lab(xyz)[0, 0] < 70
    print('self-test OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('statusA')
    ap.add_argument('--film', default='kodachrome_64', choices=list(ISO) + ['tous'])
    ap.add_argument('--json')
    ap.add_argument('--self-test', action='store_true')
    o = ap.parse_args()
    if o.self_test:
        return self_test(o.statusA)
    if o.film == 'tous':
        res = {f: analyser(o.statusA, f) for f in ISO}
        if o.json:
            pathlib.Path(o.json).write_text(json.dumps(res, ensure_ascii=False), encoding='utf-8')
        for f, r in res.items():
            print(f, r['cible_tonale']['surexposition_IL_pour_gris_118'], r['reglage_global'])
        return
    res = analyser(o.statusA, o.film)
    if o.json:
        pathlib.Path(o.json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    for g in res['echelle_de_gris_D50'][::3]:
        print(g)
    for cle, v in res.items():
        if cle.startswith('comparaison_'):
            for ref in ('contre_scene', 'contre_scene_meme_tonalite'):
                print(cle, ref, v[ref]['global'])
                for sct in v[ref]['secteurs']:
                    print('   ', sct)
    print(res['reglage_global'], res['controle'])


if __name__ == '__main__':
    sys.exit(main())
