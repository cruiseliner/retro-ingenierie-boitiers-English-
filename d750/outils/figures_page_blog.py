#!/usr/bin/env python3
"""Images for the blog page: the library only, never the face or the crankset.

Three images per look, with the same framing: the starting image (the camera's BASE STANDARD JPEG), the target computed from the
NEF of that same shot, and the camera JPEG with the loaded Picture Control. The camera corrects the distortion of the JPEG, not
of the NEF: the target is resampled onto the framing of the JPEG (similarity + radial distortion, SIFT common points, or
geometry of batch 4 from modele.json for session 4), vignetting corrected like the 28 mm model. 1,200 px wide,
rendered at 2,400 then reduced. The distortion model only holds in the center (report §1.2): the rest is registered with a dense
optical flow (DIS) onto the starting JPEG, checked in the center and at the four corners. A camera JPEG shifted by more than 2 px (at 1,200 px) from the starting image is refused.

  figures_page_blog.py <status_A/> [--seance <bibliotheque/ folder>] [--x0 0.30 | --boite x0,y0,x1,y1] [--largeur 1200] [--sortie <folder>]

--x0: keep only the right part of the image, from this fraction of the width (batch no. 2: a chair occupies
the left quarter), same crop for the three images. --boite: any crop, in fractions of the JPEG as
recorded (without rotation). --largeur: output width before rotation. The images come out rotated according to
the EXIF orientation of the starting image (portrait shot: window series).

--seance: folder of a `d750_lot_v2.sh` batch taken on the library (<folder>/<K>/rangees/NN-NAME.{NEF,JPG}, v2 or biblio batch): starting image, targets and
camera JPEGs in one go. Without --seance: session 4 of October 2026, starting image and targets only. Default output:
recherche/figures/page-blog/. Targets as in d750_cibles and mesures_reelles.contexte; KODACHROME VIF requires
D750_SPEKTRAFILM, PORTRA ESPRIT D750_LOOKS.
"""
import json
import pathlib
import subprocess
import sys

import numpy as np

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import mesures_reelles as mr  # noqa: E402  (sets D750_LOOKS by default)
import d750_analyse as da  # noqa: E402
import d750_blocs as db  # noqa: E402
import d750_modele as dm  # noqa: E402

SEANCE4 = mr.RACINE / 'images' / 'd750' / '2026-10-seance-bibliotheque' / 'rangees'
SORTIE = mr.FIG / 'page-blog'
LARGEUR = 1200
# file → (target key of the loaded recipe, name of the Picture Control in the camera)
LOOKS = {'tri-x': ('TRI-X', 'TRI-X'), 'classic-chrome': ('CLASSIC CHROME', 'CLASSIC_CHROME'),
         'hasselblad': ('HASSELBLAD', 'HASSELBLAD'), 'kodachrome': ('KODACHROME VIF', 'KODACHROME'),
         'portra-400': ('PORTRA ESPRIT', 'PORTRA_400'), 'classic-neg': ('CLASSIC NEG', 'CLASSIC_NEG'),
         'positive': ('POSITIVE', 'POSITIVE'), 'hp5': ('HP5', 'HP5+'), 'fp4': ('FP4', 'FP4+')}


def _exif(f):
    d = json.loads(subprocess.run(['exiftool', '-j', '-n', '-FocalLength', '-FNumber', str(f)], capture_output=True, text=True).stdout)[0]
    return d.get('FocalLength'), d.get('FNumber')


def _tourner(f):
    """Display rotation from the EXIF orientation (6: 90° clockwise, 8: 90° counterclockwise, 3: 180°)."""
    from PIL import Image
    o = json.loads(subprocess.run(['exiftool', '-j', '-n', '-Orientation', str(f)], capture_output=True, text=True).stdout)[0].get('Orientation', 1)
    t = {3: Image.ROTATE_180, 6: Image.ROTATE_270, 8: Image.ROTATE_90}.get(o)
    return (lambda im: im.transpose(t)) if t else (lambda im: im)


def _gris(im):
    return np.asarray(im.convert('L'), np.float32) / 255


def decalage(a, b):
    """Shift (px) between two images of the same size, by phase correlation on the edges (color and B&W comparable)."""
    import cv2
    ga, gb = (cv2.Laplacian(cv2.GaussianBlur(_gris(x), (0, 0), 1.5), cv2.CV_32F) for x in (a, b))
    (dx, dy), _ = cv2.phaseCorrelate(ga, gb)
    return float(np.hypot(dx, dy))


def flot_dense(depart, rendu):
    """Flow from the starting image to the rendering (px of the grid), on the edges (Laplacian), equalized: color and tonality matter little."""
    import cv2
    a, b = ((cv2.createCLAHE(3, (8, 8)).apply((_gris(x) * 255).astype(np.uint8))) for x in (depart, rendu))
    return cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(a, b, None)


def recaler(img, flot):
    import cv2
    H, W = flot.shape[:2]
    gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    return cv2.remap(img, gx + flot[..., 0], gy + flot[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def decalages(a, b, c=160, marge=110):
    """Shift (px) in the center and at the four corners, by phase correlation on windows of c px."""
    import cv2
    ga, gb = (cv2.Laplacian(cv2.GaussianBlur(_gris(x), (0, 0), 1.5), cv2.CV_32F) for x in (a, b))
    H, W = ga.shape
    out = []
    for y, x in ((H // 2, W // 2), (marge, marge), (marge, W - marge), (H - marge, marge), (H - marge, W - marge)):
        s = slice(y - c // 2, y + c // 2), slice(x - c // 2, x + c // 2)
        (dx, dy), _ = cv2.phaseCorrelate(np.ascontiguousarray(ga[s]), np.ascontiguousarray(gb[s]))
        out.append(float(np.hypot(dx, dy)))
    return out


def main(status_a, seance=None, sortie=SORTIE, x0=0.0, boite=None, largeur=LARGEUR):
    from PIL import Image
    from scipy.ndimage import map_coordinates
    import d750_cibles as dc
    m, P, tab, Mc, k, st, C = mr.contexte(status_a)
    C.update({c: f for c, f in dc.toutes(str(status_a)).items() if c not in C})
    sortie.mkdir(parents=True, exist_ok=True)
    src = (next((pathlib.Path(seance) / '5600' / 'rangees').glob('*-BASE_STANDARD.NEF')).with_suffix('') if seance
           else SEANCE4 / '01-BASE_STANDARD')
    jpg = Image.open(f'{src}.JPG').convert('RGB')
    W, H = jpg.size
    boite = tuple(round(f * s) for f, s in zip(boite, (W, H, W, H))) if boite else (round(x0 * W), 0, W, H)
    c0, r0 = boite[:2]
    LARGEUR = largeur
    h = round(LARGEUR * (boite[3] - r0) / (boite[2] - c0))
    tourner = _tourner(f'{src}.JPG')
    depart = jpg.crop(boite).resize((LARGEUR, h), Image.LANCZOS)
    tourner(depart).save(sortie / 'depart-standard.jpg', quality=90)
    nef, wb, _ = db.nef_demi(f'{src}.NEF')
    cj = np.array([W, H]) / 2
    proj = mr._proj(cj, np.hypot(*cj))
    if seance:
        p, _, info = mr.geometrie_cv(nef, np.asarray(jpg, np.float32))
        print('geometry:', info)
    else:
        p = np.array(m['lots']['lot4']['geometrie'])
    # rendering grid (2 × 1,200 px) in coordinates of the full-format JPEG → coordinates of the half-resolution NEF
    n = 2 * LARGEUR
    ys, xs = np.mgrid[0:2 * h, 0:n].astype(np.float64)
    q = np.c_[c0 + (xs.ravel() + .5) * (boite[2] - c0) / n, r0 + (ys.ravel() + .5) * (boite[3] - r0) / (2 * h)]
    xy = proj(p, q)
    x = np.stack([map_coordinates(nef[..., c], [xy[:, 1], xy[:, 0]], order=1, mode='nearest') for c in range(3)], -1) * wb
    focale, ouverture = _exif(f'{src}.NEF')
    if focale and abs(focale - 28) < 1:   # vignetting measured at 28 mm only (f/1.8 and f/5.6)
        r = np.hypot(*((q - cj) / np.hypot(*cj)).T)
        x = x * dm.vignetage(m['bases']['STANDARD']['parametres']['vig']['f18' if ouverture < 4 else 'f56'], r)[:, None]
    xyz = k * da.cam_xyz(x, Mc)
    # fine registration: optical flow from the starting image to a rendering of the scene (Hasselblad, close to Standard in tonality)
    ref = Image.fromarray((np.clip(dm.lab_code(C['HASSELBLAD'](xyz)).reshape(2 * h, n, 3), 0, 1) * 255 + .5).astype(np.uint8))
    flot = flot_dense(jpg.crop(boite).resize((n, 2 * h), Image.LANCZOS), ref)
    for f, (cle, _) in LOOKS.items():
        if cle not in C:
            print(f'{f}: target {cle} missing (environment variable?)')
            continue
        code = dm.lab_code(C[cle](xyz)).reshape(2 * h, n, 3)
        im = Image.fromarray(recaler((np.clip(code, 0, 1) * 255 + .5).astype(np.uint8), flot)).resize((LARGEUR, h), Image.LANCZOS)
        tourner(im).save(sortie / f'cible-{f}.jpg', quality=90)
        print(f'cible-{f}.jpg (shift in the center and at the corners: {", ".join(f"{d:.1f}" for d in decalages(depart, im))} px)')
    if seance:
        boitier(seance, depart, sortie, boite, tourner)


def boitier(seance, depart, sortie, boite=None, tourner=lambda im: im):
    """Camera JPEG of the library series, refused if its framing departs from that of the starting image."""
    from PIL import Image
    trouves = {f.stem.split('-', 1)[1]: f for f in pathlib.Path(seance).glob('*/rangees/*.JPG')}
    for f, (_, nom) in LOOKS.items():
        if nom == 'TRI-X' and 'TRI-X_V2' in trouves:   # v2 batch: "TRI-X" is the old one there, the loaded one is called "TRI-X V2"
            nom = 'TRI-X_V2'
        if nom not in trouves:
            print(f'boitier-{f}.jpg: shot {nom} missing from the series')
            continue
        im = Image.open(trouves[nom]).convert('RGB')
        im = (im.crop(boite) if boite else im).resize(depart.size, Image.LANCZOS)
        d = decalage(depart, im)
        if d > 2:
            print(f'boitier-{f}.jpg REFUSED: framing shifted by {d:.1f} px from the starting image ({trouves[nom]})')
            continue
        tourner(im).save(sortie / f'boitier-{f}.jpg', quality=90)
        print(f'boitier-{f}.jpg ← {trouves[nom].name} (shift {d:.1f} px)')


if __name__ == '__main__':
    a = sys.argv[1:]
    opt = {a[i]: a[i + 1] for i in range(len(a) - 1) if a[i].startswith('--')}
    pos = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or not a[i - 1].startswith('--'))]
    if len(pos) != 1:
        sys.exit(__doc__)
    main(pathlib.Path(pos[0]), opt.get('--seance'), pathlib.Path(opt.get('--sortie', SORTIE)), float(opt.get('--x0', 0)),
         [float(v) for v in opt['--boite'].split(',')] if '--boite' in opt else None, int(opt.get('--largeur', LARGEUR)))
