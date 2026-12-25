# Nikon R&D, November 2026: refitting the D750 recipes on Nikon's real engine (NX Studio)

Follows `veille-picture-control-2026-11.md` (§2 idea no. 2, §4). Prototype: [`outils/d750_ajuster_nx.py`](../outils/d750_ajuster_nx.py) (`--self-test` OK). Outputs: `recettes/d750-nx/` (`usb/<recipe>-nx.json` in the v1 format, `.NCP`, `resume.json`). Nothing was loaded into a camera, published or committed. The v1 and v2 recipes are untouched.

Statuses: **measured** = figure that came out of a calculation in this session; **hypothesis** = not tested.

## In brief
> **Pass 2 (NP2) at the bottom of the page: it replaces the conclusions of pass 1 (NCP) below.** The bias of the NCP path is removed by the NP2 (`SavedPicConProcess=1`), see `rd-nikon-2026-11-formats-nx.md`. Pass 1 is kept as it is for comparison (`d750-nx/usb/*-nx-ncp.*`, `resume-ncp.json`).

- The loop works: real NX Studio renders in a bounded Gauss-Newton, 53 to 68 renders per recipe (about 490 renders in all, with trials and checks).
- **The right reference is the camera JPEG, not NX v1**: NX (NCP v1) already differs from the camera by 0.8 to 2.1. AFTER against the camera (median, held-out shot): **Hasselblad 1.93 against 2.60 and Positive 2.19 against 3.21 are credible** (there the NCP path is close to the JPEG, 1.17 and 1.30); **Classic Neg 2.66 against 3.67 in median only** (p90 rising); **Classic Chrome 1.38 against 1.56 is below the error of the NCP path (2.10): not established**; **HP5 2.62 against 2.66: no gain** (the fit makes up for the bias of the NCP path, 3.74 at the start); **FP4 3.54 against 2.46: worse**; Portra: no improvement (2.27 against 2.05 for NX v1), no comparable camera reference.
- **Nothing is demonstrated for the camera**: the NX (NCP) against camera difference is of the same order as the gains. Load nothing before a real trial. Details in "Limits".

## Method
**Measurement chain.** For an image: NX Studio develops the NEF with the Picture Control imposed by an NCP (`outils/nx_rendu.py`, width 3,008 px: same duration as at 6,016, decoding dominates); averages over 24 px blocks on the JPEG grid, same blocks retained as `mesures_reelles.py` / `d750_analyse.py` (imported, not modified: `extraire`, `masque`, `vue`, `matrice_camera`, targets from `d750_cibles.py`); radial gain (1 + a r² + b r⁴ in linear) fitted **once per NEF** (NX as is against the camera JPEG), reused for all the trials of that NEF; ΔE2000 against the target, computed in CIELAB from the scene read in the same NEF (the model's vignetting applied to the 28 mm batches, like the evaluation sets).

**Alignment check** (measured; lot1 is the worst: the radial gain there goes the opposite way to lot4, JPEG about 28% darker than NX at r = 0.7 against 14% lighter, and NX as is only holds 1.73 there: registration at 28 mm is not verified on it, with no effect on the held-out shot, whose gain is 1). NX as is against JPEG on these blocks, median: lot1 1.73 (4.07 without the gain), lot4 0.79 (1.71 without), v1 test shots: 0.94 to 1.43 in color, **0.15 and 0.20 in B&W**. At the 135 mm of the test shot, the radial gain is neutral (1.00 ± 0.04, as expected: no vignetting correction in the camera with this manual lens).

**Training and hold-out** (choice). Training: BASE STANDARD shots of `lot1` (guitar room, 28 mm f/1.8, 14,686 blocks) and `lot4` (library, 28 mm f/5.6, 5,568 blocks, radius < 0.7 as in `da.vue`). Held out: the recipe's v1 test shot (crankset, 135 mm, 5,212 common blocks). Why this way round: the v1 test is the reference measurement of the camera (figures from `resultats-mesures.md` / `d750.json`), and `lot3` is the same crankset: **`lot3` is excluded from training** so that no scene leaks. Very different scenes (interior and library against a crankset with saturated greens): the test is severe. A single held-out scene: differences under 0.3 are not significant.

**Parameters** (what the NCP lets through).
- **Base**: screened with one render per candidate (Standard, Neutral, Portrait; in B&W: filter none, yellow, orange, red, green). It is changed only if the criterion gains more than 0.3. Result: Standard and "none" stay in the lead (HP5: green 5.31 against 5.40, below the 0.3 threshold). The screening favors Standard by construction: the v1 curve was made for it.
- **Saturation and hue: whole numbers only.** `ecrire_ncp` stores one byte per slider: the camera's quarter point (BORNES_PTP) does not go through the NCP. One round of ±1 neighbors (real renders) before and after the curve. Quarter points would require an NP2 writer (hypothesis: NX accepts it, not tested).
- **Custom curve**: 9 difference nodes (x = 6, 15, 25, 37, 50, 62, 75, 87, 95% of the scale) added to the 20 points of the v1 curve, monotone interpolation (PCHIP), bounded to ±40 codes, made increasing.
- **Gauss-Newton**: Jacobian by finite differences on real renders (step of 4 codes), L, a, b residuals weighted as in gerard662 (√W / √(ΔE + 0.5), W = 1 / 0.6 / 0.3 below 45 / 60 / beyond in chroma), Tikhonov damping, step 1 then 0.6 then 0.3, 2 iterations at most, stop if the gain is < 0.005; acceptance criterion: median + ½ p90, averaged over the training images. No node at its limit in the 7 fits.
- **AFTER**: the final rounded recipe (the one that is written) is rendered again, never the last internal state.

## Result (median ΔE2000, p90 in parentheses; held-out shot = v1 test, crankset)

| Recipe | Camera v1 against target | NX v1 against target (BEFORE) | NX fitted against target (AFTER) | Renders | Settings: v1 → fitted | At limit |
|---|---|---|---|---|---|---|
| Classic Chrome | 1.56 (3.79) | 2.01 (2.75) | **1.38 (3.72)** | 68 | sat −1, hue −2 → 0, −2 | none |
| Classic Neg | 3.67 (10.05) | 3.74 (8.68) | **2.66 (10.11)** | 63 | 0, 0 → +1, −1 | none |
| Positive | 3.21 (5.53) | 3.52 (7.57) | **2.19 (6.99)** | 65 | +2, −2 → +2, −2 | none |
| Hasselblad | 2.60 (4.75) | 2.54 (4.23) | **1.93 (3.15)** | 63 | +1, −3 → +2, −2 | none |
| Portra (v2 as written, "Portra spirit" target) | n/a | 2.05 (4.77) | 2.27 (4.65) | 61 | +3, +2 → +3, 0 | saturation +3 (camera limit) |
| HP5+ | 2.66 (11.49) | 3.74 (10.39) | **2.62 (10.39)** | 53 | filter none, curve only | none |
| FP4+ | 2.46 (15.61) | 3.24 (9.67) | 3.54 (8.87) | 57 | filter none, curve only | none |

- The "camera" columns are those of `d750.json` (v1 test JPEG against target), recomputed here on the same blocks: they match to the hundredth on Classic Chrome (1.56 / 3.79), Classic Neg, Positive, Hasselblad and FP4; HP5 gives 2.66 (11.49) against 2.75 (11.19) in `d750.json` (cause not investigated). **Portra n/a**: the v1 test shot was taken with Portra v1 and the old target; the fitted recipe starts from the v2 written in the camera and from the "Portra spirit" target: the JPEG of that shot does not correspond (5.45 would be a meaningless figure). The Portra of the batch 2 reshoot (library, another scene) is at 4.6.
- Number of renders: Classic Chrome shows 68 (trial with a criterion at ¼ of p90, replayed afterwards from the cache); the others 53 to 63 in a single pass. Total of the final pass: 363 renders (619 s of rendering); with the trial, the checks and the probes, about 490.
- Training, median before → after (lot1 / lot4): Classic Chrome 2.24→1.44 / 2.02→1.84; Classic Neg 4.13→2.69 / 5.05→5.24; Positive 1.96→1.61 / 2.82→2.10; Hasselblad 2.37→1.46 / 3.47→2.98; Portra 2.77→1.64 / 3.59→3.18; HP5 1.69→0.96 / 2.94→1.96; FP4 2.46→1.86 / 3.21→3.52. Training almost always goes down; the held-out shot goes down less and twice goes back up (Portra, FP4): overfitting to the two training scenes, in particular in B&W (curve only), where the criterion adjusts itself to the tonality of two rooms.
- **Settings at their limit**: only one, Portra's saturation +3 (the format allows no more; the target may want more, as in the analysis §5.2). The 9 curve nodes stay within 15 codes of v1 (the strongest: +14.7 on Portra, +12.7 on HP5, +10.4 on Classic Neg, at node x = 75%).
- What the fit cannot touch: the p90 (high-chroma blocks: the green of the crankset) does not move or goes up. A base, a saturation, a hue and a luma curve have no per-hue correction (limit of the format, `d750-analyse-seances.md` §5.2). The fits gain mostly on the median: the luma and the overall balance.

## Limits (to be read before using it)
1. **NX's render of an NCP is not that of the camera** (measured). NX (NCP of the v1 recipe) against the camera JPEG, on the same shot: Classic Chrome 2.10, Classic Neg 1.91, Hasselblad 1.17, Positive 1.30, HP5 1.10, FP4 0.80. NX rereading the NEF's settings: 0.94, 1.08, 1.30, 1.43, 0.15, 0.20. Difference broken down, NCP against NX rereading the NEF, by thirds of lightness: **L darker by 0.4 to 0.6 in color, by 0.6 to 1.6 in B&W; chroma at 83% (Classic Chrome), 91 to 96% (Hasselblad)** of that of the camera's rendering. Direct corollary: for Classic Chrome the camera JPEG (saturation −1, hue −2) is better imitated by an NCP at saturation 0 and hue −3 (0.73) than by the same −1, −2 (2.08); the fit therefore chose 0 and −2: **it compensates for a defect of the NCP in NX, which may not exist in the camera**. Causes tried: saturation or hue alone (without a curve, saturation ±3 and hue ±3: the NCP follows the camera to within 0.2), curve alone (saturation and hue at 0: 1.2 against 1.06). Two effects, not to be confused: (a) a **tone shift as soon as a curve goes through the NCP**, including in B&W where there is neither saturation nor hue (HP5: 0.15 with the NEF, 1.10 with the NCP, L from −0.6 to −1.6 by thirds); (b) a **chroma deficit when a curve and color sliders are combined** (without a curve, or with a curve alone at saturation 0, the NCP follows the camera). Real cause unknown. Leads not tested: writing an NP2 (Picture Control 2) instead of an NCP; clarity (absent from the NCP: HP5 v1 has −1); the curve / saturation order in NX's NCP path.
2. **NX reads the 20 anchor points of an NCP, not the table of 257 values** (measured: a table modified by 3.7 codes between the points, anchors unchanged, renders identically, 0.0 code of difference). The curve is therefore defined here by its 20 integer points and the table is derived from them (`lut_points`, difference from the v1 table: 0.3 to 0.7 code on average, 4.2 at most on FP4). That the camera and NX then follow the same curve is a **hypothesis**: it assumes that NX interpolates the 20 points like `lut_points`, which is not tested; the tone shift in B&W (limit 1, effect a) suggests that it does not, and this point may be the cause of that effect. One control render would be enough: identity-curve NCP against v1 NCP on the HP5 shot, to read NX's real curve (not done).
3. **A single held-out scene, a single lens and a single light**, and only two training scenes: differences of less than 0.3 are not to be interpreted. The p90 gets worse for Classic Chrome (2.75 → 3.72) and Classic Neg (8.68 → 10.11): the fitting criterion (median + ½ p90 on the training scenes) does not protect the vivid colors of another scene.
4. **No quarter points** (whole-number sliders of the NCP); no clarity, no real sharpening (no effect on uniform blocks).
5. **Not done**: Kodachrome (the target requires agx-emulsion's Status A responses and the spektrafilm tables: missing from the disk; I downloaded nothing without agreement); Tri-X (the recipe is designed for a WB of 10,000 K, the training batches are at 5,600 K: fitting it on them would make no sense). Classic Chrome, Classic Neg, Positive, Hasselblad: targets from `d750_cibles.py` unchanged.
6. **The targets remain models** (Fuji LUTs, measured looks, purchased preset, Ilford datasheets): the difference being reduced is to the model of the target, not to a film.
7. No verification on the camera: neither loading nor photographing.

## What remains to be done (in order)
1. Remove limit no. 1: does a hand-written NP2 (or an NCP without a curve + curve through another path) give an NX render equal to the camera's? Test to be done on 1 or 2 shots with 5 renders (Classic Chrome, Hasselblad): the difference to aim for is that of NX rereading the NEF (0.9 to 1.4). Until this is done, an NX fit is only valid for NX.
2. If NX is corrected: run the 7 recipes again, with lot3 in training and another scene (October outdoors or window) held out, and a criterion that watches the p90 of the held-out set.
3. Only then, load a `-nx` recipe into a C slot with `d750_ecrire.swift`, on Thomas's decision, photograph it and measure it with `mesures_reelles.py` like the v1 recipes.

## Reproducing
`python3 outils/d750_ajuster_nx.py tout` (or `ajuster classic-chrome positive …`), in this folder, under `nice -n 10`, one SaveProcess at a time. Temporary files: `$NX_TRAVAIL/ajuster-nx/` (by default the system's temporary folder) (blocks of the batches rebuilt at the first run by `mesures_reelles.extraire`, render cache). Fitting method: gerard662/nikon-picture-control-matcher (MIT); code written here.

## Pass 2, NP2 (November 2026)

**Change**: the Picture Control imposed on NX is an **NP2** (`picture_control.ecrire_np2`, `nx_rendu.rendre` passes `SavedPicConProcess=1`). It carries quarter points, clarity and the table of 257 values. Same protocol as pass 1: training lot1 + lot4 (BASE STANDARD), held out = v1 test shot (lot3 excluded), per-NEF radial gain fitted on "NX as is against JPEG", final rounded recipe rendered again for the AFTER. The NCP option remains in the script (`fmt='ncp'`).

**What changes in the fit**: saturation and hue are fitted **to the quarter point** within the limits of `BORNES_PTP` (±3), in the same Gauss-Newton as the 9 curve nodes (11 variables in color, 9 in B&W; finite differences: 4 codes, a quarter point); no more round of whole-number neighbors. Base and filter screened as before (Standard and "none" remain first: HP5 green 5.82 against 5.69). 2 iterations at most, criterion median + ½ p90. **Measured**: NX still reads the curve's 20 anchor points, not the table, even in an NP2 (table modified between the points, render identical to 0.0 code); quarter points do act (0.66 code of mean difference for 0.25 point of saturation).

### Proof that the path reproduces the camera (held-out shot, median ΔE2000 against the camera JPEG, p90 in parentheses)

| Recipe | NX v1 (NP2) | NX as is (NEF) | NCP v1 (pass 1) | NP2 of the recipe really loaded |
|---|---|---|---|---|
| Classic Chrome | 0.98 (2.32) | 0.94 (2.32) | 2.10 (2.50) | 0.94 |
| Classic Neg | 1.16 (2.53) | 1.08 (2.56) | 1.91 (2.74) | 1.08 |
| Positive | 1.47 (2.86) | 1.43 (2.87) | 1.30 (3.99) | 1.43 |
| Hasselblad | 1.31 (2.59) | 1.30 (2.58) | 1.17 (2.89) | 1.30 |
| Portra (v2 as written, ≠ shot) | 5.08 (not comparable) | 1.33 | 4.41 | **1.33 (2.91)** |
| HP5+ | 0.32 (0.61) | 0.15 (0.40) | 1.10 (1.93) | 0.15 |
| FP4+ | 0.33 (0.95) | 0.20 (0.72) | 0.80 (1.36) | 0.20 |

The NP2 renders the recipe like the NEF that carries it (columns 2 and 5 equal to the hundredth), the NCP's bias in color disappears (Classic Chrome 2.10 → 0.98, Classic Neg 1.91 → 1.16) and B&W becomes almost exact (0.15 to 0.33). **There remains a floor of 1.0 to 1.5 ΔE in color** between NX and the JPEG, also present with NX as is: this is not the NP2 path but NX's engine against the camera (vignetting, noise, version of the bases: cause not investigated). For Portra, the shot was taken with v1: the proof is made with the recipe really loaded (`blocs/08.bin`), which comes to 1.33.

### Result of the fit (held-out shot, median ΔE2000 against the target, p90 in parentheses)

| Recipe | Camera v1 | NX v1 (NP2) | NX fitted (NP2) | Renders | Settings v1 → fitted (saturation, hue) | At limit | Verdict |
|---|---|---|---|---|---|---|---|
| Classic Chrome | 1.56 (3.79) | 2.00 (3.67) | **1.38 (3.56)** | 57 | −1, −2 → −1.25, −3 | hue −3 | plausible |
| Classic Neg | 3.67 (10.05) | 4.17 (10.36) | **3.33 (9.22)** | 57 | 0, 0 → −0.75, −1.5 | none | modest, plausible |
| Positive | 3.21 (5.53) | 3.47 (5.31) | **2.20 (4.93)** | 57 | +2, −2 → +1.5, −3 | hue −3 | best result |
| Hasselblad | 2.60 (4.75) | 1.35 (5.03) | 1.13 (5.21) | 57 | +1, −3 → +1, −3 | hue −3 | not significant |
| Portra (v2 as written) | n/a | 2.99 (5.99) | **1.88 (5.58)** | 57 | +3, +2 → +3, −0.75 | saturation +3 | plausible |
| HP5+ | 2.66 (11.49) | 2.76 (11.93) | 2.39 (12.50) | 53 | curve only | none | marginal |
| FP4+ | 2.46 (15.61) | 2.45 (16.69) | 3.40 (15.73) | 53 | curve only | none | **worse, keep v1** |

- Renders in pass 2: 391 (≈ 800 for the whole session with pass 1: the constraint of ~500 applies to this pass). Training, median before → after (lot1 / lot4): Classic Chrome 2.47→1.87 / 1.51→1.29; Classic Neg 4.81→3.95 / 4.81→4.99; Positive 2.75→1.96 / 2.78→1.95; Hasselblad 1.42→1.38 / 2.79→2.69; Portra 4.34→2.07 / 3.22→2.94; HP5 1.68→1.01 / 3.29→2.16; FP4 2.49→1.81 / 2.94→3.66.
- Curve: nodes within 15 codes of v1 (the strongest +13 on Portra, +14 on HP5, at node x = 75%); no node at its limit. Limits reached: **hue −3** for Classic Chrome, Positive and Hasselblad (the engine would like more shift), Portra's saturation +3.
- Reading: in color the fit brings 0.2 to 1.3 ΔE on the median, in the expected direction, while the NX/camera floor is 1.0 to 1.5: the gain is real in NX, plausible for the camera but not demonstrated (the floor is a one-directional bias on one scene, but it has not been measured recipe by recipe on the fitted recipes). In B&W, where NX reproduces the camera to 0.15–0.33, the figures hold for the camera: HP5 gains little (and the p90 goes up), FP4 loses (overfitting to two scenes). The p90 goes down clearly only for Positive and Classic Neg: vivid colors remain out of reach of a Picture Control (§5.2).
- Overfitting: only one held-out scene, two for training, no cross-validation: differences under 0.3 (Hasselblad, HP5) are not to be interpreted.
- Not done (unchanged): Kodachrome (target missing from the disk), Tri-X (WB 10,000 K).
- **Before any loading**: photograph a `-nx` recipe (Positive first) on the same scene as the v1 test and measure it with `mesures_reelles.py`. The `usb/<recipe>-nx.json` recipes are written in the v1 format (quarter points in `reglages`) and are loaded with `d750_ecrire.swift`; the `.NP2` files are the ones NX rendered.
