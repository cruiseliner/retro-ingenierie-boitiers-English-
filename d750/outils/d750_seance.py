#!/usr/bin/env python3
"""Plan of a D750 calibration session over USB: one shot per test Picture Control, all on the same scene.

Each shot = a block written to the test slot C-9, activated, shutter released, NEF + JPEG fetched (d750_seance.swift).
Each shot's JPEG is compared with its own NEF: what the camera does is measured, base by base, slider by slider.

  d750_seance.py plan <folder> [--lot portrait|complement|v1|v1-<K>|v2|v2-<K>|biblio|biblio-<K>]   writes <folder>/plan.json and the blocks <folder>/blocs/*.bin
                                     (v2: K = 5600, 6250, 10000, 4000, 5000, 8000; see plan_v2)
  d750_seance.py ranger <folder>     sorts <folder>/images into <folder>/rangees/NN-NAME.{NEF,JPG} by the Picture Control name
                                     recorded in each file (exiftool), and reports the shots without a NEF or a JPEG
  d750_seance.py --self-test

The plan (one shot per row of PLAN):
- bases: the seven bases, sliders at 0, sharpening 0, clarity 0, without a curve. The factory Picture Controls are not used:
  their current settings may have been retouched (Thomas's Monochrome has a toning, October 2026 probe);
- sliders: saturation and hue at -3 and +3 on the six color bases, contrast at -3 and +3 on Standard and Monochrome;
- curve: an identity curve and an S-curve, on Standard, Neutral and Monochrome (does the curve replace that of the
  base, does it apply per channel or on luminance?);
- v0: the six Picture Controls of recettes/d750-v0, as they are.
"""
import json, os, sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import picture_control as pc

BASES = {1: 'STANDARD', 2: 'NEUTRE', 3: 'SATURE', 4: 'MONOCHROME', 5: 'PORTRAIT', 6: 'PAYSAGE', 7: 'UNIFORME'}
NEUTRE = {'accentuation': 0, 'contraste': 0, 'luminosite': 0, 'clarte': 0}
S = [[0, 0], [64, 44], [128, 128], [192, 212], [255, 255]]
IDENTITE = [[0, 0], [255, 255]]
V0 = os.path.join(ICI, '..', 'recettes', 'd750-v0', 'usb')


def plan(lot='complet'):
    if lot == 'portrait': return plan_portrait()
    if lot == 'complement': return plan_complement()
    if lot.startswith('v1'): return plan_v1(int(lot.split('-')[1]) if '-' in lot else None)
    if lot.startswith('v2'): return plan_v2(int(lot.split('-')[1]) if '-' in lot else None)
    if lot.startswith('biblio'): return plan_biblio(int(lot.split('-')[1]) if '-' in lot else None)
    vues = []
    def vue(nom, base, reglages=None, points=None, recette=None):
        vues.append(dict(nom=nom, base=base, reglages={**NEUTRE, **(reglages or {})}, points=points, recette=recette))
    for b, n in BASES.items():
        vue(f'BASE {n}', b)
    for b, n in BASES.items():
        if b == 4: continue
        for cle, v in (('saturation', -3), ('saturation', 3), ('teinte', -3), ('teinte', 3)):
            vue(f'{n[:8]} {cle[:3].upper()}{v:+d}', b, {cle: v})
    for b in (1, 4):
        for v in (-3, 3):
            vue(f'{BASES[b][:8]} CON{v:+d}', b, {'contraste': v})
    for b in (1, 2, 4):
        vue(f'{BASES[b][:8]} COURBE ID', b, points=IDENTITE)
        vue(f'{BASES[b][:8]} COURBE S', b, points=S)
    for f in sorted(os.listdir(V0)):
        if f.endswith('.json'): vue('V0 ' + f[:-5].upper(), None, recette=os.path.join(V0, f))
    return vues


def plan_portrait():
    """Short batch on a face (Thomas, October 2026): skin, which the scene of the first batch did not have. 24 shots."""
    vues = []
    def vue(nom, base, reglages=None, points=None, recette=None, brut=None):
        vues.append(dict(nom=nom, base=base, reglages={**NEUTRE, **(reglages or {})}, points=points, recette=recette, brut=brut))
    for b, n in BASES.items():
        vue(f'BASE {n}', b)
    for b in (1, 2, 5):
        for cle, v in (('saturation', -3), ('saturation', 3), ('teinte', -3), ('teinte', 3)):
            vue(f'{BASES[b][:8]} {cle[:3].upper()}{v:+d}', b, {cle: v})
    vue('PORTRAIT COURBE ID', 5, points=IDENTITE)
    for f in ('chrome', 'classic-neg', 'kodachrome'):
        vue('V0 ' + f.upper(), None, recette=os.path.join(V0, f + '.json'))
    # Thomas's current "Portra 400" (C-3), read over USB in October 2026, renamed so as not to be confused with it
    sonde = os.path.join(ICI, '..', 'sondes', 'd750', 'usb', '2026-10.5', 'pictctrl_203_0.bin')
    vue('PORTRA ACTUEL', None, brut=sonde)
    return vues


def plan_complement():
    """What the full plan does not cover (requested by the analysis session, October 2026): Monochrome filters,
    ±1 steps of saturation and hue on Standard and Neutral, identity and S-curves on Portrait. 14 shots."""
    vues = []
    def vue(nom, base, reglages=None, points=None):
        vues.append(dict(nom=nom, base=base, reglages={**NEUTRE, **(reglages or {})}, points=points, recette=None))
    for f in (1, 2, 3, 4):
        vue(f'MONOCHRO {pc.FILTRES[f].upper()}', 4, {'filtre': f})
    for b in (1, 2):
        for cle, v in (('saturation', -1), ('saturation', 1), ('teinte', -1), ('teinte', 1)):
            vue(f'{BASES[b][:8]} {cle[:3].upper()}{v:+d}', b, {cle: v})
    vue('PORTRAIT COURBE ID', 5, points=IDENTITE)
    vue('PORTRAIT COURBE S', 5, points=S)
    return vues


def plan_v1(kelvin=None):
    """Check of the v1 recipes (recherche/d750-analyse-seances.md §6): each one as is, plus the 5,600 K variant of
    Kodachrome. 10 shots. The tool does not set the WB: `--lot v1-5600`, `v1-5000`, `v1-10000` keep only the shots to
    be taken with that WB (from resume.json), one session per WB; `--lot v1` keeps them all."""
    d = os.path.join(ICI, '..', 'recettes', 'd750-v1')
    wb = {e['nom']: e.get('kelvin') or 5600 for e in json.load(open(os.path.join(d, 'resume.json'), encoding='utf-8'))}
    vues = []
    for f in sorted(os.listdir(os.path.join(d, 'usb'))):
        if not f.endswith('.json'): continue
        nom = json.load(open(os.path.join(d, 'usb', f), encoding='utf-8'))['nom']
        if kelvin is None or wb.get(nom, 5600) == kelvin:
            vues.append(dict(nom=nom, base=None, reglages=None, points=None, recette=os.path.join(d, 'usb', f)))
    return vues


BLOCS = [os.path.join(ICI, '..', 'recettes', v, 'blocs') for v in ('d750-v1', 'd750-v2')]
# what C-1 to C-9 contain: the October 2026 delivery, then Tri-X v2 in C-7 in October 2026
# (recettes/d750/HISTORIQUE.md): blocks read back from the camera after writing, one C-n-<name>.bin file per slot
CHARGES = {int(n.split('-')[1]): os.path.join(b, n) for b in BLOCS
           for n in sorted(os.listdir(b)) if n.startswith('C-') and n.endswith('.bin')}
WB_CHARGES = {1: 6250, 7: 10000}   # Kodachrome (vivid spektrafilm) and Tri-X (U1); the others at 5,600 K


def plan_v2(kelvin=None):
    """Control batch no. 2 (recherche/resultats-mesures.md), in daylight: the nine Picture Controls as loaded in
    C-1 to C-9 (bytes read back after writing, copied into C-9 under the same name), the proposed Tri-X v2, the Standard steps
    the recipes use without them having been measured (saturation +2, hue ±2), two half steps (the block accepts
    quarter points: effect never measured), and one Standard shot per WB to read the real gains of 4,000, 5,000 and
    8,000 K (those of 5,600, 6,250 and 10,000 K come from the other shots). 19 shots, six passes: `--lot v2-<K>` keeps
    only the shots of one WB, `--lot v2` keeps them all."""
    vues = []
    def vue(K, nom, base=None, reglages=None, recette=None, brut=None):
        if kelvin is None or kelvin == K:
            vues.append(dict(nom=nom, base=base, reglages={**NEUTRE, **(reglages or {})}, points=None, recette=recette, brut=brut))
    for c, d in sorted(CHARGES.items()):
        f = d
        vue(WB_CHARGES.get(c, 5600), pc.lire_bloc_ptp(open(f, 'rb').read())['nom'], brut=f)
    v2 = os.path.join(ICI, '..', 'recettes', 'd750-v2', 'usb', 'tri-x.json')
    vue(10000, 'TRI-X V2', recette=v2)
    vue(5600, 'BASE STANDARD', 1)
    for cle, v in (('saturation', 2), ('teinte', -2), ('teinte', 2), ('saturation', 2.5), ('teinte', -2.5)):
        vue(5600, f'STANDARD {cle[:3].upper()}{v:+g}', 1, {cle: v})
    for K in (4000, 5000, 8000):
        vue(K, f'WB {K}K', 1)
    return vues



def plan_biblio(kelvin=None):
    """Short series of batch no. 2 on the library (examples for the blog page: never the face or the crankset):
    BASE STANDARD (the starting image), then the nine Picture Controls as in C-1 to C-9 once Tri-X v2 is loaded
    in C-7, each at its own WB. 10 shots, three passes (5,600, 6,250, 10,000 K): `--lot biblio-<K>`."""
    vues = []
    def vue(K, **v):
        if kelvin is None or kelvin == K:
            vues.append({**dict(base=None, reglages=dict(NEUTRE), points=None, recette=None, brut=None), **v})
    vue(5600, nom='BASE STANDARD', base=1)
    for c, d in sorted(CHARGES.items()):
        if c == 7:
            vue(10000, nom='TRI-X', recette=os.path.join(ICI, '..', 'recettes', 'd750-v2', 'usb', 'tri-x.json'))
            continue
        f = d
        vue(WB_CHARGES.get(c, 5600), nom=pc.lire_bloc_ptp(open(f, 'rb').read())['nom'], brut=f)
    return vues


def bloc(v):
    if v.get('recette') and v['nom'] != json.load(open(v['recette'], encoding='utf-8'))['nom']:
        r = json.load(open(v['recette'], encoding='utf-8'))
        return pc.bloc_recette({**r, 'nom': v['nom']}, os.path.dirname(v['recette']))
    if v.get('brut'):
        b = bytearray(open(v['brut'], 'rb').read())
        b[3:23] = v['nom'].encode('ascii').ljust(20, b'\0')
        return bytes(b)
    if v['recette']:
        return pc.bloc_recette(json.load(open(v['recette'], encoding='utf-8')), os.path.dirname(v['recette']))
    lut = pc.lut_points(v['points']) if v['points'] else None
    return pc.bloc_ptp(v['nom'], v['base'], v['reglages'], lut)


def ecrire(dossier, lot='complet'):
    os.makedirs(os.path.join(dossier, 'blocs'), exist_ok=True)
    out = []
    for k, v in enumerate(plan(lot), 1):
        b = bloc(v)
        f = os.path.join('blocs', f'{k:02d}.bin')
        open(os.path.join(dossier, f), 'wb').write(b)
        out.append(dict(numero=k, nom=pc.lire_bloc_ptp(b)['nom'], bloc=f, octets=len(b)))
    json.dump(dict(emplacement='C-9', vues=out), open(os.path.join(dossier, 'plan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return out


def ranger(dossier):
    """The session's on-the-fly filing may shift a shot onto the next one (the NEF arrives after the JPEG);
    the Picture Control name written in the file, on the other hand, is reliable. Hard links: no extra space."""
    import subprocess
    vues = {v['nom']: v['numero'] for v in json.load(open(os.path.join(dossier, 'plan.json'), encoding='utf-8'))['vues']}
    src = os.path.join(dossier, 'images'); dst = os.path.join(dossier, 'rangees'); os.makedirs(dst, exist_ok=True)
    out = subprocess.run(['exiftool', '-j', '-q', '-PictureControlName', '-FileName', src], capture_output=True, text=True).stdout
    trouve, inconnus = {}, []
    for r in json.loads(out or '[]'):
        nom = str(r.get('PictureControlName', '')).strip().upper()
        tph = r['FileName'].split('-')[-1]
        if nom not in vues: inconnus.append((r['FileName'], nom)); continue
        cible = os.path.join(dst, f"{vues[nom]:02d}-{nom.replace(' ', '_')}{os.path.splitext(tph)[1].upper()}")
        if not os.path.exists(cible): os.link(os.path.join(src, r['FileName']), cible)
        trouve.setdefault(vues[nom], set()).add(os.path.splitext(tph)[1].upper())
    manque = [(n, k) for k, n in vues.items() if trouve.get(n) != {'.NEF', '.JPG'}]
    for f, nom in inconnus: print('not in the plan:', f, repr(nom))
    for n, k in sorted(manque): print(f'shot {n:2d} {k}: {sorted(trouve.get(n, []))}')
    print(f'{len(vues) - len(manque)} complete shots out of {len(vues)}')
    return manque


def self_test():
    import tempfile
    d = tempfile.mkdtemp(dir=os.environ.get('TMPDIR'))
    vues = ecrire(d)
    noms = [v['nom'] for v in vues]
    ok = len(vues) == 7 + 24 + 4 + 6 + 6 and len(set(noms)) == len(noms)
    for v in vues:
        b = open(os.path.join(d, v['bloc']), 'rb').read()
        r = pc.lire_bloc_ptp(b)
        ok &= len(b) in (32, 610) and r['genre'] == 'custom' and len(r['nom']) <= 19
    ok &= sum(v['octets'] == 610 for v in vues) == 6 + 6
    print('self-test', 'OK' if ok else 'FAILED', f'({len(vues)} shots)')
    return ok


if __name__ == '__main__':
    if '--self-test' in sys.argv: sys.exit(0 if self_test() else 1)
    if len(sys.argv) == 3 and sys.argv[1] == 'ranger': sys.exit(1 if ranger(sys.argv[2]) else 0)
    if len(sys.argv) in (3, 5) and sys.argv[1] == 'plan':
        lot = sys.argv[4] if len(sys.argv) == 5 and sys.argv[3] == '--lot' else 'complet'
        for v in ecrire(sys.argv[2], lot): print(f"{v['numero']:2d} {v['nom']:20s} {v['octets']} bytes")
        sys.exit(0)
    print(__doc__); sys.exit(2)
