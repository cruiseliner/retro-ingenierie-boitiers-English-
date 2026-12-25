#!/usr/bin/env python3
"""Develop a NEF with NX Studio's engine, without an interface, and compare it with the camera JPEG.

Method taken from gerard662/nikon-picture-control-matcher (MIT, Copyright (c) 2026 Gerry Needham; `np3lib.py`,
functions `render` and `nksc`): NX Studio's SaveProcess binary, launched with `TCJ <task.hyd>`, develops a NEF into a
16-bit sRGB TIFF in 2 to 3 s. A Picture Control to be tried goes through a `.nksc` sidecar file (XMP, Picture Control
in base64 in `nine:NineEdits`, filter `nikon::PictureControl`). Not an official Nikon function: an update
of NX Studio may break it (installed in November 2026, version 1.11.0, cask `nx-studio`).

Observed in November 2026 on the D750 (recherche/veille-picture-control-2026-11.md §4): without a sidecar file,
SaveProcess uses the settings recorded in the NEF, but not the camera's vignette control. The comparison
therefore removes a radial gain (1 + a r² + b r⁴, fitted in linear light on the image) before measuring.

Vignetting (found in November 2026, rd-nikon-2026-11-formats-nx.md §3): the `nikon::Vignette` filter of the sidecar file
takes an explicit parameter `<integer name="intensity">`; without the filter the engine applies 50. The setting that matches the
D750's JPEG depends on the aperture (AF-S 28 mm f/1.8G, control "Normal"): f/1.8 → 10 (radial profile flat to within 1%), f/5.6 to f/9 → 300
(corners within ±2%, dip of 4% at mid-radius). Lens without a CPU, control "Off": pass nothing (the default is already right).
`rendre(..., vignetage=10)`, `--vignetage 10`.

  nx_rendu.py rendre <NEF> <output.tif> [--pc <.NP3/.NCP/.NP2 file>] [--largeur 6016] [--vignetage N]
  nx_rendu.py comparer <NEF> <camera JPEG> [--pc …] [--vignetage N]   ΔE2000 on 32 px blocks, vignetting removed
  nx_rendu.py lot <rangees/ folder: NN-NAME.NEF + .JPG> [--pc …] [--vignetage N] [--json output.json]   one line per shot
  nx_rendu.py --self-test        generation of the .nksc and .hyd without NX, then a control rendering if NX is installed
"""
import argparse
import base64
import glob
import json
import os
import subprocess
import sys
import tempfile
import warnings
from xml.sax.saxutils import escape

import numpy as np

warnings.filterwarnings('ignore')
import cv2  # noqa: E402
import colour  # noqa: E402

SAVEPROCESS = '/Applications/Nikon Software/NX Studio/NX Studio.app/Contents/MacOS/SaveProcess'
TRAVAIL = os.environ.get('NX_TRAVAIL', tempfile.gettempdir())   # working folder, outside any synchronized folder


# Settings of the sidecar's Picture Control filter, by default those of gerard662 (NP3, PictureControl=16).
PC_DEFAUT = dict(SelectedPictureControl=0, AutoContrast=255, AutoSaturation=255, SelectedPictureControlVersion2=0,
                 SavedPicConProcess=0, PictureControl=16)
VIGNETAGE_DEFAUT = 50   # value applied by the engine when the sidecar has no nikon::Vignette filter (measured in November 2026)


def options_pc(pc, options=None):
    """Settings of the Picture Control filter for `pc`. An NP2 (version "02xx", the D750's: the NEF carries
    PictureControlVersion 0200) is imposed with SavedPicConProcess=1: NX Studio then renders the NP2 bit for bit like the NEF that
    carries the same settings (0 difference on 8 shots of the library session, November 2026); with 0 it departs by 1 to 1.8
    codes. NCP and NP3 keep PC_DEFAUT (previous behavior): pass `pc_options={'SavedPicConProcess': 1}` for tests."""
    o = dict(PC_DEFAUT)
    if pc is not None and pc[:4] == b'NCP\0' and pc[12:14] == b'02':
        o['SavedPicConProcess'] = 1
    o.update(options or {})
    return o


def filtre_pc(pc, options=None):
    """`nikon::PictureControl` filter (XML) that imposes the Picture Control `pc` (.NP3, .NCP or .NP2 bytes)."""
    o = options_pc(pc, options)
    s = base64.b64encode(pc).decode()
    lignes = [s[i:i + 60] for i in range(0, len(s), 60)]
    blob = '\n'.join(lignes) + '\n'
    reglages = ''.join(f'<{k}>{v}</{k}>' for k, v in o.items() if k != 'PictureControl')
    return ('<filter id="nikon::PictureControl"><active>true</active><parameters><Export>'
            f'<ExportData>{blob}</ExportData><ExportDataSize>{len(s) + len(lignes)}</ExportDataSize></Export>'
            f'{reglages}<PictureControl>{o["PictureControl"]}</PictureControl></parameters></filter>')


def filtre_vignetage(intensite):
    """`nikon::Vignette` filter: vignette control. The parameter is explicit (`<integer name=…>`); the implicit
    form `<intensity>` is read without effect. Without the filter: 50. The rendering varies monotonically (measured from −100 to 1000)."""
    return ('<filter id="nikon::Vignette"><active>true</active><parameters>'
            f'<integer name="intensity">{int(intensite)}</integer></parameters></filter>')


def nksc(pc=None, vignetage=None, pc_options=None):
    """NX Studio sidecar file (XMP text) that imposes the Picture Control `pc` (bytes) and/or the intensity of the vignette
    control. After gerard662 (MIT) for the envelope and the Picture Control filter."""
    filtres = (filtre_pc(pc, pc_options) if pc is not None else '') + (filtre_vignetage(vignetage) if vignetage is not None else '')
    esc = escape('<userData>' + filtres + '</userData>').replace('\n', '&#xA;')
    return f'''<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="XMP Core 5.5.0">
   <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
      <rdf:Description rdf:about="" xmlns:sdc="http://ns.nikon.com/sdc/1.0/" xmlns:ast="http://ns.nikon.com/asteroid/1.0/" xmlns:astype="http://ns.nikon.com/asteroid/Types/1.0/" xmlns:nine="http://ns.nikon.com/nine/1.0/">
         <sdc:about>nikon sidecar/1.0</sdc:about>
         <sdc:version>1.1.0</sdc:version>
         <sdc:appversion>1.10 M</sdc:appversion>
         <sdc:appname>NX Studio</sdc:appname>
         <ast:about>core-asteroid-tags</ast:about>
         <ast:version>11.0.0.3000</ast:version>
         <nine:about>nine-tags</nine:about>
         <nine:version>2.0.0</nine:version>
         <nine:NineEdits>{esc}</nine:NineEdits>
      </rdf:Description>
   </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>'''


def tache_hyd(nef, sortie, sidecar=None, largeur=6016):
    """Text of the `.hyd` task file given to `SaveProcess TCJ`."""
    lignes = [f'InputFile={os.path.abspath(nef)}', f'OutputFile={os.path.abspath(sortie)}']
    if sidecar:
        lignes.append(f'SidecarFile={sidecar}')
    lignes += ['Format=FileType_TIFF', 'TiffOption=ColorType_RGB16', 'JpegQuality=100', f'ConvertWidth={largeur}',
               f'ConvertHeight={largeur}', 'ConvertTosRGB=1', 'UsePreview=0', 'ApplicationName=NX_Studio', 'DevelopColorMode=0',
               'UpScaleRawSize=0', 'DynamicRange=0', 'HeifOption=0', 'IsUseRGBProfileInstead=0', 'TaskTypeSet=0']
    return '\n'.join(lignes) + '\n'


def rendre(nef, sortie=None, pc=None, largeur=6016, vignetage=None, pc_options=None):
    """Develops `nef` (Picture Control `pc` in bytes, or the NEF's settings). Returns the sRGB image as floats 0..1.
    `vignetage`: intensity of the vignette control (None = the engine's default, 50; D750 + 28 mm f/1.8G: 10 at f/1.8, 300 from f/5.6 to f/9).
    `pc_options`: settings of the sidecar's Picture Control filter (PC_DEFAUT), for tests."""
    os.makedirs(TRAVAIL, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TRAVAIL) as d:
        out = sortie or os.path.join(d, 'o.tif')
        sc = None
        if pc is not None or vignetage is not None:
            sc = os.path.join(d, 's.nksc')
            open(sc, 'w', encoding='utf8').write(nksc(pc, vignetage, pc_options))
        job = os.path.join(d, 'j.hyd')
        open(job, 'w').write(tache_hyd(nef, out, sc, largeur))
        r = subprocess.run([SAVEPROCESS, 'TCJ', job], capture_output=True, text=True, timeout=300)
        if not os.path.exists(out):
            raise RuntimeError('SaveProcess produced nothing: ' + (r.stdout + r.stderr)[-400:])
        return cv2.imread(out, cv2.IMREAD_UNCHANGED)[..., ::-1].astype(np.float32) / 65535


def lire_jpeg(p):
    return cv2.imread(p, cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32) / 255


def _lin(v):
    return np.where(v <= 0.04045, v / 12.92, ((np.clip(v, 0, None) + 0.055) / 1.055) ** 2.4)


def _enc(v):
    return np.where(v <= 0.0031308, 12.92 * v, 1.055 * np.clip(v, 0, None) ** (1 / 2.4) - 0.055)


def blocs(img, s=32):
    h, w = img.shape[0] // s * s, img.shape[1] // s * s
    r = img[:h, :w].reshape(h // s, s, w // s, s, 3)
    yy, xx = np.mgrid[0:h // s, 0:w // s]
    ray = np.hypot((yy + .5) * s - h / 2, (xx + .5) * s - w / 2) / np.hypot(h / 2, w / 2)
    return r.mean((1, 3)), r.std((1, 3)).mean(-1), ray


def comparer(nx, jpeg, s=32):
    """ΔE2000 on uniform blocks; vignetting (radial gain in linear) removed from the NX rendering before measuring."""
    A, _, r = blocs(nx, s)
    B, sb, _ = blocs(jpeg, s)
    ok = (sb < 0.02) & (B.max(-1) < 0.97) & (B.min(-1) > 0.02) & (A.max(-1) < 0.97)
    la, lb, rr = _lin(A[ok]).mean(-1), _lin(B[ok]).mean(-1), r[ok]
    X = np.stack([np.ones_like(rr), rr ** 2, rr ** 4], 1)
    c = np.linalg.lstsq(X * la[:, None], lb, rcond=None)[0]   # lb ≈ la · (c0 + c1 r² + c2 r⁴)
    g = (X @ c)[:, None]
    A2 = np.clip(_enc(_lin(A[ok]) * g), 0, 1)
    lab = lambda v: colour.XYZ_to_Lab(colour.sRGB_to_XYZ(v))
    d = colour.delta_E(lab(A2), lab(B[ok]), method='CIE 2000')
    d0 = colour.delta_E(lab(A[ok]), lab(B[ok]), method='CIE 2000')
    centre = rr < 0.4
    return dict(blocs=int(ok.sum()), med=float(np.median(d)), p90=float(np.percentile(d, 90)), med_brut=float(np.median(d0)),
                med_centre_brut=float(np.median(d0[centre])), gain=[round(float(v), 3) for v in c],
                ecart_codes=[round(float(v), 1) for v in (A2 - B[ok]).mean(0) * 255])


def profil_radial(nx_img, jpeg, nb=8):
    """Ratio of NX rendering / camera JPEG (linear light) in rings from the center to the corner, brought to 1 at the center.
    1 everywhere = same vignetting; corner at 0.67 = the default NX rendering on the D750 (28 mm f/5.6), 1.02 with vignetage=300 at f/5.6."""
    A, B = _lin(nx_img).mean(-1), _lin(jpeg).mean(-1)
    h, w = A.shape
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot(yy - h / 2, xx - w / 2) / np.hypot(h / 2, w / 2)
    out = np.array([A[(r >= k / nb) & (r < (k + 1) / nb)].mean() / B[(r >= k / nb) & (r < (k + 1) / nb)].mean() for k in range(nb)])
    return [round(float(v), 4) for v in out / out[0]]


def exif(nef):
    """Lens, focal length, aperture, ISO, the camera's vignetting setting (exiftool)."""
    r = subprocess.run(['exiftool', '-json', '-Lens', '-LensID', '-FocalLength', '-FNumber', '-ISO', '-VignetteControl', '-ExposureTime',
                        '-WhiteBalance', nef], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)[0]
    except Exception:
        return {}


def _ligne(nom, res):
    return (f"{nom:28s} blocks {res['blocs']:5d}  ΔE00 med {res['med']:.2f}  p90 {res['p90']:.2f}  "
            f"(without removing vignetting {res['med_brut']:.2f}, center {res['med_centre_brut']:.2f})  RGB difference {res['ecart_codes']}")


def lot(dossier, pc=None, largeur=6016, vignetage=None, sortie_json=None, pas=1, imprimer=True):
    """One line per shot (NN-NAME.NEF + .JPG); `pas` > 1 takes only one shot in `pas`. Returns the list of results
    (comparer + radial profile + exif) and writes it as JSON if `sortie_json`, shot after shot (can be resumed by hand)."""
    res = []
    for nef in sorted(glob.glob(os.path.join(dossier, '*.NEF')))[::pas]:
        j = nef[:-4] + '.JPG'
        if not os.path.exists(j):
            continue
        img, jp = rendre(nef, None, pc, largeur, vignetage), lire_jpeg(j)
        c = comparer(img, jp)
        c.update(vue=os.path.basename(j), profil_radial=profil_radial(img, jp), exif=exif(nef), vignetage=vignetage)
        res.append(c)
        if imprimer:
            print(_ligne(c['vue'], c), flush=True)
        if sortie_json:
            json.dump(res, open(sortie_json, 'w'), ensure_ascii=False, indent=1)
    return res


def self_test():
    """Without NX: .nksc sidecar and .hyd task; with NX: a control rendering (vignetting 300 must lighten the corners)."""
    import re
    import html
    ok = True
    sc = nksc(b'NCP\0' + bytes(40), vignetage=300)
    nine = html.unescape(re.search(r'<nine:NineEdits>(.*?)</nine:NineEdits>', sc, re.S).group(1))
    ok &= nine.startswith('<userData><filter id="nikon::PictureControl">') and '<integer name="intensity">300</integer>' in nine
    ok &= nine.count('<filter ') == 2 and '<SavedPicConProcess>0</SavedPicConProcess>' in nine   # bytes "NCP\0" alone: not an NP2
    ok &= '<filter id="nikon::Vignette">' not in nksc(b'abc') and nksc(b'abc') == nksc(b'abc', None)
    np2 = b'NCP\0\0\0\x01\x00\0\0\0\x040200' + bytes(8)
    ok &= options_pc(np2)['SavedPicConProcess'] == 1 and options_pc(np2, {'SavedPicConProcess': 0})['SavedPicConProcess'] == 0
    ok &= options_pc(b'NCP\0\0\0\x01\x00\0\0\0\x040100' + bytes(8))['SavedPicConProcess'] == 0 and options_pc(None)['SavedPicConProcess'] == 0
    h = tache_hyd('/x/a.NEF', '/x/o.tif', '/x/s.nksc', 3000).splitlines()
    ok &= h[0] == 'InputFile=/x/a.NEF' and 'SidecarFile=/x/s.nksc' in h and 'ConvertWidth=3000' in h and 'TaskTypeSet=0' in h
    ok &= 'SidecarFile' not in tache_hyd('/x/a.NEF', '/x/o.tif')
    g = np.full((64, 64, 3), 0.5, np.float32)
    ok &= profil_radial(g, g) == [1.0] * 8
    ok &= comparer(g, g, 32)['med'] < 1e-6
    print('self-test (without NX)', 'OK' if ok else 'FAILED')
    nef = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'd750', 'images', '2026-10-seance-bibliotheque',
                       'rangees', '01-BASE_STANDARD.NEF')
    if not os.path.exists(SAVEPROCESS):
        print('self-test (NX): SaveProcess missing, rendering skipped')
    elif not os.path.exists(nef):
        print('self-test (NX): control NEF missing, rendering skipped')
    else:
        a, b = rendre(nef, largeur=1500), rendre(nef, largeur=1500, vignetage=300)
        r = lambda im: float(_lin(im[:60, :90]).mean() / _lin(im[im.shape[0] // 2 - 30:im.shape[0] // 2 + 30, im.shape[1] // 2 - 45:im.shape[1] // 2 + 45]).mean())
        print(f'self-test (NX) corner/center ratio: default {r(a):.3f}, vignetage=300 {r(b):.3f}')
        ok &= a.shape == b.shape and r(b) > r(a) + 0.05
    print('self-test', 'OK' if ok else 'FAILED')
    return ok


def main():
    if '--self-test' in sys.argv:
        sys.exit(0 if self_test() else 1)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('commande', choices=['rendre', 'comparer', 'lot'])
    ap.add_argument('args', nargs='+')
    ap.add_argument('--pc')
    ap.add_argument('--largeur', type=int, default=6016)
    ap.add_argument('--vignetage', type=int)
    ap.add_argument('--json')
    ap.add_argument('--pas', type=int, default=1, help='lot: one shot in N')
    a = ap.parse_args()
    if not os.path.exists(SAVEPROCESS):
        sys.exit('SaveProcess not found: brew install --cask nx-studio')
    pc = open(a.pc, 'rb').read() if a.pc else None
    if a.commande == 'rendre':
        rendre(a.args[0], a.args[1], pc, a.largeur, a.vignetage)
    elif a.commande == 'comparer':
        print(_ligne(os.path.basename(a.args[1]), comparer(rendre(a.args[0], None, pc, a.largeur, a.vignetage), lire_jpeg(a.args[1]))))
    else:
        lot(a.args[0], pc, a.largeur, a.vignetage, a.json, a.pas)


if __name__ == '__main__':
    main()
