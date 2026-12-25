# Real differences of the looks: what the D750 and the D40 really produce

Measurements from October 2026 (D40, D750 v1 test) and October 2026 (D750, control batch no. 2 and its reshoot, recipes really loaded), work item B of `PLAN-PUBLICATION.md`. Tool: [`outils/mesures_reelles.py`](../outils/mesures_reelles.py); complete figures: [`donnees-films/mesures-reelles/`](donnees-films/mesures-reelles/).

**The D750 figures are those of the reshoot of batch no. 2**: the nine Picture Controls as they are in the camera ([`recettes/d750/HISTORIQUE.md`](../recettes/d750/HISTORIQUE.md)), Tri-X v2 included, photographed on the library under a single light (daylight and LED at 5,600 K). The morning's batch no. 2, under mixed light (daylight and warm lamp), is detailed further down. The October v1 test (recipes from before the delivery) remains further down, for the record.

Legend: **measured** = JPEG out of the camera against the look's target, the scene being read in the NEF of the same photo; **predicted** = rendering computed by the camera model against the target.

## The table

ΔE2000 between the JPEG and the target, over the uniform zones of the image (blocks of 24 × 24 px on the D750, 12 × 12 px on the D40). Median, and 90th percentile (p90: 90% of the zones do better).

| Look | Camera | Median | p90 | Source |
|---|---|---|---|---|
| Kodachrome | D750 | 3.4 | 6.2 | reshoot, WB 6,250 K; target: spektrafilm Kodachrome 64, chroma × 1.2 |
| Classic Chrome | D750 | 1.8 | 3.0 | reshoot; target: official Fujifilm LUT |
| Classic Chrome | D40 | 1.4 | 2.7 | DSC_6262, 1 shot; target: Classic Chrome JPEG from the X-T4 (3.6 against the LUT, see below) |
| Classic Neg | D750 | 5.1 | 6.9 | reshoot; target: official Fujifilm LUT |
| Positive | D750 | 2.9 | 4.8 | reshoot; target: Positive Film JPEG from the GR III |
| Positive | D40 | 1.6 | 2.8 | 3 shots (1.5 to 1.9) |
| Portra 400 | D750 | 4.6 | 6.3 | reshoot; target: "Portra spirit" (the adjusted Portra preset) |
| Hasselblad | D750 | 2.5 | 4.0 | reshoot; target: JPEG from the X2D |
| Hasselblad | D40 | 2.7 | 3.8 | DSC_6261, 1 shot |
| Tri-X | D750 | 1.2 | 1.7 | reshoot, Tri-X v2, WB 10,000 K; target: the Tri-X preset |
| Tri-X | D40 | 0.5 | 2.8 | 4 shots (0.4 to 0.5, and 2.5 on one) |
| HP5+ | D750 | 3.2 | 6.7 | reshoot; target: Ilford datasheet, tonality of Thomas's scans |
| HP5+ | D40 | 2.7 | 4.6 | 11 shots (1.1 to 3.7); target: Ilford datasheet, grade 2 print |
| FP4+ | D750 | 2.6 | 7.4 | reshoot; target: Ilford datasheet |

The D40 has neither Kodachrome, Classic Neg, Portra nor FP4. D750: the library under a single light (4,675 central blocks, the same for all the looks); D40: 1 to 11 photos per look.

**14 looks measured** (9 on the D750, 5 on the D40): **10 have a median under 3** (the D40's 5; on the D750, Tri-X, Classic Chrome, Hasselblad, FP4 and Positive), none exceeds 5.1. Above that: Classic Neg (5.1), Portra (4.6), Kodachrome (3.4) and HP5 (3.2) on the D750. The camera does what the model predicts (model against JPEG: 0.9 to 1.9, Portra 2.5): the differences come from the recipes, not from any unforeseen behavior of the camera.

## ΔE, for someone who has never heard of it

ΔE (delta E) measures the difference between two colors as the eye perceives it: 0 is the same color. The 2000 version (ΔE2000) corrects the flaws of the old formulas, which exaggerated differences in vivid colors and underestimated them in grays and blues. Reference points:
- **under 1**: invisible, even to a trained eye;
- **1 to 2**: visible only to a trained eye, the two images side by side;
- **2 to 3**: visible side by side, not when looking at a single image;
- **3 to 5**: visible side by side to everyone, the "family" of the look stays the same;
- **above 5**: obvious, it is no longer quite the same look.

The entire image is compared, zone by zone. The **median** is the difference of the typical zone; the **p90**, that of the most difficult zones (often the most vivid colors).


## D750: the reshoot of batch no. 2 (October 2026, a single light)

**The photos.** `images/d750/2026-10-test-v2-bibliotheque/`: the library, chair removed, full framing, room lamp off, daylight and LED at 5,600 K. 28 mm, f/5.6, 1/20 s, ISO 200, M mode, D-Lighting off, NEF + JPEG fine. Short series: BASE STANDARD and the nine loaded Picture Controls (Tri-X v2 in C-7), each at its own WB. Camera read beforehand, consistent with the history; nothing written outside C-9, restored at the end. Same method as batch no. 2 (4,675 central blocks).

| Look (loaded) | Measured | Predicted at delivery | Predicted on this scene | Model against JPEG | Batch no. 2 (mixed light) |
|---|---|---|---|---|---|
| Kodachrome (6,250 K) | 3.44 (6.15) | 2.8 | 2.84 | 0.97 | 3.52 |
| Classic Chrome | 1.75 (3.02) | 1.4 | 1.37 | 1.14 | 2.36 |
| Classic Neg | 5.08 (6.89) | 4.4 | 5.55 | 1.17 | 3.80 |
| Positive | 2.89 (4.77) | 2.4 | 2.14 | 1.91 | 3.51 |
| Portra 400 | 4.59 (6.29) | 2.8 | 4.20 | 2.46 | 4.07 |
| Hasselblad | 2.45 (3.96) | 2.2 | 2.68 | 1.49 | 3.23 |
| Tri-X v2 (10,000 K) | 1.17 (1.72) | 0.33 | 0.43 | 1.01 | 1.96 |
| HP5+ | 3.21 (6.73) | 2.2 | 2.52 | 1.10 | 5.15 |
| FP4+ | 2.55 (7.36) | 2.1 | 2.30 | 0.94 | 5.41 |

Median ΔE2000 (p90). What to conclude:
- **A single light, and most of it falls within the predictions**: six looks out of nine are within 0.7 of the delivery prediction. Tri-X v2 at 1.2; HP5 and FP4 come back from 5.2-5.4 to 3.2 and 2.6, which confirms that the morning's mixed light was the cause (Monochrome sees warm and cold lights differently from these films).
- **HP5+ and FP4+: no v2** (Thomas's decision, October 2026). A curve redone with the reshoot in the calculation would gain on the scenes (predicted HP5 2.2 → 1.5, FP4 2.1 → 1.5) but would lose on skin (0.9 → 1.4 and 0.6 → 1.0): small overall gain, a matter of taste.
- **Classic Neg (5.1) and Portra (4.6) go up**: on this scene, the recipe itself predicts them at 5.6 and 4.2, and the camera follows the model (1.2 and 2.5). These two looks depend heavily on the content of the scene: they change hue and saturation according to the color, which a Picture Control cannot do (see "What will not come down").

## D750: outdoor shots (October 2026, handheld)

**The photos.** `images/d750/2026-10-exterieur/`: nine shots by Thomas, one per loaded Picture Control, handheld, automatic exposure, Auto WB (≈ 5,800 K, not the WB intended for Tri-X or Kodachrome), 28 mm, ISO 200. Each JPEG against its NEF; data: [`exterieur.json`](donnees-films/mesures-reelles/exterieur.json).

| Shot | Measured (scene at 5,600 K) | Measured (camera WB) | Model against JPEG |
|---|---|---|---|
| FP4+ | 0.92 | 0.94 | 0.85 |
| Tri-X v2 | 1.05 | 1.00 | 0.98 |
| HP5+ | 1.44 | 1.65 | 0.88 |
| Portra 400 | 3.07 | 2.23 | 2.45 |
| Classic Chrome | 3.27 | 2.35 | 4.60 |
| Positive | 4.64 | 3.22 | 2.43 |
| Hasselblad | 4.38 | 4.14 | 2.95 |
| Classic Neg | 6.89 | 4.85 | 3.77 |
| Kodachrome | 10.14 | 9.15 | 2.71 |

**To be read with caution: this test mostly measures the sky.** Only uniform zones count; outdoors, they are almost all sky (50 to 75% of the blocks, L\* 74 to 90 in the JPEG), at scene luminances 2 to 3 times higher than anything used in the calculation (median Y 0.6 to 1.1, against 0.2 in the calibration batches). Neither the model (up to 4.6) nor the recipes were anchored in these highlights: this is where the sky can come out "strange" (differences mostly in the cyans, 5 to 12). Black and white holds (0.9 to 1.4). To reach a conclusion on the sky, a tripod series followed (next section): it does not confirm this breakdown.

## D750: the sky through the window (October 2026, tripod, measured)

**The photos.** `images/d750/2026-10-fenetre/`: short series of `d750_lot_v2.sh --bibliotheque` driven over USB, 50 mm on a tripod aimed at the window, f/5.6, 1/1,000 s, ISO 200, M mode, exposure set on the outside (interior blocked up). Ten shots: BASE STANDARD and the nine loaded Picture Controls, each at its own WB (Kodachrome 6,250 K, Tri-X v2 10,000 K, the others 5,600 K). Thomas's settings restored at the end. Only the blocks of the open casement count, without glass (x 0.06 to 0.64, y 0.34 to 0.84 of the JPEG, `--zone` option): 6,235 blocks, 5,748 of them sky (scene Y > 0.5). Data: [`fenetre.json`](donnees-films/mesures-reelles/fenetre.json).

| Look | Measured, median (p90) | Model against JPEG | Reshoot (indoors) |
|---|---|---|---|
| HP5+ | 1.0 (2.2) | 1.0 | 3.2 |
| Tri-X v2 | 1.1 (1.8) | 1.0 | 1.2 |
| FP4+ | 1.2 (3.3) | 1.0 | 2.6 |
| Positive | 2.1 (3.6) | 0.8 | 2.9 |
| Portra 400 | 3.0 (4.5) | 1.2 | 4.6 |
| Hasselblad | 3.1 (3.9) | 0.7 | 2.5 |
| Classic Chrome | 3.4 (4.8) | 1.3 | 1.8 |
| Kodachrome | 4.1 (4.7) | 0.5 | 3.4 |
| Classic Neg | 6.3 (7.3) | 0.8 | 5.1 |

**What this says.** The sky does not break down: on a tripod, exposed for it and at the right WB, Kodachrome is at 4.1 (not 10), and the sky alone (Y > 0.5) gives the same differences as the rest of the zone. Above all, the model reproduces the camera JPEG to within 0.4 to 1.4 even in these highlights: curves and matrices hold, **no recalibration needed**. The remaining differences are those of the recipes themselves (the calculation's "prediction", 0.4 to 5.7, follows the measurement), the same as indoors to ±1. The large differences of the handheld shots therefore came from their conditions (Auto WB, automatic exposure), not from the sky. Black and white is better here than indoors: a sky has almost only one color, so the color mixing of Monochrome mode carries no weight. Calculation: Tri-X WB at 10,000 K, NEF gains R 1.31 / B 0.80 against 1.18 / 0.76 calculated (difference already known, no effect on B&W).

## D750: control batch no. 2 (October 2026, mixed light, loaded recipes)

**The photos.** `images/d750/2026-10-test-v2/`: library in daylight (room lamps on), 28 mm, f/5.6, 1/15 s, ISO 200, M mode, D-Lighting off, NEF + JPEG fine. Before shooting: camera read back, consistent with the history, then Tri-X v2 written to C-7. Each shot: the block sent to C-9 (bytes of the loaded Picture Controls, or step to test), WB set over USB. 19 shots in six passes. A chair occupies the left quarter (framing different from session 4).

**Method.** That of the v1 test, with two differences due to the 28 mm: central blocks only (radius < 0.7; the camera corrects the JPEG's distortion, registration is only reliable in the center), the model's f/5.6 vignetting applied to the scene. The same 3,847 blocks for all the looks. Recipe of each shot = the block really sent.

| Look (loaded) | Measured | Predicted at delivery (scenes of batches 1, 3, 4) | Predicted on this scene | Model against JPEG |
|---|---|---|---|---|
| Kodachrome (6,250 K) | 3.52 (5.32) | 2.8 | 2.95 | 0.97 |
| Classic Chrome | 2.36 (4.04) | 1.4 | 1.67 | 0.81 |
| Classic Neg | 3.80 (5.45) | 4.4 | 3.95 | 0.88 |
| Positive | 3.51 (6.20) | 2.4 | 2.81 | 1.43 |
| Portra 400 | 4.07 (6.03) | 2.8 | 3.30 | 2.07 |
| Hasselblad | 3.23 (4.64) | 2.2 | 2.90 | 1.13 |
| Tri-X v2 (10,000 K) | 1.96 (3.79) | 0.33 | 1.21 | 1.19 |
| *old Tri-X (10,000 K)* | *2.70 (4.37)* | *0.4* | *1.70* | *1.19* |
| HP5+ | 5.15 (9.46) | 2.2 | 4.87 | 1.10 |
| FP4+ | 5.41 (11.79) | 2.1 | 5.35 | 1.06 |

Median ΔE2000 (p90). What to conclude:
- **The camera follows the model** (last column, 0.8 to 1.4; Portra 2.1). The measurement is the prediction on this scene plus the model's error (−0.2 to +0.8).
- **This scene is harder than those of the calculation**: the prediction is higher here than the delivery prediction for almost all the looks. Mixed light (daylight and warm lamps), many whites and book spines.
- **Tri-X v2 confirmed**: 1.96 against 2.70 for the old one, on the same blocks (−0.7, as predicted: 1.21 against 1.70). It stays in C-7.
- **HP5+ and FP4+: the color mixing, not the curve.** The difference is entirely in lightness (in black and white, there is nothing else), and the recipe predicts the same defect (4.9 and 5.4). At equal gray in the scene, the orange-tinted zones (lit by the lamps) come out lighter than the target (+3 to +4 L\*), the others darker (−7 L\*): the D750's Monochrome sees more red and less blue than these films, and a single curve cannot correct both directions at once. Verified: a curve redone with this batch in the calculation (`mesures_reelles.py nb_v2`, five filters tried) gains nothing (HP5 score 4.68 → 4.72, FP4 4.53 → 4.51; the "none" filter remains the best). On the Standard shot of session 4 (same room, evening lighting), the same HP5 recipe is predicted at 2.8: the difference depends above all on the mix of lights.

**Real WB gains** (relative to 5,600 K, read in the NEFs; R / B, G = 1):

| WB set | Measured | Calculated | Difference |
|---|---|---|---|
| 4,000 K | 0.785 / 1.233 | 0.834 / 1.305 | −6% / −6% |
| 5,000 K | 0.944 / 1.089 | 0.949 / 1.084 | −0.5% / +0.5% |
| 6,250 K | 1.052 / 0.939 | 1.045 / 0.933 | +0.7% / +0.6% |
| 8,000 K | 1.184 / 0.868 | 1.128 / 0.823 | +5% / +5% |
| 10,000 K | 1.308 / 0.804 | 1.184 / 0.757 | +10% / +6% |

The calculation holds between 5,000 and 6,250 K; beyond that, the camera goes further than the daylight formula. Kodachrome (6,250 K) is not affected; future recipes will use these measured gains.

**Standard steps** (CbCr gain for saturation, rotation for hue; never photographed before):

| Step | Measured | Model (interpolated) |
|---|---|---|
| saturation +2 | gain 1.282 | 1.258 |
| saturation +2.5 | gain 1.353 | 1.322 |
| hue −2 | −4.7° | −4.2° |
| hue −2.5 | −5.7° | −5.1° |
| hue +2 | +3.4° | +3.8° |

The half steps work: the camera applies them, halfway between the whole steps. The model's interpolation is accurate to within 2.5% for the gain and 0.6° for the rotation.

## D750: the control test of the v1 recipes (October 2026, for the record: recipes from before the delivery)

**The photos.** `images/d750/2026-10-test-v1/`: crankset, same framing and settings as batch 3 (135 mm without lens correction, f/4, ISO 200, D-Lighting off), but **in the evening, in artificial light**. Each recipe written to C-9 over USB, photographed, then erased. WB 5,600 K, except Kodachrome (5,000 K) and Tri-X (10,000 K). One extra shot: Kodachrome v1 taken by mistake at 5,600 K. Verified: the 11 blocks sent to the camera are identical to the recipes (`bloc_envoye_identique`).

**Method.** That of [`d750-analyse-seances.md`](d750-analyse-seances.md): uniform blocks, each JPEG against its NEF (registration 0.3 px), root-polynomial colorimetry of §7.2, targets from `d750_cibles.py`. The same 5,212 blocks for all the shots. The scene is brought back to the 5,600 K balance read in the NEF, as for the calculation of the recipes (the WB that is set changes the JPEG, not the scene).

| Look | Measured | Predicted in §5.1 (daylight, scenes of batches 1, 3, 4) | Predicted on the test scene | Model against JPEG |
|---|---|---|---|---|
| Kodachrome (5,000 K) | 2.82 (4.83) | 2.57 (4.07) | 2.10 | 1.24 |
| Classic Chrome | 1.56 (3.79) | 1.29 (2.56) | 1.27 | 1.08 |
| Classic Neg | 3.67 (10.05) | 4.16 (6.04) | 3.96 | 1.18 |
| Positive | 3.21 (5.53) | 2.62 (4.31) | 2.87 | 1.26 |
| Portra 400 | 2.78 (12.35) | 3.16 (8.24) | 2.55 | 1.18 |
| Hasselblad | 2.60 (4.75) | 2.30 (3.82) | 1.77 | 1.13 |
| Tri-X (10,000 K) | 1.49 (3.90) | 0.46 (1.89) | 1.29 | 0.86 |
| HP5+ | 2.75 (11.19) | 2.42 (8.26) | 2.94 | 0.74 |
| FP4+ | 2.46 (15.61) | 2.18 (5.59) | 2.65 | 0.36 |
| *Kodachrome, 5,600 K variant* | *4.72 (5.82)* | *4.4* | *3.95* | *1.24* |
| *Kodachrome v1 taken at 5,600 K* | *5.70 (6.89)* | | *5.03* | *1.54* |

Median ΔE2000 (p90). The predictions of §5.1 are reproduced here identically for skin and the chart, to within 0.35 for the scenes (blocks re-extracted).

What the test establishes:
- **Eight recipes out of nine follow their prediction** to within 0.6 (criterion of §6: 0.5; Positive at +0.59). The measured differences therefore also hold for these eight recipes, scene aside.
- **Tri-X does not follow it**, and the cause has been found: at 10,000 K, the camera applies R / B gains of 1.308 / 0.804 (read in the NEF) instead of the calculated 1.184 / 0.757. The mix is warmer than predicted, the curve no longer suits it: 1.19 on the scenes and 2.85 on skin instead of 0.44 and 0.45 (model from before the 28 mm corner correction). **v2 proposed** ([`recettes/d750-v2/`](../recettes/d750-v2/README.md)): curve redone for the real gains, no filter, computed with the delivery model (28 mm corners corrected): 0.33 (scenes), 0.64 (skin), 0.77 (chart). With this model, the Tri-X loaded in C-7 gives 0.74 and 1.24 with the real gains (0.44 and 0.62 predicted). At 5,000 K, calculated and real gains agree (0.949 / 1.084 against 0.944 / 1.089).
- **Saturation and hue combined with a curve** (hypothesis of §2.4): the model reproduces these JPEGs to 1.1-1.3 (1.5 for the Kodachrome taken at 5,600 K; 0.4-0.9 in black and white), at the level of its floor on the 28 mm batches. Verified.
- **The −2 saturation step of Neutral** (Kodachrome), interpolated in the model, is more saturated than predicted: measured gain 0.80 to 0.81 (two shots) instead of 0.72. Corrected predicted difference for Kodachrome: 2.84 on the scenes, 1.41 on skin (instead of 2.52 and 0.85). Lead, not written up: the desired gain (0.68) falls between −3 and −2; a half step (−2.5, accepted by the USB block, effect not measured) would give it. The full −3 step does less well (skin 2.43).
- **Under this light, the model rotates hues 2 to 3° too much** in color at 5,600 K (JPEG − model: −1.9 to −2.9°), not at 5,000 K (+0.1°). This is what moves Hasselblad and Kodachrome from 1.8-2.1 predicted to 2.6-2.8 measured. The model was fitted in daylight: a difference linked to the light (hypothesis), not to the recipes, so nothing to correct in them without a daylight test.
- **The bright green pedal in black and white**: the camera renders it 10 to 15 L* lighter than the model and the target (11% of the blocks). This accounts for all of the p90 of HP5 and FP4. Cause not found; hypothesis: the gray is computed after clipping of highly saturated colors.

## D40: the five looks of V5

**The photos.** `images/d40/2026-10-test-v1/`, taken with V3 (EXIF record in `sondes/v1/test-10/exif.tsv`); the 20 NEFs taken in P, S, A or M with a preset are kept (in Auto mode, Nikon rendering). Auto white balance, mixed light (lamps, late day, flash on 6 shots). V5 has the same rendering tables, verified to the byte (`patchs/preglages-v1.json` in `build/V5/`); only 8 bytes of the preset code are taken over by step 9 (Program).

**Method.** The scene comes from the NEF: D40 RGB (camera balance) → XYZ through the matrix of the camspec sensitivities (`recettes/mesures/*.json`), exposure scale anchored on the D40 (a gray rendered 118/255 by the IIIa Normal curve is 18%). Targets: the same as for the D750 (Hasselblad and Positive: models measured on RAW + JPEG pairs from the X2D and the GR III; Tri-X: the Tri-X preset), except HP5 (Ilford datasheet and grade 2 print, the target of the D40's V1) and Classic Chrome (see below). "Predicted" = D40 simulator with the V1 tables.

| Look (preset) | Shots | Measured | Simulator against JPEG | Predicted |
|---|---|---|---|---|
| Hasselblad (Soft) | 1 | 2.71 (3.81) | 1.26 | 2.85 |
| Classic Chrome (Vivid), X-T4 JPEG target | 1 | 1.42 (2.74) | 1.44 | 1.13 |
| Classic Chrome (Vivid), Fujifilm LUT target | 1 | 3.59 (4.52) | 1.44 | 4.48 |
| Positive (More Vivid) | 3 | 1.64 (2.83) | 1.07 to 1.61 | 0.86 |
| Tri-X (Portrait) | 4 | 0.53 (2.84) | 0.38 to 2.49 | 0.01 |
| HP5+ (Black And White) | 11 | 2.65 (4.59) | 1.20 to 3.59 | 0.16 |

What the test establishes:
- **HP5 comes out 0.11 EV too light, and it is Nikon's B&W mode.** In Black And White, the camera records its balance gains with a green of 1.082 instead of 1; LibRaw, and therefore the simulator, brings green back to 1, which amounts to removing a gain of 1.082 over the entire image. With this gain, the simulator reproduces the JPEG to 0.2-1.2 instead of 1.2-3.6 (JPEG lighter by 2 to 4 L*). Almost all of the HP5 difference comes from there: a V6 could compensate its curve (input divided by 1.082). Tri-X, stored in a color preset (Portrait), does not have this gain.
- **Tri-X: 0.4 to 0.5 on three shots, 2.5 on the fourth** (DSC_6258, different light: auto balance R 2.43 / B 1.18 against 2.34 / 1.35 on the three others): JPEG darker than the simulator by 3 L*. Hypothesis: auto balance chose another matrix slot there (derived matrix no. 16 reproduces the JPEG better than the simulator's no. 13, 1.7 against 2.5).
- **Hasselblad: the difference is the white.** The HNCS target has a tinted white (a* −3, b* +4.5 on the neutrals) that V1 does not carry, by choice ("rows = 512", project README): 3.1 on the neutrals, 1 to 3.4 on common colors.
- **Classic Chrome: two targets that disagree.** The D40 was anchored on the X-T4 JPEGs, the D750 on Fujifilm's official video LUT. On the same scene, these two "Classic Chromes" are 3.9 apart (4.2 on the D750's crankset). Each camera holds its own target (1.4 and 1.6); the D40 is 3.6 from the LUT, the D750 4.4 from the X-T4 JPEG.
- **Simulator against camera**: 1.1 to 1.6 in color, like its October validation (0.9 to 2.8 in IIIa). The simulator assumes the daylight balance slot; auto balance chooses others under lamps.

## What will not come down, and why

**On the D750, the limit is the Picture Control.** It offers only global settings: a base (a Nikon matrix and curve), a color gain and rotation applied to all hues at once, a curve on lightness alone. No free matrix, no per-hue correction, no per-channel curve.
- **Classic Neg (5.1 at the reshoot, 3.8 under mixed light)**: the film changes hue and saturation differently according to color and lightness (in the v1 test: greens at ΔE 10.9, reds at 5.1; in batch no. 2, yellows at 7.7). A single rotation cannot do that.
- **Positive (2.9) and Hasselblad (2.5)**: same limit on greens and cyans, and the hue rotation wanted for Hasselblad is at its stop (−3). In batch no. 2 (mixed light), most of the Hasselblad difference is on whites and grays (3.6): the target keeps the X2D's slightly tinted white, which the camera does not make (a\* +2.4, b\* −1.8).
- **Portra (4.6 at the reshoot, p90 6.3)**: in batch no. 2, the orange tones (5.1, hue shifted by 9°); in the v1 test, the Portra preset renders greens darker and bluer than anything the camera can do (13.9 on greens), and turns shadows cold and highlights warm; the Picture Control has only one hue for the whole image.
- **HP5 and FP4 (3.2 and 2.6 at the reshoot; 5.2 and 5.4 under mixed light)**: these films see a lot of blue and little red; the Nikon Monochrome filters never add blue (36% at best, the HP5 datasheet wants 67%). Under mixed light (daylight and warm lamps), the difference shows in lightness, in one direction or the other depending on the color of the light: no curve makes up for it (verified).
- **Green, everywhere**: the D750 renders greens yellower and more saturated than all the targets, and nothing allows them to be corrected without touching skin.

**On the D40, the limit is not the format** (matrix, curve and per-hue-sector correction are in the firmware tables): these are tuning details, correctable in a V6 (B&W mode gain for HP5, tinted white of Hasselblad, balance slot).

## Limits of these measurements

- **One scene on the D750**, the library, under two lightings: a single light at 5,600 K (reshoot, figures retained) and mixed light (batch no. 2). The content of the scene matters above all for Classic Neg and Portra; the lighting, above all for HP5 and FP4.
- **A single shot** for Hasselblad and Classic Chrome on the D40.
- The "scene" is computed from the NEF (sensor matrix fitted on a color chart: ΔE 1.2 in cross-validation on the D750, camspec sensitivities on the D40). An error in this conversion changes the target, not the JPEG.
- Only uniform zones count: textures, sharpness and grain are not measured.


## Redoing it

```
python3 outils/mesures_reelles.py d750 <work/> <status_A/>      # blocks, measurements, redone predictions, Tri-X v2 (≈ 5 min)
python3 outils/mesures_reelles.py d40 <work/>
python3 outils/mesures_reelles.py planches <work/> <status_A/>
python3 outils/mesures_reelles.py publier <work/>               # → donnees-films/mesures-reelles/
python3 outils/mesures_reelles.py lot2 <work/> <status_A/> [images/d750/2026-10-test-v2-bibliotheque]   # batch no. 2 or its reshoot (D750_SPEKTRAFILM)
```

`prevision.json` keeps the Tri-X v2 ranking from the model before the 28 mm corner correction (green filter in the lead); the v2 retained in `recettes/d750-v2/` was recomputed with the current `modele.json` (no filter).

`<work/>` outside the repository; `status_A/`: Status A responses from agx-emulsion (header of `kodachrome.py`); Portra preset target: variable `D750_LOOKS`. Without scikit-image, the common points are searched with OpenCV.
