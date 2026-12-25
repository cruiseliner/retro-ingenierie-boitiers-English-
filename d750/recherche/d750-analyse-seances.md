# D750: what the Picture Controls really do, and the nine profiles that follow from it

Analysis of the calibration sessions of October 2026 (five batches, 179 NEF + JPEG shots). Firmware C 1.15. Nothing was written to the camera for this analysis.

Legend: **verified** = measured on Thomas's NEF + JPEG pairs (figure and batch given); **calculation** = result of a model fitted on these measurements, applied to a situation not photographed; **hypothesis** = deduction to be confirmed.

Reference points for reading the differences (ΔE2000, as in [d750-leviers-reglages.md](d750-leviers-reglages.md)): under 1, invisible; 2 to 3, visible only side by side; beyond 5, obvious. The median and the 90th percentile (p90) are always given. Success criterion set earlier: median under 2 and p90 under 4.

## In brief

| Question | Answer | Status |
|---|---|---|
| How does the camera make a JPEG? | 3 × 3 matrix, then **the same curve on R, G and B**, then a chroma stage (gain and rotation depending on hue) in the CbCr plane. This model gives back the JPEG at a median ΔE of 0.7 to 1.3 depending on the base and the scene | verified (batches 1, 3, 4; check on batch 2) |
| Does an identity curve give back the base? | **Yes**, exactly, on the four bases tested and in all the batches. The first observation ("warmer and more contrasty") came from a change of light between the two shots of batch 1 (+20% red and +10% green at the sensor, auto ISO gone from 1,800 to 1,250) | verified |
| Where does the custom curve apply? | **After** the whole base (matrix, tone curve, chroma stage), on the JPEG's **Y' luma** (BT.601), Cb and Cr unchanged. It only changes lightness, never hue or saturation | verified (S: ΔE 0.74 to 1.5 against 1.3 to 3.9 if applied per channel) |
| Saturation and hue? | Gain on Cb and Cr (×0.60 at −3, ×1.43 at +3 on Standard; Portrait half as strong) and rotation in the CbCr plane (about 2° per step, identical for all the bases) | verified |
| Best base for Classic Chrome? | **Standard**, saturation −1, hue −2, with a curve: 1.3 (p90 2.6) on the scenes, 0.9 on skin. Neutral does less well (1.46). Standard wins on each of the four batches | calculation on measurements |
| The nine recipes | **First delivery** in [`recettes/d750-v1/`](../recettes/d750-v1/) (October 2026), after the test batch: Kodachrome and Portra move to their v2 (new targets, §3.5 bis and §3.6 bis), the seven others keep their settings. Classic Chrome, Tri-X and FP4 reach or come close to the criterion on the scenes; Positive, Hasselblad, Kodachrome, Portra and HP5 are between 2.2 and 2.8; Classic Neg stays at 4.4, for reasons a Picture Control cannot correct | calculation; the model predicted the camera to within 0.5 to 1.4 in the test batch |
| Portra (U2) | v2: "Portra spirit" target (the Portra preset as Thomas adjusts it, measured on 22 pairs, pulled 65% towards Thomas's Portra 400 scans). Recipe: **Standard, saturation +3, hue +2**, curve: 2.8 on the scenes, 1.7 on skin. v1 aimed at the pure Portra preset, badly measured in the shadows (§3.6 bis) | calculation on measurements |
| White balance for U1 / U2 | U1 (Tri-X): **10,000 K**. U2 (Portra): **5,600 K** | calculation |
| Critical pass: are there points left to gain? | **No.** Quarter steps, finer curve, more weight for rare hues, green-magenta fine-tuning: none gains more than 0.1. The only correction, a more accurate colorimetry (root-polynomial), changes the figures by 0.1 to 0.4 without changing a single setting. Green is the limit common to all the profiles (§7) | calculation |
| Is a 3rd batch needed? | **No further calibration batch.** The control batch of the v1s has been done: the model predicts the camera to a median ΔE of 0.5 to 1.4 depending on the recipe | verified (v1 test batch) |

---

## 1. Data and method

### 1.1 The five batches

| Batch | Scene | Lens, aperture | ISO | Lens corrections | Shots | Uniform blocks (shot 1) |
|---|---|---|---|---|---|---|
| 1 | guitar room, daylight | 28 mm f/1.8 G at f/1.8 | auto (1,250 to 2,000) | vignetting Normal, auto distortion | 47 | 17,742 |
| 2 | a face | 28 mm at f/1.8 | 200 | same | 24 | 22,405 (including 278 of skin) |
| 3 | crankset, very colorful objects | manual 135 mm (no chip) at f/4 | 200 | none | 47 | 17,947 |
| 4 | library, mixed light (daylight and warm LED) | 28 mm at f/5.6 | 200 | vignetting Normal, auto distortion | 47 | 8,646 |
| 5 | complement on the library | 28 mm at f/5.6 | 200 | same | 14 | 10,702 |

All at a fixed WB of 5,600 K, Active D-Lighting off, sRGB (verified in the NEFs: `WB_RBLevels` 2.0195 / 1.2734 on the 179 shots).

### 1.2 Each JPEG against its own NEF

Tool: [`outils/d750_blocs.py`](../outils/d750_blocs.py).

1. **Registration.** The JPEG is cropped, and straightened when distortion control is active. On shot 1 of each batch, common points are located between the NEF (half resolution, 2 × 2 quads) and the JPEG (SIFT, then RANSAC sorting). The JPEG → NEF mapping is derived from them: similarity plus radial distortion (three terms).
   - Median residual: 0.03 px in batch 3, without correction; about 1 px in batches 1, 4 and 5. This is the limit of half resolution, negligible against 24 px blocks.
   - The face in batch 2 offers too few points (26): the distortion is taken from batch 1, same lens.
   - Visual check with a NEF / JPEG checkerboard (`d750_blocs.py controle`).
2. **Blocks.** The grid is made of 24 × 24 px blocks of the JPEG. For each block: mean of the JPEG, and mean of the NEF at the same points. The NEF is taken with black subtracted, as a fraction of full scale, with the shot's white balance (green = 1).
3. **Sorting.** Only blocks that are uniform on both sides are kept: JPEG standard deviation under 2.5 codes or 4%, NEF standard deviation under 8%. Clipped blocks are discarded (NEF above 90% of full scale, JPEG at 0-2 or 253-255). The sorting is done shot by shot, so a subject that moves or a light that changes distorts nothing.

### 1.3 Scene colors and exposure

To compare a rendering with a target, the real color of each block is needed.
- **Sensor → XYZ matrix.** It is fitted on the Imaging Resource chart taken with another D750 (164 patches, [`d750-standard-ir.json`](donnees-films/d750-standard-ir.json)), with the constraint that a neutral stays neutral. Difference from the chart: median ΔE 1.6, 3.7 at the p90. Calculation.
- **Exposure scale.** It is set by the same chart: the 18% gray is at 8.5% of the sensor's full scale (green), that is 3.6 EV below clipping. This is the light meter's setting, that of v0.
- **Critical pass (§7.2).** A root-polynomial of order 2 then replaces this matrix for the targets: 1.20 instead of 1.62 in cross-validation, and above all less bias on greens. The figures of §3 and §4 are those of the first pass; those of §5.1 are recomputed.
- **Cross-check.** The Standard curve measured here gives back that of the Imaging Resource chart, taken with another camera, with a median difference of 2.8 codes (figure 1). Verified.

### 1.4 The targets

Tool: [`outils/d750_cibles.py`](../outils/d750_cibles.py). Each target transforms the color of the scene into a rendered image.

| Profile | Target | Status |
|---|---|---|
| Classic Chrome, Classic Neg | official Fujifilm F-Log2 LUTs (`fuji-lut/`) | official data |
| Positive (GR III), Hasselblad (X2D) | matrix + curve models measured on RAW + JPEG pairs ([`recettes/mesures/`](../recettes/mesures/)); these models reproduce the original JPEGs to 1.0 (Positive) and 2.0 (Hasselblad). The 18% gray is rendered at 118/255, convention of the D40's V1 recipes | measurement; setting of the gray: hypothesis |
| Kodachrome | spectral model of the Kodak E-55 datasheet ([`kodachrome.py`](../outils/kodachrome.py)), light meter setting (dense slide). The spectrum of each color is reconstructed from its RGB with the basis spectra of Mallett and Yuksel (2019); a color outside the sRGB gamut is brought back to the edge | model (without interlayer effects) |
| Tri-X | mix and curve of the Tri-X preset verified on its exports ([`recettes/v1/tri-x.json`](../recettes/v1/tri-x.json)) | measurement |
| HP5 | mix from the Ilford datasheet and tonality of Thomas's retouched HP5 scans (percentiles from perspectives §3.3), applied to the rendering of Thomas's current "TRI-X" | measurement; percentile matching: hypothesis (the Auto D-Lighting of these JPEGs blurs the starting point) |
| FP4 | mix and curve from the Ilford datasheet (Ilfotec HC) | datasheet |
| Portra 400 | Portra preset (Base profile): real table of the profile (read in its .xmp, which stays outside the repository) placed on the Adobe Camera Raw base, itself fitted on 20 D750 NEF + export pairs (§3.6) | measurement |

### 1.5 The three evaluation sets

- **Scenes**: 2,500 blocks drawn at random in each of batches 3, 4 and 1 (7,500 blocks).
- **Skin**: 278 blocks of the face (batch 2), taken in the face box with a skin color in the Standard JPEG.
- **Chart**: the 164 patches of the Imaging Resource chart, with their reference color, for the target rendering.

Each set has the same weight in the optimizations. The chart contains more saturated colors than anything usually photographed: its p90 is always the highest.

---

## 2. The camera's processing

Tool: [`outils/d750_analyse.py`](../outils/d750_analyse.py) (`modele`), building blocks in [`outils/d750_modele.py`](../outils/d750_modele.py).

### 2.1 The seven bases

Model fitted for each base on batches 1, 3 and 4; batch 2 is held out.

```
JPEG code = CbCr_stage( T( V(r) · M · x ) )
```

- x: sensor RGB, the shot's white balance applied;
- M: 3 × 3 matrix, a neutral stays neutral;
- T: an increasing curve, the same on R, G and B;
- CbCr_stage: chroma gain and rotation that vary with hue (Fourier series of order 2), like the D40's 16-sector stage;
- V(r): the camera's vignetting correction, fitted on Standard then fixed for the other bases.

| Base | batch 1 | batch 2 (held out) | batch 3 | batch 4 |
|---|---|---|---|---|
| Standard | 0.90 (1.91) | 1.73 (2.54) | 0.73 (1.46) | 1.12 (3.84) |
| Neutral | 0.96 (1.88) | 1.45 (3.13) | 0.81 (1.45) | 1.02 (3.21) |
| Vivid | 1.36 (2.59) | 1.98 (3.22) | 1.24 (2.22) | 1.34 (4.20) |
| Monochrome | 0.97 (1.35) | 1.26 (1.81) | 0.17 (0.35) | 1.21 (3.42) |
| Portrait | 0.89 (1.80) | 1.64 (2.70) | 0.83 (1.37) | 1.10 (3.30) |
| Landscape | 1.15 (2.21) | 1.81 (3.17) | 1.09 (1.81) | 1.33 (4.18) |
| Flat | 0.80 (1.94) | 1.18 (2.63) | 0.75 (1.39) | 0.96 (3.35) |

Median ΔE2000 (p90), model against JPEG. Verified.

**Same curve on the three channels, and not on luminance.** On Standard (batch 3), the model "same curve on R, G, B" gives 0.74; "curve on luminance alone", 1.77; with the chroma stage, 0.59 against 0.92. Verified. v0 had only an indication in this direction (2.56 against 2.68 on the Imaging Resource chart).

**Floor of 0.7 to 1.2 on the batches taken at 28 mm.** Even in Monochrome, the JPEG carries a slight tint (a* −0.5, b* +0.5 in median) in batches 1, 2 and 4, not in batch 3 (135 mm, without lens correction). The camera's vignetting correction seems to produce it. It is not modeled and weighs about 0.7 of ΔE; it changes no conclusion. Hypothesis as to the cause.

**Tone curves** (figure 1, JPEG code of a gray as a function of exposure, 18% gray = 0 EV):

| EV | −5 | −4 | −3 | −2 | −1 | 0 | +1 | +2 | +2.3 |
|---|---|---|---|---|---|---|---|---|---|
| Standard | 5 | 10 | 20 | 40 | 74 | 122 | 175 | 225 | 239 |
| Neutral | 11 | 18 | 31 | 51 | 82 | 121 | 167 | 212 | 224 |
| Vivid | 2 | 3 | 12 | 31 | 67 | 117 | 174 | 221 | 234 |
| Monochrome | 5 | 8 | 16 | 34 | 69 | 123 | 176 | 221 | 228 |
| Portrait | 6 | 14 | 28 | 51 | 82 | 124 | 172 | 218 | 230 |
| Landscape | 1 | 2 | 10 | 30 | 64 | 114 | 171 | 220 | 231 |
| Flat | 21 | 31 | 43 | 61 | 85 | 119 | 162 | 210 | 224 |

Verified from −5 to +2.3 EV. Beyond that, unclipped uniform blocks are lacking: the climb to white is not measured.

!Curves of the seven bases

*Figure 1. Curve of each base, model fitted on the blocks; circles: Standard measured on the Imaging Resource chart (another D750).*

### 2.2 Saturation and hue

Each "slider" shot is compared with the modeled output of its base, computed from its own NEF. The residual difference is the part the operator does not explain.

| Base | Saturation −3 | −1 | +1 | +3 | Hue −3 | −1 | +1 | +3 |
|---|---|---|---|---|---|---|---|---|
| Standard | ×0.60 | ×0.88 | ×1.15 | ×1.43 | −6.1° | −2.4° | +1.6° | +5.8° |
| Neutral | ×0.60 | ×0.87 | ×1.15 | ×1.46 | −6.2° | −2.4° | +1.6° | +5.8° |
| Vivid | ×0.55 | | | ×1.44 | −6.2° | | | +5.8° |
| Portrait | ×0.82 | | | ×1.23 | −6.0° | | | +6.1° |
| Landscape | ×0.55 | | | ×1.37 | −5.9° | | | +6.1° |
| Flat | ×0.60 | | | ×1.53 | −6.1° | | | +6.0° |

Gain on Cb and Cr, rotation in the CbCr plane, median of batches 1, 3, 4 and 5 (batch 2 is not colorful enough for these measurements). The ±1 steps are measured only on Standard and Neutral (batch 5); elsewhere, ±1 and ±2 are interpolated. Verified for the measured steps, calculation for the others.

- **Where it acts.** A single gain and rotation in the CbCr plane explain the shot to within 0.5-0.6 (−3) and 1.2 (+3, where the most vivid colors leave the gamut). The same operator in CIELAB does less well: for SAT −3, 0.63 and a p90 of 3.3 instead of 0.97 (batch 3, exploratory check). Verified.
- **Hue.** Rotation of all the colors in the same direction: towards +, reds go towards orange and blues towards violet. The effect is not symmetrical around 0 (−2.4° at −1, +1.6° at +1).
- **Figure 2.**

!Sliders

### 2.3 Contrast

A contrast step is equivalent to a curve applied to the luma, not per channel (Standard, batch 3: 0.91 against 2.98 at −3; 1.00 against 2.52 at +3). Verified. Measured curve, input and output in codes:

| input | 0 | 32 | 64 | 96 | 128 | 160 | 192 | 224 | 256 |
|---|---|---|---|---|---|---|---|---|---|
| Standard −3 | 0 | 51 | 80 | 104 | 126 | 150 | 175 | 206 | 241 |
| Standard +3 | 9 | 21 | 43 | 85 | 129 | 172 | 208 | 236 | 249 |
| Monochrome +3 | 3 | 18 | 46 | 79 | 123 | 168 | 203 | 232 | 255 |

Batch 3. This is what contrast +3 adds in your current "TRI-X" (§4.2).

### 2.4 The custom curve

| Base, batch | Identity curve: without curve | with | S-curve: curve ignored | on R, G, B | **on the luma** |
|---|---|---|---|---|---|
| Standard, batch 1 | 0.82 | 0.82 | 2.29 | 3.92 | **0.80** |
| Standard, batch 3 | 0.70 | 0.70 | 3.64 | 1.34 | **0.74** |
| Standard, batch 4 | 1.33 | 1.33 | 3.52 | 3.86 | **1.50** |
| Neutral, batch 1 | 0.95 | 0.95 | 1.77 | 3.83 | **0.98** |
| Neutral, batch 3 | 0.81 | 0.81 | 4.18 | 1.68 | **0.85** |
| Neutral, batch 4 | 1.19 | 1.19 | 3.17 | 3.80 | **1.27** |
| Portrait, batch 2 / batch 5 | 1.61 / 1.12 | same | 2.55 (batch 5) | 3.32 | **1.41** |
| Monochrome, batches 1 / 3 / 4 | 0.97 / 0.17 / 1.20 | same | 2.23 / 3.70 / 3.98 | = luma | **0.99 / 0.15 / 1.20** |

Median ΔE2000. The S-curve is applied to the modeled output of the base, which never sees the shot with a curve. Verified.

!Custom curve

*Figure 3. The S-curve, applied where the camera applies it (luma) or per channel (v0's hypothesis).*

Conclusions:
- **An identity curve changes nothing**, to within 0.01, on Standard, Neutral, Portrait and Monochrome, in all the batches. Verified. The custom curve **does not replace** the curve of the base.
- **The session's first observation is explained by the light.** In batch 1, between BASE STANDARD and STANDARD COURBE ID, the sensor received 20% more red and 10% more green (median ratio of the NEFs 1.20 / 1.10 / 1.00), and auto ISO went from 1,800 to 1,250. The JPEG follows the scene, not the curve. Verified.
- **Where it applies.** After the matrix, the base's curve and the chroma stage, on the JPEG's Y' luma (BT.601, gamma codes), Cb and Cr unchanged. A vivid color therefore keeps its chroma when the curve darkens it: a curve can neither saturate nor desaturate, nor correct a hue. Verified.
- **Contrast and brightness** switch to "handled by the curve" (read in the firmware, `d750-picture-control-usb.md` §4.2).
- **Saturation and hue with a curve.** The model combines them with the curve without them interfering: the curve acts on Y', the sliders on Cb and Cr. Hypothesis: no shot of the session had both a curve and a saturation or a hue different from 0. The control batch (§6) checks it.

### 2.5 Monochrome and filters

Channel mix of each filter, measured against the JPEG (batches 4 and 5, same scene) and brought back to linear sRGB (sum 1) to compare it with the targets:

| Filter | R / G / B (linear sRGB) | Model difference |
|---|---|---|
| None | 0.23 / 0.41 / 0.36 | 1.20 |
| Yellow | 0.35 / 0.48 / 0.18 | 1.23 |
| Orange | 0.48 / 0.35 / 0.17 | 1.22 |
| Red | 0.68 / 0.22 / 0.10 | 1.23 |
| Green | 0.20 / 0.56 / 0.24 | 1.26 |
| *Target of the Tri-X preset* | *0.28 / 0.52 / 0.19* | |
| *Ilford HP5+ datasheet* | *0.10 / 0.24 / 0.67* | |

Verified (measurement); the conversion to linear sRGB goes through the matrix of §1.3 (calculation).

- **"None" is not Rec.709 luminance** (0.21 / 0.72 / 0.07), contrary to the hypothesis of perspectives §3.3. It keeps much more blue. This is good news for films, all more sensitive to blue than the eye.
- **Orange.** The mix measured here (0.48 / 0.35 / 0.17) differs from that of the 60 "TRI-X" NEFs (0.57 / 0.34 / 0.09); the Auto D-Lighting of those photos and the conversion through another matrix probably explain the difference. The order of the filters is the same. Hypothesis.
- **White balance.** In Monochrome, the gray is computed after the white balance: a fixed WB warmer than the light removes blue from the mix, a colder WB adds some (§4).

### 2.6 v0's hypotheses, put to the test

| Hypothesis ([`recettes/d750-v0/README.md`](../recettes/d750-v0/README.md)) | Verdict |
|---|---|
| The custom curve applies after the base, on each channel | **After the base: yes. On each channel: no**, on the luma (§2.4). v0 was computed per channel: its curves distort vivid colors differently than predicted |
| Above the chart's white, the Standard curve climbs to 255 at clipping | not settled: measured up to 239 at +2.3 EV, beyond that no unclipped blocks |
| The Monochrome base has the same curve as Standard | **roughly**: Monochrome is darker by 2 to 6 codes between −4 and −2 EV, and by 4 to 11 codes above +2 EV (§2.1) |
| The camera uses the table of 257 values | compatible with the measurements (the S-curve predicted from the table: 0.74), not settled: the 20 anchor points in the header describe the same curve |

### 2.7 Does the complete model predict a real Picture Control? The v0s photographed

Each v0 is simulated (base + sliders + curve on the luma) from its shot's NEF, then compared with its JPEG. This is an independent test: the v0s are not used in the fit.

| Shot | batch 1 | batch 2 | batch 3 | batch 4 |
|---|---|---|---|---|
| CHROME V0 | 1.05 | 1.95 | 0.94 | 1.43 |
| CLASSIC NEG V0 | 1.13 | 1.74 | 0.89 | 1.43 |
| KODACHROME V0 | 1.19 | 1.95 | 1.15 | 2.12 |
| TRI-X DDX V0 | 1.03 | | 0.47 | 1.26 |
| HP5 DDX V0 | 1.07 | | 0.46 | 1.24 |
| FP4 DDX V0 | 1.02 | | 0.44 | 1.23 |

Median ΔE2000, model against JPEG. Verified: the model predicts a Picture Control with a curve to the precision of the base's model.

**Real** difference of the v0s from their target (camera JPEG against target, scene of batch 3): Chrome 3.1 (p90 6.0), Classic Neg 4.8 (6.5), Kodachrome 7.1 (10.3). Verified. This is the starting point of v1.

---

## 3. Best base per color profile

For each profile and each base, the saturation, the hue and a custom curve with 16 nodes are optimized together against the target. The continuous steps are then rounded to the two neighboring whole steps and the curve is refitted. Tool: `d750_analyse.py bases`.

!Bases per profile

*Figure 4. Median ΔE2000 of the best recipe per base, WB 5,600 K (Portra: §3.6). For Kodachrome, see §3.5: with a WB of 5,000 K, it is Neutral that is retained.*

### 3.1 Classic Chrome (Thomas's question)

| Base | Sat. / hue steps | Raw base, scenes | Scenes | Skin | Chart |
|---|---|---|---|---|---|
| **Standard** | −1 / −2 | 3.50 | **1.15 (2.71)** | **1.31 (1.60)** | **2.30 (7.18)** |
| Portrait | −1 / −2 | 4.38 | 1.67 (2.94) | 1.69 (2.09) | 2.57 (7.49) |
| Vivid | −1 / −2 | 3.47 | 1.60 (3.15) | 1.44 (2.01) | 2.56 (8.85) |
| Landscape | 0 / −1 | 2.39 | 1.87 (3.96) | 0.67 (0.93) | 2.80 (11.19) |
| Neutral | 0 / −2 | 3.56 | 1.46 (3.39) | 1.80 (2.14) | 2.87 (8.56) |
| Flat | +1 / −2 | 3.25 | 1.39 (4.02) | 1.55 (2.61) | 3.26 (8.54) |

Batch by batch, scene only, median (p90): Standard 1.11 (1.94), 1.35 (3.28), 1.09 (3.25), and 1.46 (3.41) on batch 5, which was not used in the optimization. Neutral: 1.41, 1.71, 1.27, 1.80. **Standard wins everywhere.**

Answer: **Standard**, not Neutral. Neutral starts closer in tonality (softer curve), but once saturation, hue and curve are optimized, it stays behind Standard on the three sets and on each batch. The reason lies in what the curve and the sliders cannot change: the matrix and the chroma stage specific to each base, which place Standard's colors closer to those of Classic Chrome (probable explanation, not isolated). Calculation on measurements.

Gain over the v0 measured on the crankset: from 3.1 to about 1.3. Out of reach: the saturated greens and cyans of the chart (p90 of 7), which Classic Chrome mutes more than Standard, differently depending on the hue.

### 3.2 Classic Neg

Best base: Standard, saturation 0, hue 0: 3.97 (5.95) on the scenes, 1.88 on skin, 4.75 on the chart. All the bases stay between 3.5 and 4.5. The Classic Neg LUT changes hue and saturation differently depending on color and lightness; a single rotation, a single gain and a curve on the luma cannot get there, whatever the base. Another WB does not help (at best 3.97 at 5,600 K, 4.05 at 6,250 K). **Out of reach of a Picture Control.** Calculation.

### 3.3 Positive (GR III)

Standard, saturation +2, hue −2: 2.47 (4.13) on the scenes, 1.06 on skin, 2.58 on the chart. Raw base: 3.07 (scenes), 6.40 (skin). The continuous saturation wanted (×1.26) falls between steps +1 and +2. Calculation.

### 3.4 Hasselblad (X2D)

Standard, saturation +1, hue −3: 2.43 (3.70) on the scenes, **0.68** on skin, 4.14 on the chart. The continuous rotation wanted (−6.2°) hits the −3 step limit: the hue slider is at its end. Neutral and Portrait do slightly better on the scenes (2.14 and 2.18) but clearly less well on skin (1.30 and 1.18). Calculation.

### 3.5 Kodachrome

At 5,600 K, all the bases ask for saturation −3 and hue −3, at their limit, and stay around 4.0 to 4.7 on the scenes. The target wants neutrals colder than the scene: WB is the missing lever.

| Base, WB | 4,500 K | **5,000 K** | 5,300 K | 5,600 K | 6,250 K |
|---|---|---|---|---|---|
| Neutral | 3.08 | **2.41 (4.00); skin 0.58; chart 2.68** | 3.17 | 4.16 | 6.30 |
| Standard | 2.84 | 2.37 (4.04); skin 0.80; chart 2.76 | 3.67 | 4.74 | 6.92 |
| Landscape | 3.32 | 2.20 (4.23); skin 1.70; chart 3.37 | 3.24 | 4.30 | 6.37 |

Median ΔE2000 on the scenes, unless stated otherwise. Going from 5,600 to 5,000 K is worth 21 mired, that is about **4 steps towards B** of fine-tuning (5 mired per step: hypothesis). This is what v0 had predicted (B3 to B5). Calculation; the kelvin → coefficients conversion is computed from the matrix of §1.3, to be checked on the `WB_RBLevels` of a NEF taken at 5,000 K.

Retained for C-1: **Neutral, saturation −2, hue −3, to be used with WB 5,000 K** (or 5,600 K and fine-tuning B4). A variant computed for 5,600 K is provided (Landscape, −3 / −3, 4.30 on the scenes). The Picture Control does not store the WB: it will have to be set by hand when switching to Kodachrome.

Reservation about the target: the spectral model has no interlayer effects. With the slide at the light meter setting, the image is dark (gray around 90/255): this is intended, it is the density of a slide.

#### 3.5 bis Kodachrome v2: spektrafilm target (October 2026)

In the test batch, Thomas found v1 not saturated enough. Research: no public measurement of real Kodachrome (K-14 is no longer processed). Going from projected slide → screen (CIECAM02, dark surround → dim surround) reduces chroma (× 0.94 to 0.96) instead of increasing it: no physical argument for saturating more. On the other hand, the v1 target had two clear defects compared with the spektrafilm simulation (A. Volpato; profile `kodak_kodachrome_64`, interlayer effects included):

| On the chart | v1 (Mallett, no interlayer effects) | spektrafilm |
|---|---|---|
| 18% gray | L\* 38, b\* −6 (cold) | L\* 49, b\* +2 (slightly warm) |
| Chroma of the reds (median) | 19 | 45 |

The perceived lack of saturation came from there: dull reds and a dark, cold image. New target: spektrafilm, 3D table (`outils/d750_spektrafilm.py`, outside the repository: variable `D750_SPEKTRAFILM`). The optimal WB goes from cold to warm.

Three variants computed (Standard base, median ΔE2000 predicted against each target):

| Variant | Target | WB | Saturation, hue | Scenes | Skin | Chart |
|---|---|---|---|---|---|---|
| **Vivid (retained)** | spektrafilm, chroma × 1.2 (choice of taste) | 6,250 K | −1, −3 | 2.81 | 0.60 | 3.26 |
| Spektrafilm | spektrafilm as is | 5,880 K | −2, −2 | 2.12 | 1.45 | 2.70 |
| Dense | spektrafilm, slide underexposed by ½ EV | 5,880 K | −2, −3 | **1.68** | 0.98 | **2.14** |

Retained by Thomas on previews: **Vivid**. **Dense** is kept in reserve: it is the target the camera follows best (best of the three on the three sets); it keeps spektrafilm's reds with part of v1's density, in line with slide practice (underexposing slightly to saturate). At 6,250 K it gives 2.04 / 0.53 / 2.21; at 5,560 K, 2.41 / 1.93 / 3.15. A lead not computed: dense and chroma × 1.2 together.

To recompute it:

```
spkenv/bin/python outils/d750_spektrafilm.py kodak_kodachrome_64 $D750_SPEKTRAFILM/kodak_kodachrome_64_ev-0.5.npz --ev -0.5
python3 outils/d750_analyse.py balance <blocs> <modele.json> <status_A> bal-koda-dense.json 'KODACHROME DENSE:STANDARD' --kelvins 5880
```

The WBs of 5,880 and 6,250 K are 10-mired steps (170 and 160 mired); whether the D750 offers them exactly remains to be checked on the camera.

---

### 3.6 Portra 400 (the Portra preset)

**The target.** The Portra preset is a Lightroom "Look" profile: a 32 × 32 × 32 color table in Adobe RGB gamma 2.2, applied on top of Adobe's development (the D750's Adobe Standard profile and its curve). On grays, the table alone gives the expected character: slightly cold shadows, midtones almost unchanged, warm highlights. Verified (reading of the .xmp, `d750_cibles.table_look`).

The data (local session, October 2026):
- `portra-cibles.zip`: the three profiles from the Portra preset's folder (Base, Creative, Under) and its presets; 481 Portra 400 scans and 73 retouched previews;
- `portra-paires.zip`: **20 D750 NEFs** ("Portra 400" Picture Control, faces, in daylight), each developed in Photoshop 2026's Camera Raw with Adobe Standard, the Portra preset at 100%, "As Shot" WB, the exposure from your catalog, and everything else at 0.

**The model of the target** (`d750_analyse.py cible-paires --look`):
- the preset's real table is applied as is; only Adobe's base is fitted on the pairs (3 × 3 matrix and curve on the three channels), with an exposure gain per photo;
- reproduction of the exports: **0.88 (p90 1.88)**, and **0.86 (2.14) on the five held-out photos**. Verified;
- checks:
  - the gains recovered give back the exposures of your catalog (−0.10, −0.06, −0.11, +0.80 for +0.78, +0.77 for +0.76);
  - the first attempt, with a free model instead of the table, only gave 2.45 on the held-out photos and went haywire on colors absent from the pairs (magenta almost gray);
  - the table is indeed that of the Portra preset's "Base". Your preset "B1 Base" calls another profile identifier, not found in the folder.

The Portra preset without any adjustment is **contrasty**: deep blocked shadows (21% of the blocks of the exports have a channel below 3/255), reds and blues more saturated than the scene, warm whites. The way you use it (lifted shadows, blacks, vibrance) is not in the target: it is the Portra preset itself.

**Best base** (WB 5,600 K):

| Base | Sat. / hue steps | Scenes | Skin | Chart |
|---|---|---|---|---|
| **Standard** | +2 / +2 | **3.17 (8.31)** | **2.22 (2.76)** | 4.99 (10.19) |
| Neutral | +3 / +2 | 3.33 (9.62) | 2.65 | 4.86 |
| Vivid | +1 / +2 | 3.44 (8.94) | 3.11 | 4.78 |
| Portrait | +3 / +2 | 3.39 (8.49) | 3.91 | 5.09 |
| Landscape | +2 / +3 | 3.47 (8.78) | 3.10 | 5.07 |
| Flat | +3 / +2 | 3.30 (10.32) | 3.57 | 5.88 |
| *Current "Portra 400" (Portrait, +1 / −1, brightness +1)* | | *5.95 (13.36)* | *8.21* | *6.90* |

Calculation on measurements. Standard wins, including on skin; your current Portra is twice as far from the Portra preset on the scenes and four times on skin.

**What remains.** Within the difference of 3.2, lightness is right (median L* difference under 2 in each lightness band) and so is saturation (chroma difference under 3). What is missing is the hue, which changes with lightness: shadows towards blue-green, highlights towards yellow-orange (difference of 5.6 between L* 15 and 35 and of 5.9 above L* 70, against 2.3 to 2.7 in the midtones). This is split toning, and a Picture Control has only one hue rotation for the whole image. **Out of reach.** Calculation.

**WB for U2.** Another WB does not compensate for this toning: 5,600 K remains the best compromise (3.17 on the scenes). At 6,250 K, skin gets closer (1.47), but the scenes move away (4.69). For a portrait mode, it is a possible choice: 6,250 K if skin comes first, 5,600 K for everything else. Calculation.

**Check against the author's Portra 400 scans** (`d750_analyse.py scans`, signature only, without a reference scene):
- 73 retouched scans: median L* 60, soft blacks (p5 at 10), white never pure (p99 at 94);
- 481 raw scans: median L* 51;
- the grays are slightly warm in all the bands (b* +1 to +4), shadows included.

Your retouched Portras are therefore lighter and softer than the pure Portra preset, and without cold shadows. If that is the look you want from the camera, the target becomes "Portra preset + your usual adjustments": another series of exports, with your adjustments, would be enough to compute it.

#### 3.6 bis Portra v2: "Portra spirit" (October 2026)

Thomas's request: a balance between the scanned Portras and the Portra preset as Thomas adjusts it, with more weight for the film.

**A measurement defect, corrected.** The exports of the Portra preset have grain. The uniformity filter of the blocks (JPEG standard deviation under 2.5 levels) therefore rejected almost all the blocks below mid-gray: 5 blocks kept out of 20,266 at −2 EV, 658 out of 33,897 at gray. The curve was measured only on the highlights, and guessed below: a jump from L\* 5 to 44 in one stop for the adjusted target, blocked blacks for the pure Portra preset. Verified. Correction: `cible-paires --grain` (threshold raised to 8 levels, uniformity still being ensured by the criterion on the NEF) and `--lisse 0.3` (penalty on jumps in the curve's slope). Portra v1 was therefore aiming at a target distorted in the shadows: the "blocked blacks" Thomas saw come from there at least in part.

**The target.** The Portra preset with Thomas's adjustments, measured on 22 NEF + export pairs (`portra-preset-regle.json`: 2.25 in the fit, 3.59 on the held-out photos; free model, without the preset's table). Then a "Portra spirit" blend ([`portra-esprit.json`](donnees-films/d750-seances/portra-esprit.json), `d750_cibles.melange_film`), weight 0.65 towards the film: lightness brought percentile by percentile from the exports (L\* 10.6 / 34.6 / 57.6 / 72.4 / 85.6 / 91.4) towards the retouched scans (9.8 / 36.2 / 60 / 77.2 / 89.6 / 94.2), and tint of the neutral tones towards that of the scans; the saturated colors keep those of the exports.

**Best base** (WB 5,600 K), median ΔE2000 (p90):

| Base | Sat. / hue steps | Scenes | Skin | Chart |
|---|---|---|---|---|
| **Standard** | +3 / +2 | **2.79 (5.36)** | **1.66** | 4.16 |
| Neutral | +3 / +1 | 2.59 (5.37) | 4.12 | 4.07 |
| Portrait | +3 / +1 | 2.77 (5.90) | 4.67 | 3.95 |
| Flat | +3 / +2 | 3.20 (7.10) | 3.71 | 3.97 |
| Landscape | +3 / +3 | 3.38 (5.88) | 3.00 | 4.71 |
| Vivid | +3 / +2 | 3.51 (6.13) | 2.50 | 4.77 |

Retained: **Standard, +3, +2**, WB 5,600 K in U2 (PORTRA 400 V2). Calculation on measurements. The saturation is at its limit (+3).

## 4. Black and white

For each profile: filter (none, yellow, orange, red, green), WB and custom curve optimized against the target. WB is explored widely only for Tri-X (U1); HP5 and FP4 go into C slots, without a stored WB.

### 4.1 Tri-X (U1)

| Filter, WB | Scenes | Skin | Chart |
|---|---|---|---|
| **None, 10,000 K** | **0.44 (1.97)** | 0.55 (1.18) | 1.08 (5.11) |
| None, 8,000 K | 0.53 (2.32) | 0.58 (1.38) | 1.16 (5.56) |
| None, 5,600 K | 0.83 (2.87) | 0.63 (1.55) | 1.43 (5.98) |
| Green, 10,000 K | 0.48 (2.44) | 0.69 (1.70) | 0.94 (4.15) |
| Yellow, 5,600 K | 0.75 (2.25) | 0.83 (1.11) | 0.85 (5.45) |
| Orange, 5,600 K (your current setting, with the v1 curve) | 2.34 (6.58) | 2.53 (3.79) | 2.19 (15.11) |
| Red, 5,600 K | 5.23 (12.02) | 3.34 (6.63) | 4.84 (25.68) |

Calculation on measurements. **Filter none, WB 10,000 K** (the camera's maximum): the criterion is met. Counter-intuitive but consistent with perspectives §3.3: "none" has too much blue for the preset, and a warm WB removes some. The optimum is at the edge of the range: fine-tuning towards A (amber) might still help, not tested. Known drawback: the NEF opens orange in Lightroom until the WB is put back.

### 4.2 HP5

Best: **filter none**: 2.36 (7.97) on the scenes, 0.83 on skin, 3.11 on the chart, at 5,600 K. The p90 stays high: the Ilford datasheet wants two thirds of blue (0.67), the camera gives 0.36 at best. Skies and blues stay too dark. A colder WB would help: 1.92 (6.00) at 4,000 K. **Out of reach: HP5's sensitivity to blue.** The tonality, for its part, is set on your scans (mid-gray clearly lighter than your current TRI-X, whites never pure).

### 4.3 FP4

Best: **filter none**: 2.12 (5.44) on the scenes, 0.57 on skin, 2.90 on the chart, at 5,600 K; 1.69 (4.08) at 4,000 K. Same limit as HP5, less marked. The first reading of your FP4 scans (much lighter, only 20 previews) is not used: signal too weak, and too dependent on the subjects. The curve therefore follows the Ilford datasheet.

---

## 5. The nine recipes (first delivery)

Files: [`recettes/d750-v1/usb/*.json`](../recettes/d750-v1/usb/), in the v0 format (`picture_control.py bloc`), with their summary [`resume.json`](../recettes/d750-v1/resume.json) and a [README](../recettes/d750-v1/README.md). The curves are tables of 257 values (`"lut"`), computed for the luma.

### 5.1 Table

| C- | Name | Base | Sat. | Hue | Filter | Sharpening, clarity | Recommended WB | Scenes | Skin | Chart |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | KODACHROME V2 | Standard | −1 | −3 | | 4, +1 | **6,250 K** | 2.81 (4.85) | 0.60 | 3.26 |
| 2 | CLASSIC CHROME V1 | Standard | −1 | −2 | | 3, 0 | 5,600 K | 1.29 (2.56) | 0.93 | 2.27 |
| 3 | CLASSIC NEG V1 | Standard | 0 | 0 | | 3, 0 | 5,600 K | 4.16 (6.04) | 1.59 | 4.77 |
| 4 | POSITIVE V1 | Standard | +2 | −2 | | 3, 0 | 5,600 K | 2.62 (4.31) | 1.15 | 2.61 |
| 5 | PORTRA 400 V2 (U2) | Standard | +3 | +2 | | 4, 0 | **5,600 K** | 2.79 (5.36) | 1.66 | 4.16 |
| 6 | HASSELBLAD V1 | Standard | +1 | −3 | | 3, 0 | 5,600 K | 2.30 (3.82) | 1.07 | 4.14 |
| 7 | TRI-X V1 (U1) | Monochrome | | | none | 5, +1 | **10,000 K** | 0.46 (1.89) | 0.45 | 1.06 |
| 8 | HP5 V1 | Monochrome | | | none | 4, −1 | 5,600 K | 2.42 (8.26) | 0.84 | 3.14 |
| 9 | FP4 V1 | Monochrome | | | none | 4, 0 | 5,600 K | 2.18 (5.59) | 0.58 | 2.90 |

Kodachrome and Portra: v2, against their new targets (§3.5 bis, §3.6 bis). For the seven others, the delivery keeps the settings below, with curves recomputed after the corner correction at 28 mm; the up-to-date figures are in [`resume.json`](../recettes/d750-v1/resume.json) (Classic Chrome 1.35, Classic Neg 4.41, Positive 2.36, Hasselblad 2.23, Tri-X 0.44, HP5 2.19, FP4 2.11 on the scenes).

Predicted differences against the target, median ΔE2000 (p90), with the colorimetry of the critical pass (§7): the settings are those of the first pass, the figures move by 0.1 to 0.4. These are predictions: calculation on measurements, to be checked (§6). The "scenes" differences are measured on the blocks that were used in the optimization, so slightly optimistic; the held-out batch 5 gives 1.46 instead of 1.15 for Classic Chrome (first pass).

Sharpening and clarity are not measured by the sessions (uniform blocks). They take over the author's current Picture Controls when they exist (Kodachrome 4 and +1, Tri-X 5 and +1, HP5 4 and −1, Portra 4 and 0), otherwise Standard's default value (3) and zero clarity.

!Previews

*Figure 5. Crankset (batch 3): on the left the target, on the right the JPEG predicted by the model for each recipe, from the same NEF.*

### 5.2 What remains out of reach of a Picture Control

A Picture Control has only global settings: a base, a single chroma gain and rotation, a curve on the luma. No matrix, no per-hue correction, no per-channel curve. In practice:
- **Classic Neg**: changes of hue and saturation that depend on color and lightness. A difference of 4 that will not come down with a Picture Control.
- **Hasselblad and Positive**: the rotation wanted hits the limit (−3 for Hasselblad); the saturated colors of the chart stay far off (p90 6.6 and 8.5).
- **Kodachrome**: without a colder WB, 4 to 4.7; with one, 2.4. The rest would require per-hue corrections.
- **HP5, FP4**: the films' sensitivity to blue (§4.2).
- **All of them**: very vivid colors leave the sRGB gamut of the JPEG, hence the p90s on the chart.

### 5.3 The Portra

Computed on the Portra preset target (§3.6): **Standard, saturation +2, hue +2, curve**, WB 5,600 K in U2. Sharpening 4 and clarity 0, taken over from your current "Portra 400" (Portrait, saturation +1, hue −1, brightness +1, which the model reproduces to 0.98 once brightness +1 is measured). Predicted difference from the Portra preset: 3.2 on the scenes and 2.2 on skin, against 6.0 and 8.2 for the current setting. The remaining part is the Portra preset's cold shadows / warm highlights toning.

### 5.4 White balance for U1 and U2

| Mode | Profile | Recommended fixed WB | Why | Status |
|---|---|---|---|---|
| U1 | TRI-X V1 | **10,000 K** | removes blue from the "none" mix, which has too much for the preset: from 0.83 to 0.44 | calculation |
| U2 | PORTRA 400 V1 | **5,600 K** (6,250 K if skin comes first) | best compromise against the Portra preset: 3.17 on the scenes, 2.22 on skin; 6,250 K: 4.69 and 1.47 | calculation |

Outside the U modes: Kodachrome at 5,000 K (§3.5), the others at 5,600 K, the WB of the session and of the calculation. HP5 and FP4 would gain from a cold WB (4,000 K), but this is not a setting one keeps in a C slot.

---

## 6. Is a 3rd batch needed?

**No further calibration batch.** The bases, the sliders, the filters and the custom curve are measured and the model predicts the photographed v0s to within 0.5-1.4 of ΔE. One more batch would only bring:
- the ±2 and ±1 saturation steps of the bases other than Standard and Neutral, interpolated today. Only Neutral −2 (Kodachrome) and Standard +2 (Positive) are used, between two measured steps;
- the climb to white beyond +2.3 EV;
- brightness, which no recipe uses any more.

**A short control batch, on the other hand, yes, before writing C-1 to C-9.** It checks three things the session could not see:
1. saturation and hue combined with a curve (hypothesis of §2.4);
2. the kelvin → coefficients conversion (Kodachrome at 5,000 K, Tri-X at 10,000 K), to be read in the `WB_RBLevels` of the NEFs;
3. the real difference of each recipe from its target.

Plan ready: `python3 outils/d750_seance.py plan <folder> --lot v1`, 10 shots (the nine recipes and the 5,600 K variant of Kodachrome), in C-9 like the sessions.
- **Scene**: the crankset (batch 3: 135 mm, without lens correction, the best fit), then if possible the face.
- **WB**: 5,600 K, except for KODACHROME V1 (5,000 K) and TRI-X V1 (10,000 K). The tool does not set the WB: it has to be changed by hand before these two shots, or one pass made per WB.

The analysis of this batch is already written: `d750_analyse.py validation` compares each shot with the model and with its target. If the measured differences follow those of §5.1 (to within 0.5), the v1 recipes are the final ones.

**Control batch done** (photographed in October 2026 in the evening, analyzed in October with `outils/mesures_reelles.py`): results in [`resultats-mesures.md`](resultats-mesures.md). Eight recipes follow their prediction to within 0.6; Tri-X does not, because the real gains of the WB at 10,000 K (R 1.308, B 0.804, read in the NEF) are warmer than those computed here: v2 proposed in [`recettes/d750-v2/`](../recettes/d750-v2/README.md). The −2 saturation step of Neutral, interpolated, is in reality worth a gain of 0.80 (0.72 predicted). Saturation and hue do combine well with the curve (hypothesis of §2.4 verified).

---

## 7. Critical pass

Requested by Thomas after the previews ("the green is rather different on your Portra"): are there still points to gain?

### 7.1 Where the difference lies: by hue

Predicted difference against the target, by hue sector of the target (scenes and chart), v1 recipes. Tool: `d750_analyse.ecarts_par_teinte`.

| Profile | red | orange, skin | yellow | green | cyan | blue | neutrals |
|---|---|---|---|---|---|---|---|
| Classic Chrome | 1.8 | 1.3 | 4.1 | **3.7** | 3.5 | 4.3 | 1.1 |
| Classic Neg | 4.4 | 3.5 | 5.5 | **10.4** | 2.7 | 6.2 | 5.0 |
| Positive | 2.4 | 3.0 | 3.2 | **6.2** | 2.2 | 4.7 | 1.4 |
| Hasselblad | 2.6 | 1.8 | 2.6 | **4.7** | 4.5 | 5.5 | 2.8 |
| Portra | 4.7 | 2.3 | 4.1 | **13.0** | | 6.0 | 3.9 |
| Kodachrome (5,000 K) | 5.0 | 1.8 | 3.3 | **5.6** | | 4.5 | 2.5 |

Median ΔE2000, colorimetry of §7.2. Calculation.

**Green is the weak point of all the profiles.** The D750 renders greens yellower (9 to 21°), more saturated (×1.15 to 1.55) and, for Portra, lighter (+11 L*) than all the targets.
- It is not the model of the camera: its greens are reproduced to within 0.19. Verified.
- Part of it came from my sensor → real color conversion (§7.2), corrected.
- The rest is the base itself: saturation and hue are set for the whole image at once, and the curve only touches lightness. Making greens darker and bluer without touching skin is not possible with a Picture Control. It shows most for Portra: the Portra preset darkens and mutes greens more than all the other targets.

### 7.2 What was tried

| Lead | Result | Retained? |
|---|---|---|
| **Scene colorimetry**: root-polynomial of order 2 instead of the 3 × 3 matrix (constrained neutrals) | chart: 1.20 in cross-validation (4 folds) against 1.62; bias of the greens 4.0° → 1.6°, cyan-greens 7.8° → 2.9° | **yes**: more accurate targets; the settings of the nine recipes do not change, the predicted differences move by 0.1 to 0.4 (§5.1) |
| Quarter steps of saturation and hue (the USB block accepts them) | the continuous optimum does no better than the whole steps (Classic Chrome 1.29 continuous against 1.15 whole, first pass; the same elsewhere to within 0.1) | no: nothing to gain, and the effect of quarters on the camera is not verified |
| Finer curve (24 or 32 nodes instead of 16) | ±0.05 | no |
| More weight for rare hues (greens) in the optimization | Portra: green 13.0 → 10.7, but scenes 3.2 → 3.9 and skin 2.2 → 4.0; Classic Chrome: green 3.7 → 3.6 for 1.26 → 1.51 on the scenes | no: loses more than it gains |
| Green-magenta fine-tuning of the WB (U2, Portra) | no shift beats 5,600 K without fine-tuning | no |
| Green-magenta fine-tuning (U1, Tri-X) | +0.1 (more green): 0.44 instead of 0.46 on the scenes | no: below the precision, and the effect of a G-M step is not measured |
| Kodachrome: WB 4,700 to 5,300 K, green-magenta fine-tuning | 4,700 K Standard: 2.02 on the scenes but 1.49 on skin and 3.37 on the chart; 5,000 K Neutral remains the best overall | no |
| Tri-X: green filter instead of none, at 10,000 K | 0.49 (1.72) against 0.46 (1.89): score difference of 0.05 | no: a tie, "none" is kept |

**Conclusion: v1 is at the ceiling of what a Picture Control can do against these targets.** The remaining differences come from what the Picture Control does not have: a per-hue correction (greens) and a toning that varies with lightness (Portra, Classic Neg). Only the control batch (§6) can still move the recipes, if it shows a difference between the model and the camera.

## 8. Reproducing

```
# your batches, sorted by d750_seance.py ranger, in data/lotN
python3 outils/d750_blocs.py extraire data/lot1 blocs/lot1.npz           # same for batches 3, 4, 5
python3 outils/d750_blocs.py extraire data/lot2 blocs/lot2.npz --distorsion -0.0165,-0.22803,0.61979
python3 outils/d750_analyse.py modele blocs res/modele.json
python3 outils/d750_analyse.py bases blocs res/modele.json status_A res/bases.json
python3 outils/d750_analyse.py nb blocs res/modele.json res/nb.json
python3 outils/d750_analyse.py balance blocs res/modele.json status_A res/balance.json "KODACHROME:PAYSAGE,KODACHROME:NEUTRE,KODACHROME:STANDARD,HP5:NONE,FP4:NONE,CLASSIC NEG:STANDARD"
python3 outils/d750_analyse.py validation blocs res/modele.json status_A res/validation.json
python3 outils/d750_analyse.py recettes res/bases.json,res/bases-portra-esprit.json res/nb.json res/validation.json res/balance-kodachrome-spektrafilm.json recettes/d750-v1   # October delivery (Kodachrome and Portra v2)
python3 outils/d750_figures.py blocs res status_A data/lot3/rangees/01-BASE_STANDARD.NEF recherche/figures
```

(In these commands the base keys stay in French: NEUTRE = Neutral, SATURE = Vivid, PAYSAGE = Landscape, UNIFORME = Flat.)

Critical pass: the same commands with the default colorimetry (root-polynomial, `COLORIMETRIE` in `d750_analyse.py`); `balance … --kelvins … --vm …` for the green-magenta fine-tuning, `evaluer_recettes` and `ecarts_par_teinte` for the tables of §7.

The outputs of this analysis (`modele.json`, `bases.json`, `nb.json`, `balance.json`, `validation.json`) are in [`donnees-films/d750-seances/`](donnees-films/d750-seances/): the recipes and the figures can be rebuilt from them without the images.

Portra: `d750_blocs.py paires <folder of the pairs> blocs/portra.npz`, then `d750_analyse.py cible-paires blocs/portra.npz recherche/donnees-films/d750-seances/portra-preset.json --look "<Base profile of the Portra preset>.xmp"`, and `bases … PORTRA`. The Portra preset is not in the repository (no file or code from this preset is redistributed): the commands that compute the Portra target look for it in the folder given by the environment variable `D750_LOOKS`.

`status_A/`: Status A responses from agx-emulsion, see the header of `kodachrome.py`. Batch 2 takes over batch 1's distortion (too few points on the face). Total time on 4 cores: about 1 h 30, including 40 min of block extraction.
