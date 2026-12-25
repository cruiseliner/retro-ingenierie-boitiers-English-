# Nikon R&D, November 2026, pass 3: cross-validating the D750 recipes before loading them

Follows [`rd-nikon-2026-11-ajustement-nx.md`](rd-nikon-2026-11-ajustement-nx.md) (pass 2, NP2) and [`rd-nikon-2026-11-formats-nx.md`](rd-nikon-2026-11-formats-nx.md). Thomas's decision: load the improved recipes into the camera, **without new shots**, validating them with the RAWs already on disk. Code: [`outils/d750_valider_nx.py`](../outils/d750_valider_nx.py) (new; `d750_ajuster_nx.py`, `nx_rendu.py` and `picture_control.py` are not modified). Outputs: [`recettes/d750-v3/`](../recettes/d750-v3/README.md). Nothing was loaded, published, committed or flashed; no command was sent to the camera. Statuses: **measured** = came out of a calculation in this session; **hypothesis** = not tested.

## In brief
- **Loaded afterwards**: the four v3 recipes were written to C-2 to C-5 in November 2026 (read-back identical to what was sent, `recettes/d750/HISTORIQUE.md`).
- **Four recipes change, three stay.** Classic Chrome, Classic Neg, Positive and Portra 400 pass the decision rule (written before the measurements, §3). Hasselblad, HP5+ and FP4+ do not: **no change in the camera** for C-6, C-8, C-9.
- On the held-out scenes (median ΔE2000 against the target, mean of the 7 scenes), current → fitted: Classic Chrome 2.35 → 1.93, Classic Neg 4.95 → 4.73 (borderline: gain 0.22 for a threshold of 0.2), Positive 3.38 → 2.54, Portra 3.78 → 2.85. The p90 goes down for all four.
- The figure is measured **in NX Studio**, not on a JPEG out of the camera with these recipes (limits, §6).
- Loading commands ready for C-2, C-3, C-4, C-5 (§7), **not run**.

## 1. Scenes
One scene = one NEF per place and light, with its camera JPEG (needed for the per-NEF radial gain, as before) and its uniform 24 px blocks (same mask as `mesures_reelles.py` / `d750_analyse.py`, radius < 0.7 at 28 mm). The NEF is developed by NX with the recipe imposed as an NP2 (`SavedPicConProcess=1`), so the recipe of the original NEF does not matter. Target computed from the scene read in the same NEF, as in pass 2. **Seven scenes retained** (blocks retained, share of the blocks, NX as is against the camera JPEG, radial gain removed, median):

| Scene (identifier) | Shot (EXIF) | Blocks (share) | NX / JPEG |
|---|---|---|---|
| guitares | guitar room, October session (batch 1): 28 mm, f/1.8, 1/160 s, ISO 1800 | 14,686 (23%) | 1.73 |
| portrait | October session (batch 2): 28 mm, f/1.8, 1/160 s, ISO 200 | 18,592 (29%) | 1.21 |
| bibliotheque-soir | library, October session (batch 4): 28 mm, f/5.6, 1/10 s, ISO 200 | 5,568 (9%) | 0.79 |
| pedalier | crankset, v1 test = batch 3: 135 mm without CPU, f/4, 1/10 s, ISO 200 (shot 01 CLASSIC CHROME V1, blocks common to the 11 shots) | 5,212 (8%) | 0.94 |
| bibliotheque-jour | library, October v2 test (`2026-10-test-v2-bibliotheque`, shot 01 BASE STANDARD): 28 mm, f/5.6, 1/20 s, ISO 200 | 7,148 (11%) | 1.21 |
| exterieur | outdoors, October (shot 08 CLASSIC CHROME): 28 mm, f/8, 1/250 s, ISO 200, Auto WB | 7,763 (12%) | 0.92 |
| fenetre | window, October (shot 01 BASE STANDARD): 50 mm, f/5.6, 1/1000 s, ISO 200, vertical; blocks of the open casement only (x 0.04 to 0.66, y 0.33 to 0.86 of the recorded JPEG: the upper pane, with reflections, is excluded as the notes of the series say), radius < 0.6 | 4,741 (7%) | 0.93 |

The identifiers "soir" (evening) and "jour" (day) are only session labels: the light was not measured (EXIF: 1/10 s against 1/20 s at the same aperture and ISO). The two libraries are the same place: they are held out **together** (a single fold) so that no book leaks from training to the held-out set. The blocks are not balanced (guitares + portrait = 52% of the blocks): the acceptance criterion gives each scene the same weight, but the normal equations of the Gauss-Newton step weight by block; I did not try another weighting. Portrait and window have a low median chroma (4.9 and 4.5 against 16 for the crankset).

**Excluded**:
- `2026-10-seance-complement` (batch 5): same library, same session as batch 4 (same EXIF settings); no BASE STANDARD shot, the scene is the same.
- `2026-10-seance-pedalier` (batch 3): same crankset as the v1 test (already counted).
- `2026-10-test-v2` (5600/…): same library and same session as `test-v2-bibliotheque` (slightly different framing), already counted once.
- `portra-paires/`: according to its LISEZMOI, the JPEGs are Adobe Camera Raw exports (look of the purchased preset), not camera JPEGs: no radial gain possible "as before", and they are face photos from the same series.
- Batch 1 exists (`seance-scene-interieur`): retained (guitares).

Choice for the outdoor shot: the balance is that of the NEF (Auto WB, daylight), **without bringing it back to 5,600 K**: NX develops with the NEF's balance, so the target must start from the same scene (the convention of the v1 test, bringing back to 5,600 K, does not apply here). The window (50 mm) has no vignetting model in the analysis: radius limited to 0.6 so that the radial gain absorbs what remains.

## 2. Procedure (differences from pass 2)
Same measurement chain as pass 2 (NX render from an NP2, blocks, per-NEF radial gain, ΔE2000 against the target, `d750_ajuster_nx.Banc` reused), same criterion (median + ½ p90, mean over the training scenes), same weights, same 9 curve nodes, saturation and hue in quarter points. Starting point = the recipe **loaded today** (the `d750-v1/usb/…json` files; their block is identical byte for byte to the `apres_20n_0.bin` of the history for C-2, 3, 4, 5, 6, 8, 9: verified).

To stay within ~900 renders (763 used), the procedure is **lighter than that of pass 2**:
- **a single Gauss-Newton step** (step search 1 / 0.6 / 0.3; step 1 was retained in all the folds and in all the complete fits), instead of two iterations;
- **no screening of base or filter** (Standard and "none" remained first in passes 1 and 2);
- the Jacobian (finite differences on real NX renders) is computed **only once** at the starting point on the 7 scenes; its rows for one scene do not depend on the fold, each fold takes those of its training scenes. This makes 112 renders per color recipe (98 in B&W), instead of ~400.

What is validated is this procedure; the candidate recipe is the same procedure on the 7 scenes.

## 3. Decision rule (written before the measurements, `d750_valider_nx.py`, constants `SEUIL_MEDIANE`, `SEUIL_P90`, `PERTES_MAX`)
Three folds, each scene held out exactly once: {guitares, exterieur}, {portrait, pedalier}, {bibliotheque-soir, bibliotheque-jour, fenetre}. Median and p90 of a fold = mean, over its held-out scenes, of each scene's median and p90. The **recipe fitted on all the scenes is kept** only if:
1. the median goes down by at least **0.2 ΔE on average over the folds**;
2. the p90 does not go up by more than **0.3 on average over the folds**;
3. the median goes up (a loss) in **one fold at most**.
Otherwise, **no change in the camera**. Interpretation fixed before the measurements: "p90 on average over the folds"; on a stricter reading (a single fold whose p90 goes up by more than 0.3), the verdict changes for none of the four recipes kept (the maximum rise of a fold is negative there); the strict reading would exclude HP5+ (fold 2: +0.34), already refused.

## 4. Results (ΔE2000 against the target; held-out scenes)

| Recipe | Current: median (p90) | Fitted: median (p90) | Median gain (mean of folds) | p90 rise (mean of folds) | Folds with a loss | Decision |
|---|---|---|---|---|---|---|
| Classic Chrome (C-2) | 2.35 (4.17) | **1.93 (3.80)** | 0.43 | −0.38 | 0 | **keep the new one** |
| Classic Neg (C-3) | 4.95 (7.17) | **4.73 (6.52)** | 0.22 | −0.64 | 0 | **keep the new one** (just) |
| Positive (C-4) | 3.38 (5.78) | **2.54 (5.35)** | 0.83 | −0.44 | 0 | **keep the new one** |
| Portra 400 (C-5) | 3.78 (6.03) | **2.85 (4.70)** | 0.97 | −1.28 | 0 | **keep the new one** |
| Hasselblad (C-6) | 3.08 (5.17) | 2.92 (5.15) | 0.15 | −0.01 | 1 | current recipe (gain < 0.2) |
| HP5+ (C-8) | 2.28 (6.26) | 2.12 (5.92) | 0.13 | −0.31 | 1 | current recipe (gain < 0.2) |
| FP4+ (C-9) | 1.58 (6.93) | 1.58 (6.82) | −0.00 | −0.09 | 2 | current recipe (two folds with a loss) |

(Median and p90 = mean of the 7 scenes, each held out once, fold fitted without it.)

Per fold (mean of the fold's held-out scenes: current median → fitted; p90 in parentheses; then median gain and change in p90):

| Recipe | Fold 1 (guitares, exterieur) | Fold 2 (portrait, pedalier) | Fold 3 (2 libraries, fenetre) |
|---|---|---|---|
| Classic Chrome | 2.75 → 2.40 (p90 4.80 → 4.30); Δ 0.35, p90 −0.49 | 1.63 → 1.10 (p90 2.77 → 2.49); Δ 0.53, p90 −0.28 | 2.56 → 2.16 (p90 4.68 → 4.33); Δ 0.40, p90 −0.35 |
| Classic Neg | 4.60 → 4.43 (p90 5.97 → 5.76); Δ 0.18, p90 −0.21 | 4.76 → 4.53 (p90 8.40 → 7.43); Δ 0.23, p90 −0.97 | 5.32 → 5.07 (p90 7.15 → 6.41); Δ 0.25, p90 −0.74 |
| Positive | 4.02 → 3.58 (p90 6.90 → 6.72); Δ 0.44, p90 −0.19 | 3.35 → 2.17 (p90 4.59 → 3.87); Δ 1.17, p90 −0.72 | 2.98 → 2.08 (p90 5.83 → 5.42); Δ 0.90, p90 −0.41 |
| Hasselblad | 3.80 → 3.82 (p90 6.39 → 6.53); Δ -0.02, p90 +0.14 | 2.02 → 1.70 (p90 4.32 → 4.20); Δ 0.32, p90 −0.12 | 3.30 → 3.14 (p90 4.92 → 4.87); Δ 0.15, p90 −0.04 |
| Portra 400 | 3.68 → 2.60 (p90 5.04 → 3.75); Δ 1.08, p90 −1.29 | 3.77 → 2.67 (p90 5.78 → 4.83); Δ 1.10, p90 −0.94 | 3.85 → 3.13 (p90 6.84 → 5.25); Δ 0.72, p90 −1.59 |
| HP5+ | 1.58 → 1.58 (p90 3.42 → 2.72); Δ -0.01, p90 −0.70 | 2.93 → 2.82 (p90 8.96 → 9.30); Δ 0.11, p90 +0.34 | 2.31 → 2.02 (p90 6.36 → 5.79); Δ 0.29, p90 −0.57 |
| FP4+ | 1.56 → 1.30 (p90 4.28 → 4.36); Δ 0.27, p90 +0.08 | 1.48 → 1.74 (p90 9.45 → 9.31); Δ -0.26, p90 −0.14 | 1.66 → 1.67 (p90 7.02 → 6.80); Δ -0.01, p90 −0.22 |

Median per held-out scene, current → fitted:

| Scene | Classic Chrome | Classic Neg | Positive | Hasselblad | Portra 400 | HP5+ | FP4+ |
|---|---|---|---|---|---|---|---|
| guitares | 2.47 → 2.13 | 4.81 → 5.20 | 2.75 → 2.17 | 1.42 → 1.46 | 4.34 → 2.93 | 1.68 → 1.77 | 2.49 → 2.16 |
| portrait | 1.25 → 0.84 | 5.40 → 5.06 | 3.31 → 2.07 | 2.70 → 2.27 | 4.65 → 3.69 | 3.39 → 3.43 | 0.72 → 0.79 |
| bibliotheque-soir | 1.51 → 1.30 | 4.81 → 4.88 | 2.78 → 1.76 | 2.79 → 2.71 | 3.22 → 3.03 | 3.29 → 3.29 | 2.94 → 3.38 |
| pedalier | 2.00 → 1.36 | 4.12 → 4.00 | 3.39 → 2.28 | 1.34 → 1.14 | 2.89 → 1.65 | 2.47 → 2.22 | 2.23 → 2.69 |
| bibliotheque-jour | 2.21 → 1.78 | 5.15 → 4.96 | 3.02 → 1.98 | 2.91 → 2.55 | 4.23 → 3.26 | 2.91 → 2.24 | 1.05 → 1.19 |
| exterieur | 3.03 → 2.66 | 4.39 → 3.65 | 5.28 → 4.99 | 6.17 → 6.17 | 3.02 → 2.26 | 1.47 → 1.40 | 0.63 → 0.43 |
| fenetre | 3.98 → 3.41 | 6.00 → 5.37 | 3.13 → 2.52 | 4.19 → 4.17 | 4.11 → 3.10 | 0.72 → 0.52 | 1.00 → 0.44 |

Reading: Classic Chrome, Positive and Portra gain in all three folds and on all 7 scenes; the gain of Classic Neg is small (5 scenes out of 7 go down, two go up: guitares +0.39 and the evening library +0.07) but has the same sign in all three folds, with a p90 that goes down clearly: 0.02 from the threshold, it is the borderline case of the series, it passes the rule as written. Hasselblad: the gain comes from the portrait and the crankset; on the outdoor scene (6.17) nothing moves. HP5+ and FP4+ (B&W, curve only): no stable gain, FP4+ loses in two folds, as in pass 2 (overfitting). **Fitted on the 7 scenes (in-sample, this is not a validation)**, the mean median goes down by: Classic Chrome 2.35 → 1.85 (0.50; 0.43 held out), Classic Neg 4.95 → 4.52 (0.43; 0.22), Positive 3.38 → 2.39 (0.99; 0.83), Portra 3.78 → 2.67 (1.11; 0.97), Hasselblad 3.07 → 2.77 (0.30; 0.15), HP5+ 2.28 → 1.64 (0.63; 0.13), FP4+ 1.58 → 1.38 (0.20; 0.00). The gap between the two gains is small for the colors that pass (Positive, Portra, Classic Chrome) and large for HP5+ and Classic Neg: this is the overfitting that the cross-validation was meant to catch.

## 5. What changes for the four recipes retained (relative to the loaded v1)
Standard base, sharpening, clarity unchanged. Saturation, hue (quarter points), curve (9 nodes, put back on the 20 anchor points).

| C- | Saturation | Hue | Curve (difference from v1, codes 0 to 255) |
|---|---|---|---|
| 2 Classic Chrome | −1 → −1.25 | −2 → −3 (camera limit) | max 3.4, mean 1.4 |
| 3 Classic Neg | 0 → −1 | 0 → −0.75 | max 7.4, mean 2.6 |
| 4 Positive | +2 → +1.75 | −2 → −3 (camera limit) | max 8.1, mean 3.0 |
| 5 Portra 400 | +3 → +2.75 | +2 → +0.25 | max 8.7, mean 3.0 |

The most visible change expected: Portra's hue (1.75 points less). The files written (`d750-v3/usb/<recipe>-v3.json` and `.bin`) have today's displayed name without a version (CLASSIC CHROME, CLASSIC NEG, POSITIVE, PORTRA 400), 610 bytes (`picture_control.py bloc`: exit 0). **Checks done**: the NP2 of each JSON is byte for byte the one NX rendered during the fitting (`np2_recette(json) == en_np2(candidate)`), and the block read back (`lire_bloc_ptp`) carries the same name, the same base, the same saturation, hue, sharpening, clarity and the same table.

## 6. Limits (to be read)
1. **Measured in NX, not on the camera.** The targets are those of pass 2; the differences are NX against target. NX reproduces the camera to 0.9 to 1.4 ΔE in median in color (a floor also present with NX "as is", cause not investigated) and to 0.15 to 0.33 in B&W (pass 2). A gain of 0.4 to 1.0 is therefore **plausible** for the camera, not demonstrated; the direction is the only point assured by construction.
2. NX reads the curve's 20 anchor points, not the table of 257 values (pass 2); the camera reads the table: the difference between the two is 0.3 to 0.7 code on average (v1) and adds to the difference from v1 in the table of §5.
3. Seven scenes, two of which (guitares, portrait) make up 52% of the blocks; only three folds; a single Gauss-Newton step. Median differences below 0.2 to 0.3 are not to be interpreted. Classic Neg is 0.02 from the threshold.
4. Two hues at the camera limit (−3: Classic Chrome, Positive): the engine might want more, which the camera does not allow.
5. Outdoors: target at the NEF's balance (Auto WB), the model's `f56` vignetting at 28 mm f/8 (the analysis only has f/1.8 and f/5.6). Window: 50 mm, no vignetting model, radius < 0.6.
6. The targets remain models (Fuji LUTs, measured looks, purchased preset, Ilford datasheets): the difference being reduced is to a model, not to a film. Kodachrome (target missing from the disk) and Tri-X (WB 10,000 K) out of scope.
7. "Portra spirit" target (`D750_LOOKS`), not a real Portra.
8. No verification on the camera: after loading, a photo of the v1 test scene measured with `mesures_reelles.py` will tell what these figures are worth.

## 7. Loading into the camera: commands (NOT run)
Preconditions (`recherche/d750-picture-control-usb.md` §6): camera on, in P, S, A or M, not shooting, USB cable, Photos and Image Capture closed, U1 and U2 must not use the target slot (otherwise refusal 0x200F). **U2 is planned on C-5** (v1 README, current state not read back): for Portra, move U2 away beforehand and put it back afterwards. From `Photographie/logiciels/d40-firmware/`; for each slot: rebuild the block, simulation (writes nothing), write with `--remplacer` (the slot is occupied; the old content is saved and read back), going back with the block written in October.

```
# C-2 CLASSIC CHROME
python3 outils/picture_control.py bloc recettes/d750-v3/usb/classic-chrome-v3.json /tmp/d750-C-2.bin
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/classic-chrome-v3.bin C-2
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/classic-chrome-v3.bin C-2 --ecrire --remplacer
# going back: swift outils/d750_ecrire.swift ecrire sondes/d750/usb/ecriture-2026-10.19/apres_202_0.bin C-2 --ecrire --remplacer

# C-3 CLASSIC NEG
python3 outils/picture_control.py bloc recettes/d750-v3/usb/classic-neg-v3.json /tmp/d750-C-3.bin
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/classic-neg-v3.bin C-3
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/classic-neg-v3.bin C-3 --ecrire --remplacer
# going back: swift outils/d750_ecrire.swift ecrire sondes/d750/usb/ecriture-2026-10.16/apres_203_0.bin C-3 --ecrire --remplacer

# C-4 POSITIVE
python3 outils/picture_control.py bloc recettes/d750-v3/usb/positive-v3.json /tmp/d750-C-4.bin
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/positive-v3.bin C-4
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/positive-v3.bin C-4 --ecrire --remplacer
# going back: swift outils/d750_ecrire.swift ecrire sondes/d750/usb/ecriture-2026-10.16/apres_204_0.bin C-4 --ecrire --remplacer

# C-5 PORTRA 400
python3 outils/picture_control.py bloc recettes/d750-v3/usb/portra-400-v3.json /tmp/d750-C-5.bin
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/portra-400-v3.bin C-5
swift outils/d750_ecrire.swift ecrire recettes/d750-v3/usb/portra-400-v3.bin C-5 --ecrire --remplacer
# going back: swift outils/d750_ecrire.swift ecrire sondes/d750/usb/ecriture-2026-10.17/apres_205_0.bin C-5 --ecrire --remplacer
```
No command for C-6, C-8, C-9 (unchanged), nor C-1, C-7. After writing: `python3 outils/d750_historique.py` rebuilds `HISTORIQUE.md` from the logs.

## 8. Budget, checks, cleanup
- **763 SaveProcess renders** (7 "as is" for the radial gains, 112 × 5 color + 98 × 2 B&W; plus 2 small renders from the self-test of `d750_ajuster_nx.py`), one at a time, `nice -n 10`, ~18 min of rendering. Fewer than the 900 planned; the 0.3 step would have been cut beyond 760 renders in the process (not reached, no fold went past step 1).
- Self-tests: `d750_valider_nx.py --self-test` OK (folds, rule, block of the v3 recipes), `d750_ajuster_nx.py --self-test` OK (not modified), `picture_control.py --self-test` OK. No bug fix in `nx_rendu.py` or `picture_control.py`.
- Temporary files in `$NX_TRAVAIL/passe3-nx/` (by default the system's temporary folder: blocks, render cache, `valide-*.json`), moved to the trash at the end.
- To reproduce: `python3 outils/d750_valider_nx.py scenes` then `valider tout` then `ecrire`, under `nice -n 10`.
