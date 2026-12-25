# Nikon D750: nine Picture Controls computed and loaded over USB

The firmware is not touched. Through the USB command that Nikon provides for Camera Control Pro (PTP `0x90CD` SetPicCtrlData), the D750 accepts a complete Picture Control in its slots C-1 to C-9: a base, steps, a name, and a 257-point custom curve. This folder contains the tools that drive it from a Mac, the analysis that measured what each setting does, and the nine recipes that come out of it.

| C- | Name in the camera | Base | Saturation, hue / filter | White balance | Recipe |
|---|---|---|---|---|---|
| 1 | KODACHROME | Standard | −1, −3 | **6,250 K**, to be set by hand (preset d-1) | [`kodachrome-v2.json`](recettes/d750-v1/usb/kodachrome-v2.json) |
| 2 | CLASSIC CHROME | Standard | −1.25, −3 | 5,600 K | [`classic-chrome-v3.json`](recettes/d750-v3/usb/classic-chrome-v3.json) (v3; v1: [`classic-chrome-v1.json`](recettes/d750-v1/usb/classic-chrome-v1.json)) |
| 3 | CLASSIC NEG | Standard | −1, −0.75 | 5,600 K | [`classic-neg-v3.json`](recettes/d750-v3/usb/classic-neg-v3.json) (v3; v1: [`classic-neg-v1.json`](recettes/d750-v1/usb/classic-neg-v1.json)) |
| 4 | POSITIVE | Standard | +1.75, −3 | 5,600 K | [`positive-v3.json`](recettes/d750-v3/usb/positive-v3.json) (v3; v1: [`positive-v1.json`](recettes/d750-v1/usb/positive-v1.json)) |
| 5 | PORTRA 400 | Standard | +2.75, +0.25 | **5,600 K**, in U2 | [`portra-400-v3.json`](recettes/d750-v3/usb/portra-400-v3.json) (v3; v2: [`portra-400-v2.json`](recettes/d750-v1/usb/portra-400-v2.json)) |
| 6 | HASSELBLAD | Standard | +1, −3 | 5,600 K | [`hasselblad-v1.json`](recettes/d750-v1/usb/hasselblad-v1.json) |
| 7 | TRI-X | Monochrome | no filter | **10,000 K**, in U1 | [`tri-x.json`](recettes/d750-v2/usb/tri-x.json) (Tri-X v2, [`recettes/d750-v2/`](recettes/d750-v2/README.md); v1: [`tri-x-v1.json`](recettes/d750-v1/usb/tri-x-v1.json)) |
| 8 | HP5+ | Monochrome | no filter | 5,600 K | [`hp5-v1.json`](recettes/d750-v1/usb/hp5-v1.json) |
| 9 | FP4+ | Monochrome | no filter | 5,600 K | [`fp4-v1.json`](recettes/d750-v1/usb/fp4-v1.json) |

All of them: contrast and brightness handled by the curve, Active D-Lighting off, sRGB color space. The exact blocks as read back from the camera after writing are in [`recettes/d750-v1/blocs/`](recettes/d750-v1/blocs/) and, for Tri-X v2, [`recettes/d750-v2/blocs/`](recettes/d750-v2/blocs/), for the four v3 ones, [`recettes/d750-v3/blocs/`](recettes/d750-v3/blocs/) (byte-for-byte identical to what `picture_control.py bloc` builds from the `.json` files). Predicted differences and details: [`recettes/d750-v1/README.md`](recettes/d750-v1/README.md); measured differences (October 2026 control batch): [`recherche/resultats-mesures.md`](recherche/resultats-mesures.md).

> **White balance is part of the recipe: always in Kelvin, never Auto.** Kodachrome **6,250 K**, Tri-X **10,000 K**, all the others **5,600 K**. A Picture Control does not store the white balance, and each recipe was computed for a given temperature: in Auto, the camera shifts the colors with every photo and the look no longer resembles its target (through the window, handheld in Auto, Kodachrome was at ΔE 10; on a tripod at 6,250 K, at 4.1: images in [`../README.md`](../README.md), "What it does").

Tri-X and Portra keep their white balance in user modes U1 and U2; for Kodachrome, it has to be set (preset d-1).

## Requirements

- A Mac, Swift (`xcode-select --install`); the tools talk to the camera through ImageCaptureCore, with nothing else to install.
- Python 3.10 or later, `pip install -r ../requirements.txt` (to build the blocks: nothing beyond the standard library); `exiftool` to sort the sessions (`brew install exiftool`).
- D750 on firmware C 1.15 (this is the one that was read; 1.10 has the same logic, [`recherche/d750-picture-control-usb.md`](recherche/d750-picture-control-usb.md) §7).
- Camera switched on, USB cable, mode P, S, A or M, **not while shooting and not in U1 / U2** (otherwise refusal `0x2019` or `0x200F`), Photos and Image Capture closed.

## The simplest way: from the memory card, without a computer

The nine recipes also exist as files `PICCON01.NP2` to `PICCON09.NP2`, taken from the blocks read back from the camera, with the same precision as over USB (quarter steps, clarity, byte-exact curve): copy them into `NIKON/CUSTOMPC/` on the card in slot 1, then Manage Picture Control › Load/save › Copy to camera. Files, white balance for each look and state of the tests: [`recettes/carte/README.md`](recettes/carte/README.md).

## Loading the nine recipes over USB

From the root of the repository (zsh or bash):

```
while read n nom; do
  python3 d750/outils/picture_control.py bloc d750/recettes/$nom.json /tmp/d750-C$n.bin
  swift d750/outils/d750_ecrire.swift ecrire /tmp/d750-C$n.bin C-$n            # simulation: nothing is written
done <<FIN
1 d750-v1/usb/kodachrome-v2
2 d750-v3/usb/classic-chrome-v3
3 d750-v3/usb/classic-neg-v3
4 d750-v3/usb/positive-v3
5 d750-v3/usb/portra-400-v3
6 d750-v1/usb/hasselblad-v1
7 d750-v2/usb/tri-x
8 d750-v1/usb/hp5-v1
9 d750-v1/usb/fp4-v1
FIN
```

If the nine simulations are clean, run the loop again adding `--ecrire` to the `swift` line (and `--remplacer` for a slot that is already occupied: the simulation reports it; the old contents are saved first). The tool reads each slot back after writing and compares it with what was sent. Each run leaves a log in `d750/sondes/d750/usb/ecriture-<date>/` (outside git): previous contents, block sent, contents read back. To go back: `swift d750/outils/d750_ecrire.swift ecrire <folder>/avant_20n_0.bin C-n --ecrire --remplacer`, or to erase: `… effacer C-n --ecrire`, or the camera menu.

Then, in the camera:
- **U1**: C-7 TRI-X, white balance 10,000 K; **U2**: C-5 PORTRA 400, white balance 5,600 K (Setup menu › Save user settings);
- check: Photo Shooting menu › Set Picture Control: C-1 to C-9 carry the names in the table.

## White balance: presets d-1 to d-6

The D750 has six manual white balance presets (d-1 to d-6). Over USB, their **comments** can be written (properties `0xD021` to `0xD024`, `0xD038`, `0xD039`), their **values** cannot (read-only; `0x90C9` SetPreWBData is not documented). On my camera: d-1 "KODACHROME 6250K", d-2 "TRI-X 10000K", d-3 "PORTRA 400 5600K". The value is loaded through the menu: take a photo at the right temperature (K mode), then White balance › Preset manual › choose the preset › Select picture. Details: [`recherche/d750-picture-control-usb.md`](recherche/d750-picture-control-usb.md) §10.

## Redoing the recipes for yourself (test sessions)

This is the loop from [`../METHODE.md`](../METHODE.md), automated:

1. **Prepare**: tripod, fixed scene (varied colors; one session on a face for skin), M mode, fixed ISO, manual focus, white balance in K mode, Active D-Lighting off, NEF + JPEG fine, neither U1 nor U2.
2. **Plan**: `python3 d750/outils/d750_seance.py plan <workdir>/lot1` writes `plan.json` and one block per shot (the seven bases, the saturation, hue and contrast steps, test curves; `--lot portrait`, `--lot complement`, `--lot v1`, `--lot v2-<K>` for the other batches).
3. **Session**: `swift d750/outils/d750_seance.swift <workdir>/lot1 --simulation`, then without `--simulation`. For each shot: block written to C-9, activated, shutter triggered, NEF and JPEG fetched; at the end, C-9 and the active Picture Control are put back as before. `--kelvin N` sets the temperature for the session; `--depuis N` resumes after an interruption. If C-9 already contains a Picture Control that is not a session shot (which is the case once the nine recipes are loaded), the tool stops: add `--remplacer`, and it saves it in `avant_c9.bin` and restores it at the end. When resuming (`--depuis N`), the tool reads the original contents from `avant_c9.bin` instead of rewriting it: C-9 does return to its starting state.
4. **Sort**: `python3 d750/outils/d750_seance.py ranger <workdir>/lot1` files each image according to the Picture Control name recorded inside it (the NEF arrives a few seconds after the JPEG).
5. **Analyze**: extraction of uniform blocks, camera model, best bases, black and white, white balance, validation, recipes: commands in [`recherche/d750-analyse-seances.md`](recherche/d750-analyse-seances.md) §8 (`d750_blocs.py`, `d750_analyse.py`), to be run from `d750/` and with output written outside the repository (`blocs/`, `res/`). They assume the author's five batches (`lot1` to `lot5`, lenses and vignetting: top of `d750_analyse.py`): for other scenes or other lenses, adapt these constants. The results of my sessions (`modele.json`, `bases.json`, `nb.json`, `balance.json`, `validation.json`) are in [`recherche/donnees-films/d750-seances/`](recherche/donnees-films/d750-seances/): the recipes can be rebuilt from them without the images.
6. **Check**: load, photograph the loaded recipes, measure (`mesures_reelles.py`, written for the author's test batches: `images/…` paths and v1 recipes at the top of the file, to be adapted). The control batch [`outils/d750_lot_v2.sh`](outils/d750_lot_v2.sh) chains everything: reads C-1 to C-9 again and stops if the camera differs from the history, loads Tri-X v2, then six passes at six temperatures (19 shots). Protocol: [`recettes/d750-v2/README.md`](recettes/d750-v2/README.md).

Keeping your camera's history: `python3 d750/outils/d750_historique.py` rebuilds `recettes/d750/HISTORIQUE.md` from the write logs (the one in the repository is that of my camera); `--comparer <reading>` checks a reading of the camera (`swift d750/outils/d750_ptp.swift <folder>`, read-only) against the history.

Targets that are not in the repository (see [`../LICENCES-TIERS.md`](../LICENCES-TIERS.md)): Fujifilm F-Log2 LUTs (folder `fuji-lut/` at the root of `d750/`), Status A responses from agx-emulsion (header of [`outils/kodachrome.py`](outils/kodachrome.py)), spektrafilm's Kodachrome table (variable `D750_SPEKTRAFILM`, [`outils/d750_spektrafilm.py`](outils/d750_spektrafilm.py)), Lightroom profiles for Tri-X and Portra (variable `D750_LOOKS`).

## Re-fitting the recipes on Nikon's own rendering (NX Studio), November 2026

NX Studio, Nikon's free software, contains the engine that makes the camera's JPEGs. Its `SaveProcess` program can be launched without an interface: it develops a NEF in 2 to 3 s (`outils/nx_rendu.py`, method taken from [gerard662/nikon-picture-control-matcher](https://github.com/gerard662/nikon-picture-control-matcher), MIT). A Picture Control can therefore be tried on NEFs already taken, without the camera.

- **It reproduces the D750's JPEG**: from 0.35 to 1.07 median ΔE2000 depending on the scene, over 7 sessions (the home-made camera model, `d750_modele.py`, is at 0.7 to 1.3). The only difference: it does not apply the camera's vignette control; the measurement removes it (radial gain), or `rendre(..., vignetage=N)` adjusts it. Details: [`recherche/rd-nikon-2026-11-formats-nx.md`](recherche/rd-nikon-2026-11-formats-nx.md).
- **The Picture Control being tried goes in as NP2** (`picture_control.py`, `ecrire_np2`), in the sidecar file that NX Studio reads (`.nksc`, setting `SavedPicConProcess=1`): the rendering is then identical to that of the same setting read back from the NEF (0.0 code difference). The NCP, on the other hand, departs from it by a little over one code. The NP2 written here has only been validated by NX Studio.
- **The recipes**: `outils/d750_ajuster_nx.py` fits saturation, hue (to the quarter step) and curve on real NX renderings; `outils/d750_valider_nx.py` redoes it by cross-validation over 7 scenes already photographed (each scene held out in turn) and keeps a new recipe only if it does better on the held-out scenes. Four pass: Classic Chrome (2.35 → 1.93), Classic Neg (4.95 → 4.73), Positive (3.38 → 2.54), Portra 400 (3.78 → 2.85), median ΔE2000 against the target in NX. Hasselblad, HP5+ and FP4+ do not gain enough and stay at v1. Written to C-2 to C-5 on November 19, 2026: [`recettes/d750-v3/`](recettes/d750-v3/README.md), [`recherche/rd-nikon-2026-11-passe3.md`](recherche/rd-nikon-2026-11-passe3.md).

Requirements: NX Studio (`brew install --cask nx-studio` on Mac) and the dependencies in [`../requirements.txt`](../requirements.txt). Command-line `SaveProcess` is not an official Nikon feature: an NX Studio update may break it.

## The tools

| Tool | Role | Writes to the camera? |
|---|---|---|
| `picture_control.py` | NCP / NP2 files; `ptp` decodes a block that was read; `bloc` builds a block from a `.json` recipe (refuses any value outside the camera's ranges); `--self-test` | no |
| `d750_ptp.swift` | read-only probe: DeviceInfo, properties, C-1 to C-9, capabilities | no |
| `d750_ecrire.swift` | write, erase, activate a custom Picture Control; simulation by default, `--ecrire` to write | yes, C-1 to C-9 only |
| `d750_seance.py` + `d750_seance.swift` | driven test sessions (plan, shooting, transfer, sorting) | C-9, put back as before |
| `d750_lot_v2.sh` | control batch no. 2 | C-7 (Tri-X v2) and C-9 |
| `d750_historique.py` | history of C-1 to C-9 and comparison with a reading | no |
| `d750_carte.py` | the nine Picture Controls as `.NP2` for the memory card, from the blocks read back from the camera, read again and compared; `--self-test` | no |
| `d750_blocs.py`, `d750_modele.py`, `d750_analyse.py`, `d750_cibles.py`, `d750_figures.py`, `d750_comparer.py`, `d750_leviers.py`, `d750_standard.py` | session analysis, camera model, targets, recipes | no |
| `mesures_reelles.py` | real differences: camera JPEG against the target | no |
| `kodachrome.py`, `d750_spektrafilm.py`, `films_nb.py`, `fiches_vectorielles.py`, `fuji_lut.py`, `dcp.py`, `matrices_spectrales.py` | targets: Kodak and Ilford datasheets, spektrafilm, Fujifilm LUTs, DNG profiles | no |
| `d750_firmware.py`, `references.sh` | open the official firmware (decryption, CRC, PTP table, disassembly) and fetch the third-party references, for study only | no |
| `raw_lineaire.swift` | develop a RAW (NEF, RAF…) to linear sRGB with the macOS decoder, as a "scene" reference | no |

The exact format of the block (byte by byte, accepted ranges, writing rules, response codes) and the proof of each point: [`recherche/d750-picture-control-usb.md`](recherche/d750-picture-control-usb.md).
