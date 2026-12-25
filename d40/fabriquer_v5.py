#!/usr/bin/env python3
"""Builds the D40's V5 (5 looks, Pip-Boy menu, real Programmes in P) from Nikon's official firmware.

Inputs: the two Nikon downloads, as they are or already extracted (the order does not matter).
  - A firmware 1.12: package "F-D40-V112W.exe" (https://downloadcenter.nikonimglib.com/en/download/fw/6.html),
    which contains AD400112.bin;
  - B firmware 1.11: package "d40v111en.exe" (https://downloadcenter.nikonimglib.com/en/download/fw/119.html),
    which contains BD400111.bin (and the A 1.11, not needed here).
The .exe files are self-extracting RAR archives: they open with `unar` (brew install unar) or `7z`, without
executing anything. A .bin already extracted is taken as is.

    python3 d40/fabriquer_v5.py <F-D40-V112W.exe or AD400112.bin> <d40v111en.exe or BD400111.bin> [--sortie FOLDER]

What the script does:
  1. finds AD400112.bin and BD400111.bin, verifies their sha256 (Nikon's, nothing else is accepted) and stores
     them in d40/firmware/ (outside git), where all the tools of the d40/ folder look for them;
  2. applies d40/patchs/a-programmes-112.json to the A and d40/patchs/v5-programmes.json to the B (patch.py: original
     bytes verified by their checksum, CRC recomputed);
  3. writes d40/build/V5/1-en-premier-processeur-A/AD400112.BIN and 2-ensuite-processeur-B/BD400111.BIN, then
     verifies that they have exactly the sha256 of the V5 flashed and tested by the author.
Exit code 0 only if both checksums are the right ones.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import patch as patchpy  # noqa: E402

V5 = {  # file name: (original firmware, patches, subfolder, expected sha256, expected CRC)
    'AD400112.BIN': ('A112', 'a-programmes-112.json', '1-en-premier-processeur-A',
                     '45a686a71b65d964390c3d6d1095fd6e9bd5467d87bfa55b34e663b3ac8f9df2', 'ee7d'),
    'BD400111.BIN': ('B', 'v5-programmes.json', '2-ensuite-processeur-B',
                     'bfa6eb0b0e528cbc4bed37ff12c884b95029d1e5d85093e0dc43bb58c9efd1ba', '14b3'),
}
LISEZMOI = """D40 V5: 5 looks (Soft = Hasselblad, Vivid = Classic Chrome, More Vivid = Positive, Portrait = Tri-X,
Black And White = HP5), Pip-Boy menu, real Programmes in P (on screen: Sujet rapide = fast subject, Portrait, Street,
Profondeur = depth of field, Piqué max = maximum sharpness).
For a D40 with A 1.12 and B 1.11 (CONFIG (Setup) > Firmware version).
Two flashes, in order, each with a card that contains only this file, at the root:
  1. 1-en-premier-processeur-A/AD400112.BIN: update of the A (the camera must work as before afterwards:
     take a photo in P before going on);
  2. 2-ensuite-processeur-B/BD400111.BIN: update of the B (menus + looks + Programme sent to the A).
Battery full. Do not switch off during an update. Risk: a camera that no longer starts (d40/README.md).
Back to Nikon: choose Programme > Standard, then flash Nikon's official files (A then B).
sha256:
  {a}  AD400112.BIN
  {b}  BD400111.BIN
"""


def sha(b):
    return hashlib.sha256(b).hexdigest()


def extraire(paquet, dossier):
    for outil in (['unar', '-q', '-f', '-o', str(dossier), str(paquet)], ['7z', 'x', '-y', f'-o{dossier}', str(paquet)]):
        if shutil.which(outil[0]):
            r = subprocess.run(outil, capture_output=True, text=True)
            if r.returncode == 0:
                return
    sys.exit(f"{paquet}: cannot be opened. Install unar (brew install unar) or 7-Zip, or extract the .bin by hand")


def trouver(entrees):
    """Returns {patch.py key: bytes} for the originals found in the given files (or their archives)."""
    voulus = {cle: s for cle, (_, s, _) in patchpy.ORIGINAUX.items()}
    trouves = {}
    with tempfile.TemporaryDirectory() as t:
        candidats = []
        for i, e in enumerate(entrees):
            e = Path(e)
            if not e.is_file():
                sys.exit(f'{e} not found')
            if e.suffix.lower() == '.bin':
                candidats.append(e)
            else:
                d = Path(t) / str(i)
                d.mkdir()
                extraire(e, d)
                candidats += [f for f in d.rglob('*') if f.is_file() and f.suffix.lower() == '.bin']
        for f in candidats:
            b = f.read_bytes()
            for cle, s in voulus.items():
                if sha(b) == s:
                    trouves[cle] = b
    return trouves


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('entrees', nargs='+', help='Nikon packages (.exe) or extracted firmware files (.bin)')
    ap.add_argument('--sortie', default=str(ICI / 'build' / 'V5'))
    a = ap.parse_args()
    trouves = trouver(a.entrees)
    for cle in ('A112', 'B'):
        if cle not in trouves:
            nom = patchpy.ORIGINAUX[cle][0].name
            sys.exit(f"{nom} (sha256 {patchpy.ORIGINAUX[cle][1][:12]}…) not found in the given files: "
                     "Nikon's official A 1.12 and B 1.11 are needed")
    patchpy.FIRMWARE.mkdir(parents=True, exist_ok=True)
    for cle, b in trouves.items():
        chemin = patchpy.ORIGINAUX[cle][0]
        if not chemin.is_file() or chemin.read_bytes() != b:
            chemin.write_bytes(b)
        print(f'original {cle:<4} {chemin.name}: sha256 correct, stored in {patchpy.FIRMWARE}')
    sortie = Path(a.sortie)
    ok = True
    sommes = {}
    for nom, (cle, fichier, sous, attendu, crc) in V5.items():
        doc = json.loads((ICI / 'patchs' / fichier).read_text(encoding='utf-8'))
        assert doc.get('firmware', 'B') == cle, f'{fichier} : firmware {doc.get("firmware", "B")} instead of {cle}'
        mod = bytes(patchpy.appliquer(patchpy.charger_original(cle), doc['patchs']))
        d = sortie / sous
        d.mkdir(parents=True, exist_ok=True)
        (d / nom).write_bytes(mod)
        s = sha(mod)
        sommes[nom] = s
        bon = s == attendu and mod[-2:].hex() == crc and patchpy.crc16_xmodem(mod) == 0
        ok &= bon
        print(f'{sous}/{nom} : {len(doc["patchs"])} patchs, CRC {mod[-2:].hex()}, sha256 {s} '
              f'{"= reference V5" if bon else "DIFFERENT FROM THE REFERENCE V5"}')
    (sortie / 'LISEZMOI.txt').write_text(LISEZMOI.format(a=sommes['AD400112.BIN'], b=sommes['BD400111.BIN']),
                                         encoding='utf-8')
    if not ok:
        print('FAILED: do not flash these files')
        return 1
    print(f'V5 ready in {sortie} (read LISEZMOI.txt and d40/README.md before flashing)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
