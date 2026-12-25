# Licenses and third-party sources

Everything not listed here is the work of Thomas Hammoudi, under [CC BY-NC-SA 4.0](LICENSE), except the photos (views in `vues/`, repository preview image): © Thomas Hammoudi, all rights reserved. The following remain Nikon's: the D40 factory tables decoded in `d40/recettes/v1/nikon.json` (and its copy under `d750/`), kept because the calculations need them, and the texts, glyphs and headers that some patches reuse (see the README, "Legal notes").

## In the repository, under another license

| Files | License | Why |
|---|---|---|
| `d40/emulateur/java/*.java`, `d200/emulateur/java/*.java`, `d40/desassemblage/bd400111.dfr.txt` | **GPL-3.0** ([`d40/emulateur/COPYING`](d40/emulateur/COPYING)) | the emulator is written inside the package of [nikon-firmware-tools](https://github.com/simeonpilgrim/nikon-firmware-tools) (Simeon Pilgrim and the authors of Nikon Hacker) and compiled with its sources, which `d40emu.py --cloner` downloads; the disassembler configuration is derived from that of the D80 in the same project |
| `645d/desassemblage/pfw_deobf.py` | **GPL-2.0** ([`645d/desassemblage/COPYING`](645d/desassemblage/COPYING), file header) | Python rewrite of the "deobfuscate" step of [pfwtool](https://github.com/twang2218/pentax-firmware-tool) (Tao Wang), read in its sources |
| `d750/outils/nx_rendu.py` (functions `nksc` and `rendre`), the layout of the NP3 cards in `d750/outils/picture_control.py` | **MIT** (Copyright (c) 2026 Gerry Needham, text below) | taken from [nikon-picture-control-matcher](https://github.com/gerard662/nikon-picture-control-matcher): launching NX Studio's `SaveProcess` and the `.nksc` sidecar file, reading Flexible Color NP3 files |
| `d40/desassemblage/ghidra_scripts/ResolveUTronSyscallsScript.java` | **Apache 2.0** (file header) | corrected copy of a script from [ghidra-fr60](https://github.com/desrdev/ghidra-fr60) (Darren Thompson), itself derived from Ghidra |


### MIT license of nikon-picture-control-matcher

```
MIT License

Copyright (c) 2026 Gerry Needham

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Outside the repository: to fetch yourself

| Source | Used for | Where | License, conditions |
|---|---|---|---|
| D40 firmware A 1.12 and B 1.11 | building V5 | Nikon: [A 1.12](https://downloadcenter.nikonimglib.com/en/download/fw/6.html), [B 1.11](https://downloadcenter.nikonimglib.com/en/download/fw/119.html) | Nikon's conditions, accepted at download; never redistributed here |
| D750 firmware C 1.15 | study of the USB format (`d750_firmware.py`); not needed to load the recipes | Nikon, download center | same |
| Fujifilm F-Log2 LUTs (Classic Chrome, Classic Neg…) | Classic Chrome and Classic Neg targets | [Fujifilm, F-Log2 LUTs](https://www.fujifilm-x.com/global/support/download/lut/) | Fujifilm's conditions; not redistributed |
| spektrafilm (A. Volpato) | Kodachrome 64 target (3D table) | [github.com/andreavolpato/spektrafilm](https://github.com/andreavolpato/spektrafilm) | GPL-3.0 code, CC BY-SA 4.0 profiles, tables under their own license; credit: "film modeling powered by spektrafilm"; neither the code nor the tables are here |
| agx-emulsion (A. Volpato) | Status A densitometric responses (`kodachrome.py`) | [github.com/andreavolpato/agx-emulsion](https://github.com/andreavolpato/agx-emulsion), commit `e418a25` | GPL-3.0; data read, not copied |
| Tri-X and Portra Lightroom presets | Tri-X and Portra targets | a preset I bought and liked a lot, sold online | commercial product: its look is imitated for a very particular use, the straight-out-of-camera JPEG; no file or code from this preset is redistributed: neither the profile, nor its 3D table, nor the fit of a model on its table. What is published are settings computed from measurements made with these profiles: for Tri-X, the channel mix and the curve deduced from the exports (`d40/recettes/v1/tri-x.json`); for Portra, lightness and hue percentiles from exports of the Portra preset (`d750-seances/portra-esprit.json`, `bases-portra-esprit.json`) |
| camspec database (Jiang, Liu, Gu, Süsstrunk, 2013) | spectral sensitivities of the D40 | "What is the space of spectral sensitivity functions for digital color cameras?", WACV 2013; database on Zenodo (3245883) | CC BY-NC-SA; not copied here |
| Imaging Resource color chart shot with the D750 | D750 sensor → XYZ matrix | Imaging Resource, D750 test bench | measurements published in `d750/recherche/donnees-films/d750-standard-ir.json` (figures only, not the image) |
| Kodak (Tri-X F-4017, Kodachrome E-55) and Ilford (HP5+, FP4+) datasheets | black and white targets, Kodachrome | Kodak Alaris and Ilford sites (links in `films_nb.py`, `kodachrome.py`) | plotted curves published as figures; the PDFs are not here |
| Nikon SDK documents (D5000, Z 50) | format of the Picture Control over USB | public repositories cited in `d750/recherche/d750-picture-control-usb.md` §2; `d750/outils/references.sh` fetches them | marked "Confidential" by Nikon: cited by section, never copied |
| Ghidra, ghidra-fr60, nikon-firmware-tools, libgphoto2, Capstone | disassembly, emulation, PTP codes | links in `d40/NOTES-TECHNIQUES.md` and `d750/outils/references.sh` | their licenses |

## Trademarks

Nikon, D40, D750, Picture Control, Camera Control Pro, Fujifilm, Classic Chrome, Classic Neg, Kodak, Kodachrome, Tri-X, Portra, Ilford, HP5, FP4, Hasselblad, HNCS, Ricoh, GR and Lightroom are trademarks of their owners. This project is not affiliated with any of them; the names of the looks designate the rendering aimed at, not a product.
