# D750: v3 recipes (pass 3, cross-validation on NX Studio)

Produced in November 2026 by `outils/d750_valider_nx.py` (full report: [`recherche/rd-nikon-2026-11-passe3.md`](../../recherche/rd-nikon-2026-11-passe3.md)). **Loaded into C-2 to C-5 in November 2026** (read-back identical to what was sent; blocks read back in [`blocs/`](blocs/), history in [`HISTORIQUE.md`](../d750/HISTORIQUE.md)). The v1, v2 and d750-nx folders are not touched.

Only the recipes that pass the decision rule (written before the measurements, report §3) have a file here: **Classic Chrome (C-2), Classic Neg (C-3), Positive (C-4), Portra 400 (C-5)**. Hasselblad (C-6), HP5+ (C-8) and FP4+ (C-9) **stay as they are in the camera**: no v3 file, no write. Kodachrome (C-1) and Tri-X (C-7) are out of scope (target not on the disk, WB 10,000 K).

The name displayed in the camera is today's, without a version (see [`HISTORIQUE.md`](../d750/HISTORIQUE.md)). The starting recipe of each fit is the one that is loaded: its block `bloc_recette(v1)` is byte-for-byte identical to the `apres_20n_0.bin` in the history (verified for the 7 slots).

## What changes from v1 (settings in points; curve in codes 0 to 255)

| C- | File | Name | Saturation v1 → v3 | Hue v1 → v3 | Curve (difference from v1) | WB to set |
|---|---|---|---|---|---|---|
| 2 | [`usb/classic-chrome-v3.json`](usb/classic-chrome-v3.json) / `.bin` | CLASSIC CHROME | −1 → **−1.25** | −2 → **−3** (limit) | at most 3.4 (mean 1.4) | 5,600 K |
| 3 | [`usb/classic-neg-v3.json`](usb/classic-neg-v3.json) / `.bin` | CLASSIC NEG | 0 → **−1** | 0 → **−0.75** | at most 7.4 (mean 2.6) | 5,600 K |
| 4 | [`usb/positive-v3.json`](usb/positive-v3.json) / `.bin` | POSITIVE | +2 → **+1.75** | −2 → **−3** (limit) | at most 8.1 (mean 3.0) | 5,600 K |
| 5 | [`usb/portra-400-v3.json`](usb/portra-400-v3.json) / `.bin` | PORTRA 400 | +3 → **+2.75** | +2 → **+0.25** | at most 8.7 (mean 3.0) | 5,600 K (U2) |

Standard base, sharpening and clarity unchanged. Contrast and brightness "handled by the curve", like v1. The curve is that of v1 plus 9 offset nodes, then its 20 anchor points (NX and the camera read these points); the difference from v1 includes ~0.3 to 0.7 code from the reduction to 20 points.

Note: Portra's hue goes from +2 to +0.25 (1.75 points less), which is the visible change in this series. The two hues at −3 (Classic Chrome, Positive) are at the camera's limit: the engine would perhaps want more.

## Cross-validation figures (ΔE2000 against the target, held-out scenes, mean of the 7 scenes, each held out once)

Current (v1 in the camera) → fitted without having seen the scene. Median, then p90 in parentheses. Each scene is held out once (3 folds), the fit of the fold using only the other scenes.

| Recipe | Current | Fitted | Mean median gain of the folds | Mean p90 increase of the folds | Losing folds | Decision |
|---|---|---|---|---|---|---|
| Classic Chrome | 2.35 (4.17) | **1.93 (3.80)** | 0.43 | −0.38 | 0 | keep |
| Classic Neg | 4.95 (7.17) | **4.73 (6.52)** | 0.22 (just above the 0.2 threshold) | −0.64 | 0 | keep |
| Positive | 3.38 (5.78) | **2.54 (5.35)** | 0.83 | −0.44 | 0 | keep |
| Portra 400 | 3.78 (6.03) | **2.85 (4.70)** | 0.97 | −1.28 | 0 | keep |
| Hasselblad | 3.08 (5.17) | 2.92 (5.15) | 0.15 | −0.01 | 1 | current recipe |
| HP5+ | 2.28 (6.26) | 2.12 (5.92) | 0.13 | −0.31 | 1 | current recipe |
| FP4+ | 1.58 (6.93) | 1.58 (6.82) | −0.00 | −0.09 | 2 | current recipe |

The detail by fold and by scene is in [`resume.json`](resume.json) and in the report. **These figures are measured in NX Studio, not on a JPEG of these recipes out of the camera**: NX reproduces the camera to within 0.15 to 0.33 ΔE in B&W, but a floor of 1.0 to 1.5 ΔE remains in color (November report, pass 2). The gain is real in NX and likely for the camera, not demonstrated.

## Loading into the camera: commands ready, NOT run

On the Mac connected to the D750, in the folder `Photographie/logiciels/d40-firmware/`. Preconditions (`recherche/d750-picture-control-usb.md` §6): camera on in P, S, A or M, not shooting, USB cable connected, Photos and Image Capture closed, **U1 and U2 must not be using the targeted slot** (otherwise refusal 0x200F: U2 is meant to be on C-5, Portra, according to the v1 README: current state not read back; if so, move it beforehand and put it back afterwards). For each slot: a simulation (writes nothing), then the write with `--remplacer` (the slot is occupied; the old contents are saved first), the read-back happens by itself.

```
# C-2 CLASSIC CHROME
python3 outils/picture_control.py bloc recettes/d750-v3/usb/classic-chrome-v3.json /tmp/d750-C-2.bin   # must print 610 bytes
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/classic-chrome-v3.bin C-2                    # simulation
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/classic-chrome-v3.bin C-2 --ecrire --remplacer
# go back: swift outils/d750_ecrire.swift ecrire sondes/d750/usb/ecriture-2026-10.19/apres_202_0.bin C-2 --ecrire --remplacer

# C-3 CLASSIC NEG
python3 outils/picture_control.py bloc recettes/d750-v3/usb/classic-neg-v3.json /tmp/d750-C-3.bin
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/classic-neg-v3.bin C-3
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/classic-neg-v3.bin C-3 --ecrire --remplacer
# go back: swift outils/d750_ecrire.swift ecrire sondes/d750/usb/ecriture-2026-10.16/apres_203_0.bin C-3 --ecrire --remplacer

# C-4 POSITIVE
python3 outils/picture_control.py bloc recettes/d750-v3/usb/positive-v3.json /tmp/d750-C-4.bin
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/positive-v3.bin C-4
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/positive-v3.bin C-4 --ecrire --remplacer
# go back: swift outils/d750_ecrire.swift ecrire sondes/d750/usb/ecriture-2026-10.16/apres_204_0.bin C-4 --ecrire --remplacer

# C-5 PORTRA 400 (U2 is meant to be on C-5: see the precondition)
python3 outils/picture_control.py bloc recettes/d750-v3/usb/portra-400-v3.json /tmp/d750-C-5.bin
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/portra-400-v3.bin C-5
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/portra-400-v3.bin C-5 --ecrire --remplacer
# go back: swift outils/d750_ecrire.swift ecrire sondes/d750/usb/ecriture-2026-10.17/apres_205_0.bin C-5 --ecrire --remplacer
```

No C-6, C-8, C-9: these three recipes do not change. After loading, check with a photo of the v1 test scene measured by `mesures_reelles.py`, then update the history with `d750_historique.py` (which reads the write logs).

Sha256 of the blocks (first 10 characters): Classic Chrome 14552d6403, Classic Neg 11d2c735fe, Positive 5bf9b2702f, Portra 400 104a75929b.
