#!/usr/bin/env python3
"""History of the Picture Controls written to the D750 (C-1 to C-9), rebuilt from the logs of d750_ecrire.swift
(sondes/d750/usb/ecriture-*/: contents before, block sent, contents read back after). Each write leaves its folder there: just
run this script again for recettes/d750/HISTORIQUE.md to be up to date, nothing is kept by hand.

  d750_historique.py              rewrites recettes/d750/HISTORIQUE.md
  d750_historique.py --verifier   exit code 1 if HISTORIQUE.md is not up to date
  d750_historique.py --comparer <folder from d750_ptp.swift> [<folder of the batch>]   does the camera as read back contain what
      the history says? (code 1 if not). With the batch folder: C-9 holding a session shot is accepted if an avant_c9.bin
      of the batch contains what the history says (interrupted pass; resuming d750_seance.swift puts C-9 back).

To return to a state: `swift outils/d750_ecrire.swift ecrire <.bin file from the table> C-n` (simulation), then with
`--ecrire --remplacer`. The calibration sessions (d750_seance.swift) write only C-9 and put it back as before:
they do not appear here.
"""
import glob
import hashlib
import os
import pathlib
import re
import sys

ICI = pathlib.Path(__file__).resolve().parent
RACINE = ICI.parent
sys.path.insert(0, str(ICI))
import picture_control as pc  # noqa: E402

USB = RACINE / 'sondes' / 'd750' / 'usb'
SORTIE = RACINE / 'recettes' / 'd750' / 'HISTORIQUE.md'
# where each block comes from (sha256, first 10 characters); a block missing from here is marked "source to be noted"
SOURCES = {
    '211ef3ff35': "Thomas's setting, before the project", '756065ee40': "Thomas's setting, before the project",
    '7693e53eb2': "Thomas's setting, before the project", '77b6f62d5d': "Thomas's setting, before the project",
    '0f291c6bed': "Thomas's setting, before the project", 'fbea51fd81': "Thomas's setting, before the project",
    'ee3ab9eb85': 'Kodachrome v2 "vivid" (spektrafilm target × 1.2, WB 6,250 K), October delivery: `recettes/d750-v1/usb/kodachrome-v2.json`',
    '6c9a5a2457': 'Portra 400 v2 "Portra spirit", October delivery: `recettes/d750-v1/usb/portra-400-v2.json`',
    '84c713a2fa': 'Kodachrome v2 "vivid", renamed without a version: `recettes/d750-v1/usb/kodachrome-v2.json`',
    '386743f90b': 'Portra 400 v2 "Portra spirit", renamed without a version: `recettes/d750-v1/usb/portra-400-v2.json`',
    '9f742fd580': 'Tri-X v2 (no filter, curve for the real WB gains at 10,000 K), `recettes/d750-v2/usb/tri-x.bin`',
}
LIVRAISON_V1 = 'first October delivery, v1 recipe with recomputed curve (`recettes/d750-v1/usb/`)'
RENOMME = 'same recipe, renamed without a version (`recettes/d750-v1/usb/`)'
SOURCES.update({h: LIVRAISON_V1 for h in ('18f634f844', '1c732167d7', '16166240b4', '3a0f275ba6', '644b455b4c', 'd69e004783', '30a7b4aac6')})
V3 = 'November 2026 v3, re-fitted on the NX Studio rendering and 7 scenes (`recettes/d750-v3/`)'
SOURCES.update({h: V3 for h in ('14552d6403', '11d2c735fe', '104a75929b', '5bf9b2702f')})
SOURCES.update({h: RENOMME for h in ('a5e0c5f4e1', '78243f9ed1', '15397862f9', 'a9f2b16dfe', '27b0d557a6', 'c0c76b1152', 'c57325f623')})


def lire(f):
    b = open(f, 'rb').read()
    r = pc.lire_bloc_ptp(b)
    if not r.get('nom'):
        return None
    h = hashlib.sha256(b).hexdigest()[:10]
    if r['base'] == 'Monochrome':
        reg = f"filter {r.get('filtre')}, contrast {r.get('contraste'):+g}"
    else:
        reg = f"saturation {r.get('saturation'):+g}, hue {r.get('teinte'):+g}"
    reg += f", sharpening {r.get('accentuation'):g}, clarity {r.get('clarte'):+g}" + (', curve' if r.get('courbe') else '')
    source = SOURCES.get(h, 'source to be noted')
    return dict(nom=r['nom'], base=r['base'], reglages=reg, sha=h, fichier=os.path.relpath(f, RACINE), source=source)


def ecritures():
    out = []
    for d in sorted(glob.glob(str(USB / 'ecriture-*'))):
        j = pathlib.Path(d, 'journal.txt')
        if not j.exists() or not re.search('MODE ÉCRITURE|WRITE MODE', j.read_text(encoding='utf-8', errors='replace')):
            continue
        quand = os.path.basename(d).split('-', 1)[1]
        for f in sorted(glob.glob(os.path.join(d, 'apres_2??_0.bin'))):
            c = int(f[-9:-6]) - 200
            av = os.path.join(d, f'avant_{200 + c}_0.bin')
            out.append(dict(date=f'{quand[:4]}-{quand[4:6]}-{quand[6:8]} {quand[9:11]}:{quand[11:13]}', dossier=os.path.basename(d),
                            emplacement=c, avant=lire(av) if os.path.exists(av) else None, apres=lire(f)))
    return out


def texte():
    E = ecritures()
    etat = {}
    for e in E:
        etat[e['emplacement']] = e
    L = ['# D750: history of the Picture Controls C-1 to C-9', '',
         'File rebuilt by `python3 outils/d750_historique.py` from the write logs (`sondes/d750/usb/ecriture-*/`): '
         'do not edit it by hand. To return to any state: `swift outils/d750_ecrire.swift ecrire <.bin file> C-n` '
         '(simulation), then with `--ecrire --remplacer`. The test sessions write only C-9 and put it back as before.', '',
         '## In the camera today', '',
         '| Slot | Name | Base | Settings | Source | Written | Block (to return to it) |', '|---|---|---|---|---|---|---|']
    for c in range(1, 10):
        e = etat.get(c)
        if not e:
            L.append(f'| C-{c} | (never written by the tool) | | | | | |')
            continue
        a = e['apres']
        L.append(f"| C-{c} | {a['nom']} | {a['base']} | {a['reglages']} | {a['source']} | {e['date']} | `{a['fichier']}` (sha {a['sha']}) |")
    L += ['', '## All the writes', '', '| Date | Slot | Before | After | Previous block (to return to it) |', '|---|---|---|---|---|']
    for e in E:
        av = e['avant']
        L.append(f"| {e['date']} | C-{e['emplacement']} | {av['nom'] + ' (' + av['source'] + ')' if av else 'empty'} | {e['apres']['nom']} "
                 f"(sha {e['apres']['sha']}) | {'`' + av['fichier'] + '`' if av else 'erase: `d750_ecrire.swift effacer C-' + str(e['emplacement']) + '`'} |")
    L += ['', '## Outside the Picture Controls', '',
          '- White balance presets d-1 to d-3: comments "KODACHROME 6250K", "TRI-X 10000K", "PORTRA 400 5600K" written in '
          'October 2026 (`sondes/d750/usb/ecriture-2026-10.20/`, old comments saved as `avant_d02*.bin`). The values are '
          'loaded through the menu.',
          '- Modes U1 and U2: set by hand in the camera, not read back over USB.',
          '- v2 recipes: [`recettes/d750-v2/`](../d750-v2/README.md) (Tri-X v2 written to C-7 in October 2026 at the start of batch no. 2).', '']
    return '\n'.join(L)


def comparer(dossier, lot=None):
    etat = {}
    for e in ecritures():
        etat[e['emplacement']] = e['apres']
    ecart = 0
    for c in range(1, 10):
        f = pathlib.Path(dossier, f'pictctrl_{200 + c}_0.bin')
        try:
            lu = lire(f) if f.exists() and f.stat().st_size else None
        except Exception:   # noqa: BLE001 (error response from the camera for an empty slot)
            lu = None
        attendu = etat.get(c)
        same = (lu and attendu and lu['sha'] == attendu['sha']) or (lu is None and attendu is None)
        if not same and c == 9 and lot and attendu:
            sauves = [f for f in pathlib.Path(lot).glob('*/avant_c9.bin') if hashlib.sha256(f.read_bytes()).hexdigest()[:10] == attendu['sha']]
            if sauves:
                same = True
                print(f"C-9: session shot left by an interrupted pass; the original is in {sauves[0]}, resuming will put it back")
                continue
        ecart += not same
        print(f"C-{c}: {'consistent' if same else 'DIFFERENT'}: read {lu['nom'] + ' ' + lu['sha'] if lu else 'empty or missing'}, "
              f"history {attendu['nom'] + ' ' + attendu['sha'] if attendu else 'empty'}")
    print('camera consistent with the history' if not ecart else f'{ecart} slot(s) different: written outside the tool, to be noted')
    return ecart


if __name__ == '__main__':
    if len(sys.argv) in (3, 4) and sys.argv[1] == '--comparer':
        sys.exit(1 if comparer(*sys.argv[2:]) else 0)
    t = texte()
    if '--verifier' in sys.argv:
        ok = SORTIE.exists() and SORTIE.read_text(encoding='utf-8') == t
        print('HISTORIQUE.md up to date' if ok else 'HISTORIQUE.md to be rebuilt: python3 outils/d750_historique.py')
        sys.exit(0 if ok else 1)
    SORTIE.write_text(t, encoding='utf-8')
    print(SORTIE)
