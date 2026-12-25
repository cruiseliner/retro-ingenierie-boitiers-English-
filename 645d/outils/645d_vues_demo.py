#!/usr/bin/env python3
"""Demonstration shots of the 645D: the full-size JPEG embedded in each PEF of the measurement session (camera rendering,
Custom Image of the moment), scaled down to 1600 px and without any metadata (no EXIF, no XMP, no comment).

  python3 645d/outils/645d_vues_demo.py <folder of the measurement PEFs> <output>

One shot per look, all of the same scene on a tripod (the crankset): only the settings change. The Tri-X (contrast +3)
and HP5 (contrast +4) recipes have no exact shot: the closest one, measured, is shown, and the caption says so.
Requires: exiftool (extraction of the JPEG) and Pillow.
"""
import io
import pathlib
import subprocess
import sys

from PIL import Image

VUES = {   # published name: beginning of the PEF's name (plan of 645d/sondes/usb/seance-…/plan-mesure-2.json)
    'depart-naturel': '18-mode-0',                 # Natural, everything at 0: the color reference
    'boitier-classic-chrome': '29-naturel-teinte-2',   # exact recipe: Natural, hue −2
    'boitier-portra-400': '19-mode-1',             # exact recipe: Bright, everything at 0
    'depart-monochrome': '01-mono-filtre-0-aucun',  # original Monochrome: the black-and-white reference
    'boitier-tri-x-400': '12-mono-contraste-6',     # contrast +2 (the recipe is at +3)
    'boitier-hp5-plus': '08-mono-filtre-7-cyan',    # cyan filter, contrast 0 (the recipe is at +4)
}
COTE = 1600


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    source, sortie = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    sortie.mkdir(parents=True, exist_ok=True)
    for nom, debut in VUES.items():
        pef = next(source.glob(f'{debut}-*.PEF'))
        jpeg = subprocess.run(['exiftool', '-b', '-JpgFromRaw', str(pef)], capture_output=True, check=True).stdout
        im = Image.open(io.BytesIO(jpeg)).convert('RGB')
        im.thumbnail((COTE, COTE), Image.LANCZOS)
        im.save(sortie / f'{nom}.jpg', 'JPEG', quality=85, optimize=True)   # Pillow writes no metadata by default
        print(f'{nom}.jpg  ← {pef.name}  {im.size[0]} × {im.size[1]}')


if __name__ == '__main__':
    main()
