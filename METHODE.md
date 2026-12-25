# The method, from one camera to another

This document describes the approach followed on the D40 and the D750, written so that an AI (or a patient person) can replay it on another camera. The two real cases serve as examples, with their files. The working instructions for an AI are in [`AGENTS.md`](AGENTS.md).

The goal: **a straight-out-of-camera JPEG as close as possible to a look you love**, measured, not judged by eye alone.

## 0. What the camera lets you set

Everything starts with an inventory of what can be adjusted, and by which route. Three families, from safest to riskiest:

| Route | Example | What can be changed | Risk |
|---|---|---|---|
| **Menu settings** | Fujifilm recipes, Pentax Custom Image, Ricoh Image Control, Nikon Picture Control set by hand | a few steps (saturation, hue, contrast, sharpness, B&W filter) | none |
| **Settings over USB or by file** | D750 Picture Control through PTP command 0x90CD, `.NCP` files on the card, D40 custom curve (0x90C6) | the same, plus a free curve (257 points on the D750), faster and without typing errors | very low: a user slot, erasable |
| **Firmware** | D40: tables of matrices, curves and hue sectors, preset code | almost everything the image processing chain does | real: a camera that no longer starts |

Sources for this inventory: the manual, the camera menus, the table of USB commands (libgphoto2, the manufacturer's SDK documents, the firmware itself), existing projects (Nikon Hacker, Magic Lantern, Nikon Patch…). Examples: [`d750/recherche/d750-picture-control-usb.md`](d750/recherche/d750-picture-control-usb.md) (exact format of the Picture Control block, read in the firmware), [`d40/CARTE.md`](d40/CARTE.md) (map of the D40 firmware).

**Rule**: take the least risky route that is sufficient. The D750 was never modified; the D40 had no other route for colors (its Custom mode sets only three saturation steps and a curve).

## 1. Choosing the targets

A target is a function: scene color → rendered color. You must be able to compute it for any color. The possible sources, all used here:

| Source | What you get from it | Examples |
|---|---|---|
| **RAW + JPEG pairs from another camera** | a model of the rendering (matrix, curve, per-hue correction) fitted on thousands of zones | Hasselblad X2D (HNCS), Ricoh GR III (Positive), Fujifilm X-T4 (Classic Chrome): [`d40/outils/rendus.py`](d40/outils/rendus.py), results in [`d40/recettes/mesures/`](d40/recettes/mesures/) |
| **Official LUTs** | the rendering itself, in 3D | Fujifilm F-Log2 LUTs for Classic Chrome and Classic Neg ([`d750/outils/fuji_lut.py`](d750/outils/fuji_lut.py); the LUTs are downloaded from Fujifilm) |
| **Analyzed Lightroom settings** | a profile or preset applied to RAW files, exported, then measured on the RAW + export pairs | Tri-X and Portra from commercial profiles ([`d40/outils/films_nb.py`](d40/outils/films_nb.py) `paires`, [`d750/outils/d750_cibles.py`](d750/outils/d750_cibles.py)); the computed setting is published, never the profile |
| **Scans of your own films** | the tonality you really love (lightness percentiles, color cast of the neutrals) | "Portra spirit": colors of a profile pulled toward my Portra 400 scans; tonality of my HP5 scans |
| **Film datasheets** | spectral sensitivity, characteristic curve, dyes | Tri-X (Kodak F-4017), HP5+ and FP4+ (Ilford), Kodachrome (Kodak E-55): [`d40/outils/films_nb.py`](d40/outils/films_nb.py), [`d750/outils/kodachrome.py`](d750/outils/kodachrome.py), extraction of the curves from vector PDFs by [`d750/outils/fiches_vectorielles.py`](d750/outils/fiches_vectorielles.py) |
| **Film simulators** | a complete spectral target, inter-layer effects included | spektrafilm for Kodachrome 64 ([`d750/outils/d750_spektrafilm.py`](d750/outils/d750_spektrafilm.py)) |

To note for each target: where it comes from, its license, and what it assumes (gray anchoring, light). Two targets for the same look can differ: the Classic Chrome of the X-T4 JPEGs and that of the Fujifilm LUT are 3.9 ΔE apart. Choose, and say so.

## 2. Measuring the scene

What is compared are colors of **the real scene** as rendered by the camera and by the target. The scene is read from the RAW of the same photo:

1. **Linear RAW**: black subtracted, as a fraction of full scale, white balance of the shot ([`d750/outils/d750_blocs.py`](d750/outils/d750_blocs.py), `rawpy`).
2. **Sensor → XYZ**: a matrix fitted on a color chart photographed by the same model (D750: Imaging Resource chart, 164 patches, then an order-2 root polynomial for less bias on greens), or computed from the sensor's spectral sensitivities (D40: camspec database, Jiang et al. 2013, [`d40/outils/matrices_spectrales.py`](d40/outils/matrices_spectrales.py)).
3. **Exposure scale**: where 18% gray falls (D750: 8.5% of full scale); this is what makes it possible to render the scene with the target's curve.
4. **Uniform zones**: the JPEG is registered to the RAW (common SIFT points + RANSAC, radial distortion), then cut into blocks (24 × 24 px on the D750); blocks that are uniform on both sides and not clipped are kept. Thousands of blocks per shot, shot by shot.

## 3. ΔE2000

The difference between two colors as the eye perceives it (CIE 2000): 0 = identical. Reference points: under 1 invisible; 1 to 2 visible side by side to a trained eye; 2 to 3 visible side by side; 3 to 5 visible to everyone, same family of look; above 5, a different look.

Always give **the median** (the typical zone) and **the p90** (the 10% most difficult zones, often the most vivid colors), over three equally weighted sets: varied scenes, skin, a color chart. And always separate **predicted** (computed by the camera model) from **measured** (JPEG that really came out of the camera).

## 4. Modeling the camera

To compute a setting, you have to know what the camera does with each setting. Measure it, do not assume it:

- **Driven test session** (D750): the computer writes a test setting to a slot, triggers the shutter, fetches NEF + JPEG, and starts again; 47 settings in one session, without touching the camera ([`d750/outils/d750_seance.py`](d750/outils/d750_seance.py) + [`d750_seance.swift`](d750/outils/d750_seance.swift)). Several scenes (vivid colors, skin, mixed light), fixed ISO and white balance.
- **Fit a model** on these pairs: on the D750, a 3 × 3 matrix, then the same curve on R, G and B, then chroma gain and rotation; the custom curve applies afterwards, on luma only ([`d750/outils/d750_modele.py`](d750/outils/d750_modele.py), [`d750_analyse.py`](d750/outils/d750_analyse.py)). This model reproduces the JPEG to within a median ΔE of 0.7 to 1.3.
- **Read the firmware** when it is accessible (D40): curves, matrices and tables decoded then verified by re-encoding them byte for byte ([`d40/outils/courbes.py`](d40/outils/courbes.py)), JPEG simulator from the NEF ([`d40/outils/simulateur.py`](d40/outils/simulateur.py)), probes: a "data-only" firmware that changes a table in a recognizable way, photographed, to establish what each table does.
- **Challenge every hypothesis**: does an identity curve give back the base? Does the model predict a real setting it has never seen? Note each fact with its level of proof: verified, probable, hypothesis.

## 5. Computing the recipe

For each look: search, within what the format allows, for the setting that minimizes the median ΔE2000 (and holds the p90) between the predicted rendering and the target, over the three sets. On the D750: base, saturation and hue steps, B&W filter, 257-point curve, white balance ([`d750_analyse.py`](d750/outils/d750_analyse.py) `bases`, `nb`, `balance`, `recettes`). On the D40: matrices per white balance, 12-bit curve, 16 hue sectors, YCbCr matrix ([`d40/outils/recettes_v1.py`](d40/outils/recettes_v1.py), [`preglages_v1.py`](d40/outils/preglages_v1.py)).

Keep some of the images aside for validation. For each recipe, write down the predicted difference and what prevents it from coming down (a limit of the format is not a calculation error).

## 6. The loop on the camera

1. **Simulate** the write first: the tool says what it would send, touches nothing ([`d750_ecrire.swift`](d750/outils/d750_ecrire.swift) without `--ecrire`; on the D40, the emulator, [`d40/emulateur/`](d40/emulateur/README.md)).
2. **Save before writing** (the previous contents of the slot), **write**, **read back** and compare with what was sent, byte by byte.
3. **Keep the history**: what is in each slot, since when, and the previous block to be able to go back ([`d750_historique.py`](d750/outils/d750_historique.py)). Before a new batch, read the camera again and stop if it differs from the history.
4. **Photograph** the loaded recipes (control session: [`d750_lot_v2.sh`](d750/outils/d750_lot_v2.sh)) and **measure** the JPEG against the target ([`d750/outils/mesures_reelles.py`](d750/outils/mesures_reelles.py)).
5. If the measurement departs from the prediction (criterion set beforehand: 0.5 ΔE; on the D750, at the October 2026 reshoot, six recipes out of nine are within 0.7 of their prediction, seven out of nine if the prediction is redone on the photographed scene), find out why before correcting: on the D750, Tri-X was off because at 10,000 K the camera applies white balance gains other than the computed ones; v2 is redone on the gains read in the NEF (once loaded, it measures 1.2 against a predicted 0.3).
6. Repeat until the measurement follows the prediction; only then announce figures.

## 7. Firmware, when there is no other route

What the D40 required, in order (details: [`d40/README.md`](d40/README.md), [`d40/CARTE.md`](d40/CARTE.md)):

1. **The official file**: downloaded from the manufacturer; encrypted or not? Checksum (D40: final CRC16 XMODEM), signature, exact size, what the update rewrites and what it never touches.
2. **The map**: disassembly (Ghidra, processor extension, symbol scripts), one fact per line with its proof and confidence level, regenerable from scratch ([`d40/desassemblage/`](d40/desassemblage/)).
3. **The emulator**: run the real firmware on the computer (startup, menus, buttons, screenshots) to try each patch before flashing; a battery of scenarios replayed at every modification.
4. **Data before code**: change tables (texts, colors, curves, matrices) before adding a hook; a minimal hook, as close as possible to the place where the firmware makes its choice, without changing what it stores in the RAW.
5. **Recovery**: know before flashing what makes it possible to go back. On the D40, a failed B firmware can be reflashed; an A firmware that no longer starts cannot: the A patch is dormant by default and activated only by B.
6. **A verifiable patch**: applied to the official file, original bytes verified, result byte-for-byte identical to what was tested ([`d40/patch.py`](d40/patch.py), [`d40/fabriquer_v5.py`](d40/fabriquer_v5.py)).

## 8. Saying what is measured

A single table: look, camera, median, p90, measured or predicted, number of shots, target. The caveats next to it (few shots, a single light, targets that disagree, uniform zones only). Example: [`d750/recherche/resultats-mesures.md`](d750/recherche/resultats-mesures.md).
