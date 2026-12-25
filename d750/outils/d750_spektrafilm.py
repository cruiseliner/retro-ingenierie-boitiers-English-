#!/usr/bin/env python3
"""3D table of a film simulated by spektrafilm (A. Volpato, github.com/andreavolpato/spektrafilm), to serve as a target.

spektrafilm is not in the repository (GPLv3 code, CC BY-SA 4.0 profiles, tables under their own license): it is installed
separately and the table produced stays outside the repository, designated by the environment variable D750_SPEKTRAFILM (folder).
Personal use; credit: "film modeling powered by spektrafilm".

  python3 d750_spektrafilm.py <film (e.g. kodak_kodachrome_64)> <output.npz> [--n 33] [--sans-couplers] [--ev 0]
                              [--papier <profile>] [--surex <EV>]

Input of the table: scene XYZ D65 (18% gray = 0.18) → linear ProPhoto RGB (Bradford) → log2(v / 0.18) brought
from [-12, +4] to [0, 1]. Output: CIELAB D65 of the reversal film viewed directly (scan of the film, `scan_film`),
spatial and random effects off (`lut_mode`), interlayer effects (DIR) active unless --sans-couplers.
ABSOLUTE rendering: the transmitted or reflected light relative to the viewing illuminant (D50), so the base without an image
is not white (L* 83 to 88). The table also keeps the white and black of the base (`blanc`, `noir`: image densities 0
and maximum, read by the same scan), for the RELATIVE rendering of `cible(…, relatif_=True)` (October 2026; the resetting of
gray to 118/255 that follows it for the X-T4 targets is done in xt4_cibles).
Negative (--papier, October 2026, for the X-T4 targets): spektrafilm does not invert a negative (`scan_film` renders the
orange negative as is); the only positive path is the print: enlarger (TH-KG3, neutral filters from the spektrafilm
database, 18% gray neutral on the print), paper, then reading of the print under its illuminant (D50). The paper
recommended by the film's profile is in `info.target_print` (Ektar: Portra Endura; Pro 400H: Crystal Archive II).
--surex: negative overexposed by N EV when shooting THEN printed normally (print exposure compensated, as at the
lab: `camera.exposure_compensation_ev` and `enlarger.print_exposure_compensation`). As spektrafilm's table mode forces
these two settings to zero, its cut-offs (spatial and random effects, image-dependent corrections) are then done
by hand. --ev, for its part, only shifts the input (slide over- or underexposed, viewed as is).
"""
import sys

import numpy as np

LOG_MIN, LOG_MAX = -12.0, 4.0
# Bradford (chromatic adaptation of the base's white to D65 white)
M_BRADFORD = np.array([[0.8951, 0.2664, -0.1614], [-0.7502, 1.7135, 0.0367], [0.0389, -0.0685, 1.0296]])


def encoder(xyz):
    import colour
    D65 = colour.CCS_ILLUMINANTS['CIE 1931 2 Degree Standard Observer']['D65']
    rgb = colour.XYZ_to_RGB(np.asarray(xyz, float), 'ProPhoto RGB', illuminant=D65, chromatic_adaptation_transform='Bradford')
    lg = np.log2(np.maximum(rgb, 0.18 * 2 ** LOG_MIN) / 0.18)
    return np.clip((lg - LOG_MIN) / (LOG_MAX - LOG_MIN), 0, 1)


def decoder(code):
    return 0.18 * 2.0 ** (np.asarray(code) * (LOG_MAX - LOG_MIN) + LOG_MIN)


def parametres(film, papier=None, couplers=True, surex=0.0):
    from spektrafilm import init_params
    p = init_params(film_profile=film, **({'print_profile': papier} if papier else {}))
    p.io.scan_film = papier is None
    p.io.input_color_space = 'ProPhoto RGB'
    p.io.input_cctf_decoding = False
    p.camera.auto_exposure = False
    p.film_render.dir_couplers.active = couplers
    p.film_render.grain.active = False
    if surex:
        # what lut_mode does (params_builder.digest_params), without resetting the exposure to zero
        p.debug.lut_mode = False
        p.debug.deactivate_spatial_effects = True
        p.debug.deactivate_stochastic_effects = True
        p.camera.exposure_compensation_ev = float(surex)
        p.enlarger.print_exposure_compensation = True
        p.enlarger.print_exposure = 1.0
        p.film_render.halation.boost_ev = 0.0
        p.scanner.white_correction = False
        p.scanner.black_correction = False
        p.scanner.unsharp_mask = (0.0, 0.0)
    else:
        p.debug.lut_mode = True
    return p


def support(p):
    """sRGB codes (absolute) of the base without an image (densities 0: white) and at maximum density (black), through the same
    scan as the table: film for a slide, paper for a print."""
    from spektrafilm.runtime.params_builder import digest_params
    from spektrafilm.runtime.process import Simulator
    s = Simulator(digest_params(p))
    pr = s._pipeline   # public injection point of the topology (process(…, inject=…)), not exposed by Simulator
    if p.io.scan_film:
        tap, dmax = 'cmy_film', np.nanmax(p.film.data.density_curves, axis=0)
    else:
        tap, dmax = 'cmy_print', np.nanmax(p.print.data.density_curves, axis=0)
    cmy = np.stack([np.zeros(3), dmax])[None]
    return np.asarray(pr.process(cmy, inject=tap)).reshape(2, 3)


def construire(film, n=33, couplers=True, ev=0.0, tuile=4, papier=None, surex=0.0):
    """papier: None = reversal film viewed directly; otherwise the profile of the printing paper (negative).
    surex: overexposure of the negative when shooting, compensated in printing (EV)."""
    from spektrafilm import simulate
    sys.path.insert(0, __file__.rsplit('/', 1)[0])
    import d750_modele as dm
    g = np.linspace(0, 1, n)
    B, G, R = np.meshgrid(g, g, g, indexing='ij')           # order [b][g][r] of fuji_lut.appliquer
    rgb = decoder(np.stack([R, G, B], -1).reshape(-1, 3)) * 2.0 ** ev   # lut_mode resets the compensation to 0: it is applied here
    m = len(rgb)
    w = int(np.ceil(np.sqrt(m)))
    img = np.full((w * tuile, w * tuile, 3), 0.18, np.float32)
    for i, c in enumerate(rgb):
        y, x = divmod(i, w)
        img[y * tuile:(y + 1) * tuile, x * tuile:(x + 1) * tuile] = c
    p = parametres(film, papier, couplers, surex)
    out = simulate(img, p)
    c = out[tuile // 2::tuile, tuile // 2::tuile].reshape(-1, 3)[:m]
    lab = dm.code_lab(np.clip(c, 0, 1)).reshape(n, n, n, 3)
    bn = dm.code_lab(np.clip(support(parametres(film, papier, couplers, surex)), 0, 1))
    return {'lab': lab.astype(np.float32), 'film': film, 'couplers': couplers, 'ev': ev, 'log_min': LOG_MIN, 'log_max': LOG_MAX,
            'papier': papier or '', 'surex': float(surex), 'blanc': bn[0].astype(np.float32), 'noir': bn[1].astype(np.float32)}


def relatif(lab, blanc):
    """Absolute Lab → Lab relative to the base's white: Bradford chromatic adaptation of the base's white (luminance
    included) to D65 white (Y = 1); the base's white comes out at L* 100, a* = b* = 0. The black is not reset
    (no black point compensation): it stays that of the base, lightened by the same factor."""
    sys.path.insert(0, __file__.rsplit('/', 1)[0])
    import d750_modele as dm
    xw = dm.lab_xyz(np.asarray(blanc, float))
    M = np.linalg.inv(M_BRADFORD) @ np.diag((M_BRADFORD @ dm.BLANC) / (M_BRADFORD @ xw)) @ M_BRADFORD
    return dm.xyz_lab(dm.lab_xyz(lab) @ M.T)


def cible(chemin, chroma=1.0, relatif_=False):
    """Function XYZ → Lab read in a table produced by `construire`; chroma: gain on a*, b* (choice of taste, after the
    conversion to relative); relatif_: base white → L* 100 (this needs a table that keeps `blanc`)."""
    import fuji_lut as fl
    d = np.load(chemin)
    lut = d['lab']
    if relatif_ and 'blanc' not in d:
        raise ValueError(f'{chemin}: table without the white of the base, to be rebuilt with d750_spektrafilm.py')
    blanc = d['blanc'] if relatif_ else None

    def f(xyz):
        L = fl.appliquer(lut, encoder(xyz))
        if blanc is not None:
            L = relatif(L, blanc)
        return np.stack([L[..., 0], chroma * L[..., 1], chroma * L[..., 2]], -1)
    return f


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__)
        sys.exit(2)
    r = construire(a[0], n=int(a[a.index('--n') + 1]) if '--n' in a else 33, couplers='--sans-couplers' not in a,
                   ev=float(a[a.index('--ev') + 1]) if '--ev' in a else 0.0,
                   papier=a[a.index('--papier') + 1] if '--papier' in a else None,
                   surex=float(a[a.index('--surex') + 1]) if '--surex' in a else 0.0)
    np.savez_compressed(a[1], **r)
    print('written', a[1], r['lab'].shape, 'white', np.round(r['blanc'], 1), 'black', np.round(r['noir'], 1))
