# Kodachrome, FP4 Plus (and HP5, Tri-X): published data and numerical targets for the D750's Picture Controls

Research from October 2026 for Thomas's "production" D750 (firmware intact). Same approach as [hp5-donnees-film.md](hp5-donnees-film.md), which is not modified here. Numerical data in [`donnees-films/`](donnees-films/), tools in [`outils/`](../outils/).

Status conventions (the same as for HP5):
- **verified**: read in a cited source, or extracted as is from a PDF;
- **hypothesis**: deduction, indirect reading or unconfirmed value;
- **calculation**: figure produced for this report from verified sources and hypotheses named alongside; it is a quantified hypothesis, not a measurement.

Access to the sources: from the container, the Kodak and Ilford sites answer 403 (anti-bot) and the Wayback Machine cuts the connections; the datasheets were read in the copies on 125px.com (an archive of technical datasheets). SHA-256 fingerprints of the PDFs read in the JSON files. No downloaded binary was executed; the code of the third-party repositories was read, never run.

## What matters most

1. **The graphs in the Kodak datasheets and in the 2004 Ilford datasheet are vector graphics.** The curves were read directly from the PDF (polylines converted into axis units), without digitizing by eye: zero calibration residual on the density axes, less than 1 nm on the wavelengths. Two independent published digitizations (agx-emulsion, spectral_film_lut) agree to 0.005 in density and 0.01 in log sensitivity (medians). Verified.
2. **Kodachrome 64, neutral curve**: average slope 1.42 to 1.52 (Status A), Dmin 0.18 to 0.20, useful latitude of about 3.6 EV (from Dmin + 0.2 to D 2.0). An 18% gray exposed with a light meter comes out at **D 0.99 above the film white, that is L\* 38 (about 90/255)**: the slide is dense. The curve can be transposed as it is into a custom curve. Verified (datasheet); setting of the gray: hypothesis; rendering: calculation.
3. **Kodachrome, color: the hue drifts change sign depending on the hue** (spectral model on the datasheet, K64): yellows and greens rotate by +13 to +19° towards cyan, blues by −10°, magentas by −15°, reds by −6°. The best global hue setting is 0; global hue and saturation gain only 0.5 of median ΔE2000 (5.5 → 5.0). **A Picture Control carries only Kodachrome's curve and density, not its palette.** Calculation.
4. **The model cannot quantify absolute saturation**: without interlayer effects (unpublished for K-14), it renders Kodachrome *less* saturated than the scene (×0.79 at equal tonality), which its reputation contradicts. Saturation is therefore set on the camera, not on this figure. Strong hypothesis, named.
5. **Gamut measured by Kodak on real Kodachrome** (IT8 Q-60K3 chart, 1999): chroma up to 68 in the reds, 102 in the yellows, 85 in the greens, but **23 at most in the cyan blues (hues 240 to 270°)**; 11.7% of the patches are outside sRGB, so out of reach of an sRGB JPEG. Verified (Kodak data); reading: calculation.
6. **FP4 Plus: spectrally almost an HP5** (median ΔL\* 1.1 between the two datasheets). Mix in linear sRGB **0.12 / 0.27 / 0.61**, very blue; as for HP5, no Monochrome filter comes close to it, and "none" remains the least bad (median ΔL\* 7.5). Ilfotec HC 1+31 curve: slope 0.68 (HP5: 0.59), fog 0.08, **shoulder at D 1.87** about 2.8 log above the speed point. Verified (datasheet); mix and differences: calculation.
7. **The Ilford FP4 Plus datasheet in force (November 2018) publishes neither granularity, nor MTF, nor contrast index, and only one curve** (Ilfotec HC 1+31); its two graphs are those of the 2004 datasheet. Verified.
8. **HP5 and Tri-X reread in the same way (§4)**: the project's hand digitizations were right (differences invisible in a JPEG, mixes identical to ±0.002). The real contribution is Tri-X according to development: eight published curves (D-76 and T-MAX, 6 to 12 min), from soft to hard rendering; the D750's curve must follow Thomas's developer and time. Verified (extraction); targets: calculation.

## 1. Sources

| Source | URL | Date | What it gives exactly | Reliability |
|---|---|---|---|---|
| Kodak, *KODACHROME 25, 64, and 200 Professional Films*, E-55 | https://125px.com/docs/film/kodak/e55-1996_12.pdf | Dec. 1996 ("Major Revision 12-96") | 8 pp.; per film: R, G, B characteristic curves (Status A, daylight), spectral sensitivities of the three layers (D = 1.0 E.N.D.), normalized spectral dye densities (visual neutral D = 1.0 at 3,200 K), MTF, RMS granularity; EI with filters, reciprocity, flash guides, fluorescent filtrations | manufacturer; vector graphs, extracted exactly. Verified |
| Kodak, E-55, later revisions | https://125px.com/docs/film/kodak/e55-2003_08.pdf, https://125px.com/docs/film/kodak/e55-2009_06.pdf | August 2003, June 2009 | same curves (same extremes, same spectral maxima); 2009: discontinuation notice, Ektar 100 and E100G suggested as replacements | verified |
| Kodak, official E-55 | archive copy located: https://web.archive.org/web/20190825122446/https://www.kodak.com/global/en/professional/support/techPubs/e55/e55.pdf | captured 2019-08-25 | not read (Wayback inaccessible from the container) | hypothesis: identical to the 2009 one |
| Kodak, *KODACHROME 64 and 200 Films*, E-88 (consumer) | https://125px.com/docs/film/kodak/e88-2009_06.pdf (and 1998, 2002, 2005) | 1998 to June 2009 | 2009: K64 and K200 curves identical to E-55 | verified |
| Kodak, IT8.7/1 chart Q-60K3, file K3199910.Q60 | https://github.com/gingerbeardman/Kodak-Q60-IT8-Reference-Files (R&D repository, 2020-03-04) | batch of Oct. 1999, file of 2000-03-08 | XYZ and Lab (D50, opal reference ISO 5-2) of 264 patches, batch average, "Kodachrome product family"; rights: Kodak | manufacturer measurement; data, not a scene rendering. Verified |
| Giorgianni, Madden, Kriss, *Digital Color Management*, 2nd ed., Wiley, 2009, p. 335 | digitization published in agx-emulsion, R&D repository (March 2026), `agx_emulsion/data/densitometer/status_A/` | 2009 / 2026 | Status A spectral responses (R, G, B), linear | third-party digitization; sensitivity tested (§2.4). Acceptable hypothesis |
| A. Volpato, agx-emulsion then spektrafilm | https://github.com/andreavolpato/spektrafilm (= agx-emulsion), last commit June 2026 | 2025 to 2026 | profile `kodak_kodachrome_64.json` (v0.3.2, May 2026); original CSVs digitized on the June 2009 E-88 (commits 821a8d6, 8ee856d, February 2026); GPL-3.0 code, CC BY-SA 4.0 profiles | hand digitization of the datasheet; agrees with the extraction (0.005 in density). Verified |
| J. Lohse, spectral_film_lut | https://github.com/JanLohse/spectral_film_lut, R&D repository (October 2026) | 2026 | `reversal_film/kodachrome_64.py`: sensitivities, curves, densities, MTF, RMS 10, digitized (Status A); also dye transfer prints; MIT license | agrees (0.009 in log sensitivity). Verified |
| W-Mai, filmr (Rust) | https://github.com/W-Mai/filmr, R&D repository (May 2026) | 2026 | parametric Kodachrome 25 and 64 presets: "RMS 7", "Dmin 0.10", "Dmax 3.6", gamma 1.42; source: "Kodak Technical Data" without further detail | contradicts the datasheet (RMS 10, Dmin 0.18 to 0.20): weak. Verified (reading of the code) |
| G'MIC, "Kodachrome" color presets (HaldCLUT) | https://gmic.eu/color_presets/ | undated | appearance LUTs, undocumented origin | taste; not examined in detail |
| Fuji X Weekly (R. Roesch), Kodachrome 64 recipes | https://fujixweekly.com/2019/08/02/my-fujifilm-x-t30-kodachrome-64-film-simulation-recipe/ ; https://fujixweekly.com/2020/09/02/with-other-film-simulations-kodachrome-64/ ; https://fujixweekly.com/2022/11/28/kodachrome-64-fujifilm-x-t5-x-trans-v ; https://fujixweekly.com/2024/01/25/mccurry-kodachrome-a-fujifilm-x-trans-iv-film-simulation-recipe | 2019 to 2024 | X-T30: Classic Chrome, DR400, H +1, S +2, color 0, NR −4, sharpness +2, weak grain, weak Color Chrome, daylight WB R +2 B −5, +1/3 to +1 EV; X100V variant (2020, R. Guzman): DR200, H 0, S 0, color +2, clarity +3 | by eye, without measurement; read from a search summary, not reread on the page |
| Wikipedia, *Kodachrome* | https://en.wikipedia.org/wiki/Kodachrome | read in October 2026 | 1935; K-14 and Kodachrome 25 and 64 in 1974; discontinued: K25 2002, K200 2007, K64 announced on 2009-06-22; last processing (Dwayne's Photo) on 2010-12-30 | secondary; dates only |
| Nikon, *D800 Technical Guide, Picture Control* | https://download.nikonimglib.com/archive3/lhXO000b2U4Z03mDIHM65Qpykj23/D800_TG_PC_(En)01.pdf | 2012 | Hue slider: negative = reds towards purple, blues towards green, greens towards yellow; positive = the reverse (rotation of the wheel) | read from a search summary; assumed valid for the D750: hypothesis |
| Hanson et al., *JOSA* 42, pp. 663 to 669 (1952) | cited by Kodak and Fuji patents (USPTO 4788132, 6746834) | 1952 | origin of the concept of the interimage effect (saturation increased by neighboring layers) | not read; context only |
| Ilford, *FP4 Plus*, Fact Sheet | https://125px.com/docs/film/ilford/FP4+-200404.pdf | April 2004 | tungsten spectrogram 2,850 K and characteristic curve (Ilfotec HC 1+31, 8 min), vector graphics | manufacturer; extracted exactly. Verified |
| Ilford, *ILFORD FP4 Plus Technical Information* | official: https://www.ilfordphoto.com/amfile/file/download/file/1919/product/687/ ; read: https://125px.com/docs/film/ilford/FP4-Plus_201811.pdf | Nov. 2018 (PDF of 2019-09-16) | same graphs as images; reciprocity t^1.26; development times (31 developers or dilutions, EI 50 to 200) | verified |

Nothing was found published on the scene → slide colorimetry of Kodachrome (a chart photographed on Kodachrome with its values, or a measurement of the K-14 interimage effect). This is the data most sorely missing. Verified (absence in this research, not a proof that it does not exist).

## 2. Kodachrome

### 2.1 Data from datasheet E-55 (1996)

Extraction: [`outils/fiches_vectorielles.py`](../outils/fiches_vectorielles.py); complete data: [`donnees-films/kodachrome-e55-1996.json`](donnees-films/kodachrome-e55-1996.json) (raw points of each curve, calibrations, conditions, figures from the text).

| | Kodachrome 25 (PKM) | Kodachrome 64 (PKR) | Kodachrome 200 (PKL) | Status |
|---|---|---|---|---|
| Daylight EI; 3,200 K + 80A; 3,400 K + 80B | 25; 6; 8 | 64; 16; 20 | 200; 50; 64 | verified |
| Diffuse RMS granularity (D 1.0, 48 µm) | 9 | 10 | 16 | verified |
| Exposure of the curves | 1/25 s | 1/50 s | 1/100 s + ND 0.20 | verified |
| Dmin R / G / B | 0.18 / 0.16 / 0.16 | 0.18 / 0.19 / 0.20 | 0.21 / 0.20 / 0.20 | verified |
| Density at the left end of the plot R / G / B (not yet the Dmax plateau) | 3.77 / 3.46 / 3.36 at log H −1.8 | 3.68 / 3.45 / 3.33 at −2.4 | 3.51 / 3.22 / 3.14 at −2.81 | verified |
| Average slope R / G / B (Dmin + 0.2 to D 2.0) | 1.56 / 1.48 / 1.40 | 1.52 / 1.49 / 1.42 | 1.44 / 1.46 / 1.39 | calculation |
| Maximum slope | 2.2 to 2.4 | 2.2 to 2.4 | 2.2 to 2.5 | calculation |
| Range Dmin + 0.2 → D 2.0 (G) | 1.11 log (3.7 EV) | 1.08 log (3.6 EV) | 1.10 log (3.7 EV) | calculation |
| Range Dmin + 0.1 → D 3.0 (G) | 1.79 log (5.9 EV) | 1.74 log (5.8 EV) | 1.81 log (6.0 EV) | calculation |
| Sensitivity maxima (blue / green / red) | 427 / 551 / 649 nm | 423 / 551 / 649 nm | 438 / 555 / 661 nm | verified |
| Width at half maximum (blue / green / red) | 420 to 458 / 530 to 583 / 616 to 661 nm | 412 to 458 / 530 to 572 / 627 to 661 nm | 413 to 468 / 530 to 571 / 627 to 674 nm | calculation |
| Dye maxima (yellow / magenta / cyan) | 444 / 540 / 641 nm | 442 / 540 / 642 nm | 445 / 540 / 645 nm | verified |
| MTF: maximum; 50% | 139% at 8 c/mm; 42 c/mm | 123% at 9 c/mm; 38 c/mm | identical to the 64 on the datasheet (graph reused, hypothesis) | verified (reading) |
| Reciprocity | 1/10 and 1 s: +1/2 EV | 1/10 s: +1/3 EV; 1 s: CC05R | 1/10 s: +1/2 EV; 1 s: CC10Y | verified |
| Push processing | not recommended | not recommended | EI 500 and 800; magenta-red drift | verified |

Remarks:
- The R curves are 0.1 to 0.3 denser than B in the midtones (K64 at log H −0.9: 1.45 / 1.27 / 1.16) whereas the datasheet's visual neutral reads R 1.19, G 1.10, B 1.06 in Status A for D 1.0: the datasheet's neutral scale has a little more cyan than a visual neutral. Calculation (Giorgianni's Status A).
- The datasheet says that the three Kodachromes are scanned with "a single tone scale and a single color correction" (paraphrase). Verified.
- The model closes well: the sum of the three normalized dyes gives back the datasheet's "visual neutral" to within 0.03, and this neutral is indeed neutral under D50 as well as under 3,200 K (a\*, b\* within ±0.7). Calculation.

### 2.2 Method of the model

[`outils/kodachrome.py`](../outils/kodachrome.py), results in [`donnees-films/kodachrome-cibles.json`](donnees-films/kodachrome-cibles.json).

1. Exposure of each layer: reflectance × D55 daylight × sensitivity of the layer (datasheet curves, zero outside the plot), relative to a neutral gray. The 18% gray receives log H = log10(q·K/S) = log10(0.65 × 12.5 / ISO), that is −0.90 for K64 (light meter calibration, ISO 2720). **Hypothesis**: the text of ISO 2240 (speed of reversal films) is not freely accessible, hence this setting; it is tested at ±1/3 EV.
2. Integral Status A curves converted into dye amounts (analytical densities): for each log H, we solve D_StatusA(Σ a_j · dye_j) = (R, G, B); zero residual difference.
3. Each layer follows its own curve according to its own exposure; spectral density = Σ a_j · dye_j. **Strong hypothesis: no interlayer effect.** K-14 probably has one (the first, black-and-white developer acts on the three layers), but nothing is published to quantify it.
4. Viewing: 5,000 K light table (D50, as the datasheet says) or projector at 3,200 K ("P3200" variant); white = film at Dmin, adapted to D65 (Bradford), like a scan balanced on the film white. Scene: seen under D55, adapted to D65. Comparison in CIELAB D65.
5. Colors tested: ColorChecker (Ohta) and 600 random smooth spectra (the same as `films_nb.reflectances`). Two references: the scene as it is, and the scene "at the same tonality" (its chromaticity, its luminance passed through the film's neutral curve), which isolates what the film does to colors beyond its curve.

### 2.3 Neutral tone curve (numerical target)

Encoded sRGB output (luminance, film white = 255) as a function of the scene exposure in EV around the 18% gray. Calculation. Two settings: **light meter** (real density of the slide) and **gray at 118** (exposure shifted by +0.55 EV for K64, +0.60 for K25, +0.57 for K200, so that the gray comes out as in a standard rendering). Reference column: the scene encoded in sRGB without a curve.

| EV | pure sRGB | K25 light meter | K64 light meter | K200 light meter | K25 gray 118 | K64 gray 118 | K200 gray 118 |
|---|---|---|---|---|---|---|---|
| −4 | 21 | 4 | 5 | 6 | 5 | 6 | 7 |
| −3 | 33 | 7 | 8 | 9 | 13 | 14 | 14 |
| −2 | 60 | 20 | 21 | 21 | 33 | 35 | 35 |
| −1 | 85 | 45 | 49 | 48 | 70 | 70 | 71 |
| 0 | 118 | 88 | 90 | 90 | 118 | 118 | 118 |
| +1 | 162 | 139 | 143 | 140 | 171 | 172 | 169 |
| +2 | 221 | 190 | 194 | 191 | 215 | 217 | 216 |
| +3 | 255 (clipped) | 229 | 232 | 232 | 247 | 246 | 246 |

Reading: with the gray set equal, Kodachrome has clearly more contrast than the scene encoded in sRGB (−1 EV: 70 against 85; +1 EV: 172 against 162), shadows that collapse below −3 EV, and a soft shoulder up to +3 EV. The three films have almost the same curve (difference ≤ 4/255), as the datasheet says. Table of 257 values (encoded sRGB input) for both settings in the JSON (`cible_tonale`), **on the hypothesis that the camera's base renders the scene in pure sRGB**: to be recomposed with the D750's measured base curve (calibration step of the instructions).

### 2.4 Color: saturation and hue drifts (calculation, K64 first)

By hue sector of the scene (600 spectra + chart, chroma > 10), film against scene "at the same tonality", D50 light table; hue in CIELAB degrees (positive = direction red → yellow → green → blue):

| Sector (scene hue) | K64: hue shift | K64: chroma × | K25: hue | K200: hue | K64 under 3,200 K: hue, chroma |
|---|---|---|---|---|---|
| red (0 to 45°) | −5.7° | 0.86 | +8.1° | +2.5° | −4.0°, 0.89 |
| orange, skin (45 to 75°) | +5.9° | 0.63 | +17.6° | +12.8° | +6.3°, 0.64 |
| yellow (75 to 105°) | +12.9° | 0.67 | +15.3° | +15.2° | +14.9°, 0.68 |
| green-yellow (105 to 135°) | +17.1° | 0.69 | +11.7° | +15.1° | +21.0°, 0.73 |
| green (135 to 165°) | +19.1° | 0.74 | +11.6° | +13.9° | +23.0°, 0.81 |
| cyan-green (165 to 200°) | +13.7° | 0.83 | +11.0° | +11.7° | +15.8°, 0.94 |
| cyan (200 to 235°) | +1.1° | 0.90 | +1.0° | +2.9° | +0.2°, 1.01 |
| blue (235 to 290°) | −10.3° | 0.83 | −6.3° | −11.7° | −13.4°, 0.90 |
| violet (290 to 330°) | −6.3° | 0.85 | −5.6° | −10.5° | −6.9°, 0.84 |
| magenta (330 to 360°) | −15.2° | 0.74 | −8.0° | −15.5° | −13.0°, 0.75 |
| **overall (median)** | **10.2° in absolute value** | **0.79** | 10.6° | 10.7° | 11.6°, 0.83 |

What stands out, in order of robustness:
- **Direction of the drifts** (the three films, both viewings): yellows, greens and cyan-greens rotate towards cyan by +11 to +23°; blues, violets and magentas rotate the other way, by −6 to −15°; cyans do not move. Reds waver (−6° on K64, +8° on K25). Calculation.
- **Relative saturation**: blues, cyans and reds keep the most chroma (0.83 to 0.90), yellows and oranges lose the most (0.63 to 0.67). Chart patches (K64, at the same tonality): blue sky ×1.29, blue ×1.17, red ×1.10; yellow ×0.86, green ×0.85, foliage ×0.85. Calculation.
- **Skin**: light skin ×0.68 (paler), hue −8° on K64 (pinker) but +9° on K25 and +6° on K200; dark skin ×0.99. The sign changes from one film to another: not robust. Calculation.
- **Absolute value of the saturation**: unreliable (see point 4 of "What matters most"). Against the raw scene, the film is moreover darker by 10 L\* in median (density at the light meter setting), hence a median ΔE2000 of 10.8; at the same tonality, 5.5. Calculation.
- **Neutrals** (K64, D50, film white): slight cold cast in the midtones (18% gray: a\* −1.1, b\* −6.2; +1 EV: −3.5, −4.7), nothing in the blacks. With the Status A response shifted by ±5 nm, the b\* of the gray goes from −4.8 to −7.5: the direction holds. K25 and K200: weaker and greener (a\* −2 to −3, b\* −2). Calculation.
- **Check against the Q-60K3 chart** (grays of a Kodachrome slide measured by Kodak, brought back to the film white): clearly green highlights (a\* −12 to −14 around L\* 75 to 85, b\* +2 to +4), magenta-blue shadows (a\* +3 to +5, b\* −3 to −4.5). Same direction as the model on a\* (green in the highlights, magenta in the shadows), stronger amplitudes. Reservation: an IT8 chart is made to target densities, not photographed; it is an indication of what the dyes give, not a measurement of how a scene gray is rendered. Verified (data); interpretation: hypothesis.

Sensitivity: at ±1/3 EV, the relative chroma moves by 0.02 and the hue shifts by about 1°. Calculation.

### 2.5 Measured gamut (Q-60K3 chart, Kodak)

Maximum chroma by hue sector, film white brought to D65 (calculation on [K3199910.Q60](https://github.com/gingerbeardman/Kodak-Q60-IT8-Reference-Files)):

| Hue (°) | 0 to 30 | 30 to 60 | 60 to 90 | 90 to 120 | 120 to 150 | 150 to 180 | 180 to 210 | 210 to 240 | 240 to 270 | 270 to 300 | 300 to 330 | 330 to 360 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C\* max | 68 | 75 | 102 | 89 | 85 | 71 | 58 | 38 | **23** | 67 | 73 | 80 |
| L\* at this max | 40 | 28 | 84 | 85 | 60 | 60 | 74 | 53 | 21 | 30 | 35 | 46 |

Reading: the Kodachrome dyes can make very saturated reds, magentas, yellows and greens, and deep violet blues, but **no saturated cyan-blue** ("azure" sky): this is the most characteristic constraint of the palette, consistent with the shift of blues towards violet. 28 of the 240 color patches (11.7%) are outside sRGB: the D750's sRGB JPEG cannot render them (Adobe RGB would extend part of it: hypothesis). Verified (data); reading: calculation.

### 2.6 What a Picture Control can and cannot reproduce

| Kodachrome trait | Global setting | Verdict | Status |
|---|---|---|---|
| Neutral curve (strong contrast, dense shadows, soft shoulder) | custom curve, table §2.3 | achievable | calculation (target); fidelity: to be measured |
| Density of the slide at the light meter setting (gray at L\* 38) | curve set to "light meter", or exposure compensation | achievable; it is a choice | hypothesis |
| Overall saturation | Saturation slider | achievable, but **value to be set on the camera**: the model does not quantify it reliably | hypothesis |
| Hue drifts (yellows and greens towards cyan, blues and magentas towards violet and red) | Hue slider: uniform rotation of the whole wheel (Nikon D800 technical guide) | **out of reach**: opposite signs depending on the sector; optimal rotation 0° | calculation |
| Saturation by sector (blues and reds held, yellows and oranges muted) | none | out of reach | calculation |
| Cast of the neutrals according to tonality (green highlights, magenta shadows) | WB (only in U1 or U2): a single shift | out of reach, except an average cast | calculation and Kodak data |
| Gamut (11.7% outside sRGB; no saturated cyan-blue) | none; the lower limit (weak cyan-blue) is poorly imitated by overall saturation | out of reach | calculation |
| Sharpness (MTF 123 to 139% around 8 c/mm) | sharpening, clarity | partial, to be measured as for HP5 (§5.4 of the HP5 report) | hypothesis |

Summary figure (K64, reference at the same tonality, calculation): curve alone median ΔE2000 5.5 (90th percentile 10.3); curve + best global saturation and hue 5.0 (9.0). **What the curve does not do, the rest of the sliders hardly make up for.**

Opinion: Kodachrome will be the least faithful of the nine profiles. What can be held: the curve, the density and a saturation level chosen by eye on the trials. The palette itself (violet blues, yellows and greens pulled towards cyan, pale skin) requires a correction per hue sector, which implies the firmware (the 16 sectors of the D40's V1) or post-processing. The Fujifilm "Kodachrome 64" recipes do the same, moreover: Classic Chrome, a WB shifted towards red and yellow (R +2, B −5) and some saturation, without claiming the per-hue drifts.

## 3. Ilford FP4 Plus

### 3.1 Data from the datasheet

Complete data: [`donnees-films/fp4-plus.json`](donnees-films/fp4-plus.json) (points of both curves, calibrations, development times from the 2018 datasheet).

| Data | Content | Status |
|---|---|---|
| Datasheet in force | Ilford, November 2018 (PDF of 2019-09-16), 6 pp.; graphs as images, identical to those of the Ilford datasheet of April 2004, which is in vector form | verified (graphs superimposable by eye) |
| Speed | ISO 125/22°, measured in ID-11 at 20 °C; EI 50 to 200 recommended ("practical evaluation", not the standard's toe point); stated latitude: +6 EV, −2 EV | verified |
| Spectral sensitivity | "Wedge spectrogram" to tungsten 2,850 K, without values; read as for HP5 (linear relative height, zero at the 0.5 and 1.0 graduations): 0.39 at 400 nm, 0.58 at 440, 0.65 at 500, 0.75 at 540, maximum 0.97 around 605 nm, cutoff at 664 nm | curve: verified; linear reading: hypothesis |
| Characteristic curve | **only one**: roll film, Ilfotec HC 1+31, 8 min at 20 °C, intermittent agitation | verified |
| Fog; speed point | 0.081; relative log H 1.23 | calculation (reading) |
| Average slope | 0.68 (fog + 0.1 to +1.5 log); HP5 with the same method: 0.59; Tri-X (T-MAX): 0.54 | calculation |
| Shoulder | density 1.87 reached around log H 4.0 (2.8 log, that is 9 EV, above the speed point), flat afterwards | verified (plot) |
| Granularity, MTF, resolving power, contrast index | absent (2004 and 2018) | verified (absence) |
| Reciprocity | nothing from 1/10,000 to 1/2 s; beyond, corrected time = measured time^1.26 (10 s → 18 s; 30 s → 73 s) | verified (formula); examples: calculation |
| Bases | 135: acetate 0.125 mm (the datasheet does not mention anti-halation); 120: 0.110 mm, anti-halation backing; sheet: polyester 0.180 mm, anti-halation backing | verified |
| Times (min, 20 °C, EI 125) | ID-11 stock 8½; 1+1 11; DD-X 1+4 10; HC 1+31 8; Perceptol stock 12; Rodinal 1+50 15; D-76 stock 8; Xtol 8½ (extract; full table in the JSON) | verified |

### 3.2 Channel mix (linear sRGB)

Method: that of `films_nb.poids` (§3.3 of the *perspectives* report), with sRGB "sensitivities" (CIE 1931 → sRGB), 600 natural colors, D65 daylight; positive weights, sum 1. The calculation gives back exactly the mixes published for Tri-X (0.17 / 0.31 / 0.52) and HP5 (0.10 / 0.24 / 0.67). Command: `films_nb.py srgb`.

| Target | R | G | B | Residual difference (ΔL\* med. / 90th p.) | Status |
|---|---|---|---|---|---|
| **FP4 Plus (2004 datasheet)** | **0.12** | **0.27** | **0.61** | 0.6 / 2.3 | calculation |
| FP4 Plus, zero of the spectrogram taken at the bottom of the frame | 0.12 | 0.26 | 0.62 | 0.7 / 2.5 | calculation (variant) |
| HP5 Plus | 0.10 | 0.24 | 0.67 | | calculation |
| Tri-X 400 | 0.17 | 0.31 | 0.52 | | calculation |

FP4 against HP5: median ΔL\* 1.1 (90th percentile 2.5); against Tri-X: 1.4 (3.3). The choice of how to read the spectrogram changes almost nothing. Calculation.

Difference of the D750's settings from the FP4 target (ΔL\* median / 90th percentile, 600 colors, equal exposure):

| Setting | FP4 | HP5 (check, §3.3: 12.2; 10.2; 8.8) | Status |
|---|---|---|---|
| Orange filter (mix measured on 60 NEFs) | 10.9 / 24.0 | 11.8 / 26.2 | calculation |
| Yellow filter (measured, 3 NEFs) | 9.2 / 21.1 | 10.2 / 23.5 | calculation |
| Red filter (measured, 2 NEFs) | 16.2 / 36.7 | 16.5 / 39.1 | calculation |
| None (hypothesis: Rec.709 luminance) | 7.5 / 17.7 | 8.6 / 19.8 | calculation |
| Mix of the Tri-X preset | 6.5 / 15.2 | 7.7 / 17.5 | calculation |

My differences reproduce the table in §3.3 of *perspectives* to within 0.4 point (same method, regenerated reflectances). The setting "none + fixed WB 10,000 K", better for HP5 (7.9), was not recomputed for lack of the D750's matrix model: by analogy, about 6.5 to 7 for FP4. Hypothesis.

### 3.3 Tone curve (film + print, numerical target)

Method of `films_nb.courbe` (negative from the datasheet, ISO 6846 grade 2 paper with a range of 1.10 log, 18% gray placed 1.0 log above the speed point and printed at 118/255), with the scene encoded in sRGB as reference. Command: `films_nb.py tonale`. FP4 shoulder kept flat beyond the plot (HP5 and Tri-X are extended with their slope). Calculation.

| EV | pure sRGB | FP4 Plus | HP5 Plus | Tri-X 400 |
|---|---|---|---|---|
| −4 | 21 | 6 | 9 | 13 |
| −3 | 33 | 12 | 14 | 20 |
| −2 | 60 | 25 | 28 | 35 |
| −1 | 85 | 53 | 58 | 65 |
| 0 | 118 | 117 | 117 | 117 |
| +1 | 162 | 194 | 180 | 177 |
| +2 | 221 | 237 | 225 | 222 |

FP4 printed on grade 2 is the most contrasty of the three: deeper shadows, highlights turning white faster. The table of 257 values (encoded sRGB input, same hypothesis of a pure sRGB base as in §2.3) is in [`donnees-films/fp4-cibles.json`](donnees-films/fp4-cibles.json).

### 3.4 What is achievable on the D750

- **Curve**: yes, as a custom curve on the Monochrome base, Active D-Lighting off (like HP5, §5.2 of the HP5 report). Calculation (target); fidelity: to be measured.
- **Spectral sensitivity**: no. The datasheet's blue (0.61) is as far from the Monochrome filters as HP5's; "none" is the least bad, a warm fixed WB helps a little. Thomas ruled out filters in front of the lens (decision of October 2026), so no 80A + 80B. Calculation.
- **Grain**: nothing to add to §3.6 of the HP5 report; the FP4 datasheet publishes no grain data. Verified (absence).
- **Thomas's target**: the 124 FP4+ scans in Thomas's Lightroom remain the reference for taste, to be measured like the HP5 scans (tonality by percentiles, throwaway folder) from Thomas's computer; they are not accessible from the cloud.

## 4. HP5 Plus and Tri-X 400 at the same level of precision

Requested by Thomas (October 2026). Same direct extraction from the vector PDFs: Ilford HP5 Plus datasheet of July 2004 (the graphs of the 2018 Ilford datasheet are the same, as images; see [hp5-donnees-film.md](hp5-donnees-film.md) §1.1) and Kodak datasheet F-4017 of October 2021, the one `films_nb.py` already uses. Data: [`donnees-films/hp5-plus.json`](donnees-films/hp5-plus.json), [`donnees-films/tri-x-f4017-2021.json`](donnees-films/tri-x-f4017-2021.json); targets: [`donnees-films/hp5-trix-cibles.json`](donnees-films/hp5-trix-cibles.json). In `films_nb.py`, the `fiches_exactes()` function adds these data without touching the existing constants.

**The project's hand digitizations were good.** Compared with the exact curves (calculation):

| | Characteristic curve (density difference, median / max) | Spectrum (median / max) | Effect on the sRGB mix | Effect on the tone curve (ΔL\*, median / max) |
|---|---|---|---|---|
| Tri-X (T-MAX 6 min, D = 1.0) | 0.012 / 0.019 | 0.010 / 0.12 log at 650 nm (cutoff flank) | 0.167 / 0.312 / 0.521 → identical | 0.02 / 0.08 |
| HP5 (Ilfotec HC 1+31) | 0.003 / 0.018 | 0.010 / 0.09 at 385 nm | 0.097 / 0.236 / 0.667 → 0.096 / 0.238 / 0.666 | 0.01 / 0.16 |

So nothing to correct in the existing recipes: the differences are below what an 8-bit JPEG distinguishes. Verified (extraction); effects: calculation.

**What the precision really brings: Tri-X according to development.** The Kodak datasheet publishes eight curves for Tri-X 400 in 35 mm (and as many in 120), which HP5 does not have. Tonal target per development, same chain as §3.3 (grade 2 paper, gray printed at 118/255); 8-bit output per EV around gray (calculation):

| Development (20 °C) | Fog | Average slope | −3 EV | −2 EV | −1 EV | 0 | +1 EV | +2 EV |
|---|---|---|---|---|---|---|---|---|
| D-76, 6 min | 0.27 | 0.47 | 28 | 43 | 72 | 118 | 175 | 217 |
| D-76, 8 min | 0.29 | 0.56 | 18 | 33 | 64 | 117 | 181 | 224 |
| D-76, 10 min | 0.30 | 0.67 | 10 | 24 | 55 | 117 | 188 | 231 |
| D-76, 12 min | 0.32 | 0.79 | 5 | 15 | 46 | 117 | 196 | 237 |
| T-MAX, 6 min (current target) | 0.31 | 0.54 | 20 | 36 | 67 | 118 | 178 | 221 |
| T-MAX, 7 min | 0.33 | 0.59 | 15 | 30 | 62 | 117 | 182 | 226 |
| T-MAX, 9 min | 0.36 | 0.71 | 8 | 20 | 52 | 117 | 192 | 235 |
| T-MAX, 11 min | 0.38 | 0.84 | 4 | 12 | 43 | 117 | 203 | 242 |
| HP5, Ilfotec HC 1+31, 6 min 30 (only Ilford curve) | 0.17 | 0.60 | 14 | 27 | 57 | 117 | 183 | 226 |
| FP4, Ilfotec HC 1+31, 8 min (only Ilford curve) | 0.08 | 0.68 | 12 | 25 | 53 | 117 | 194 | 237 |

Reading: from one development to another, Tri-X goes from a soft rendering (D-76 6 min, the shadows stay open) to a very hard one (T-MAX 11 min). The choice of curve for the D750 therefore depends on the developer and time Thomas uses (or wants to evoke), not only on the film. Times recommended by the datasheet at EI 400 and 20 °C: T-MAX 6 min (small tank), D-76 6¾ min (small tank) or 7¾ min (large tank), that is, between the D-76 6 and 8 min curves. Verified (tables p. 3). The datasheet also gives the contrast index as a function of time (D-76: 0.48 at 5.4 min, 0.82 at 10.8 min; XTOL: 0.34 at 3.25 min, 0.98 at 14 min; T-MAX RS: 0.51 to 0.99 between 3.25 and 13 min); the T-MAX, HC-110, D-76 1+1 and XTOL 1+1 curves could not be separated unambiguously (dash patterns repeated or too short). Verified (extraction); print: calculation.

Spectral sensitivity of Tri-X: the datasheet gives two curves (D = 0.3 and D = 1.0 above fog). The sRGB mix changes a little depending on which is taken: 0.17 / 0.31 / 0.52 (D = 1.0, retained so far) against 0.19 / 0.34 / 0.47 (D = 0.3). A curiosity: on the graph, the curve labeled D = 1.0 is the higher one, whereas more light is needed to reach D = 1.0 than D = 0.3; label perhaps swapped. This only changes the scale, not the shape retained. Verified (graph); interpretation: hypothesis.

For HP5, nothing more is published by Ilford (a single curve, no quantified spectrum, no grain): the level of precision reached here is the ceiling of what the datasheets give. The rest will come from Thomas's HP5 scans (target already measured in *perspectives* §3.3).

Follow-up (October 2026): Tri-X in DD-X or Rodinal, Thomas's developers, is dealt with in [d750-leviers-reglages.md](d750-leviers-reglages.md) §4 (curve interpolated to Ilford's "normal" contrast, slope 0.62).

## 5. Files produced and reproduction

| File | Content |
|---|---|
| [`donnees-films/kodachrome-e55-1996.json`](donnees-films/kodachrome-e55-1996.json) | K25, K64, K200: characteristic curves, sensitivities, dyes, MTF (raw points from the PDF), calibrations, conditions, figures from the text |
| [`donnees-films/kodachrome-cibles.json`](donnees-films/kodachrome-cibles.json) | gray scales (D50, 3,200 K), neutral curve, tonal targets (257 values, two settings), chart and sector comparisons (±1/3 EV), global setting |
| [`donnees-films/fp4-plus.json`](donnees-films/fp4-plus.json) | spectrogram and curve (raw points), calibrations, figures from the text, 2018 development times |
| [`donnees-films/fp4-cibles.json`](donnees-films/fp4-cibles.json) | sRGB mixes (FP4, HP5, Tri-X), differences of the D750's settings, tonal targets of the three films |
| [`donnees-films/tri-x-f4017-2021.json`](donnees-films/tri-x-f4017-2021.json) | Tri-X 400 (35 mm, 120; T-MAX and D-76, four times each), Tri-X 320 sheet (HC-110 B), sensitivities D = 0.3 and 1.0, contrast index |
| [`donnees-films/hp5-plus.json`](donnees-films/hp5-plus.json) | HP5 Plus: spectrogram and curve (raw points, 2004 datasheet) |
| [`donnees-films/hp5-trix-cibles.json`](donnees-films/hp5-trix-cibles.json) | sRGB mixes (constants against exact datasheets), tonal targets per Tri-X development |
| [`outils/fiches_vectorielles.py`](../outils/fiches_vectorielles.py) | extraction of the vector curves (E-55 1996, F-4017 2021, FP4 and HP5 2004) |
| [`outils/kodachrome.py`](../outils/kodachrome.py) | spectral model and targets; self-test |
| [`outils/films_nb.py`](../outils/films_nb.py) | FP4 added (constants from the datasheet), `fiches_exactes()` (data from the PDFs, development variants), actions `srgb` and `tonale` |

To redo it: download the PDFs (URLs above), then `fiches_vectorielles.py kodachrome|trix|fp4|hp5 <pdf> output.json`; fetch the Status A responses (command in the header of `kodachrome.py`), then `kodachrome.py <status_A/> --film tous --json …`. The calculation of the FP4 differences (table in §3.2) was done in the throwaway folder (script `fp4_ecarts.py`, not kept): `films_nb.reflectances`, `films_nb.sens_srgb`, L\* of the film's response against L\* of the mix, at equal white.

## What remains uncertain

- **The K-14 interimage effect**: unpublished; without it, the model underestimates saturation and perhaps distorts some hues. This is the main limit of §2.4 and 2.6.
- **The Status A response** comes from a third-party digitization of a book; the direction of the cast of the neutrals withstands ±5 nm, not its exact amplitude.
- **The setting of the gray** (q·K/S): ISO 2240 not read. The likely error is of the order of 0.1 log (1/3 EV), tested.
- **Viewing**: 5,000 K light table adapted to the film white; projection in a dark room (different adaptation and perceived contrast) is not modeled.
- **The FP4 spectrogram**: read in linear height like HP5's; a wedge spectrogram is in principle proportional to the log of the sensitivity, but the range of the wedge is not given. The "zero at the bottom of the frame" variant changes nothing (§3.2); the logarithmic reading could not be quantified.
- **The D750's base**: the tables of 257 values assume a base that renders the scene in pure sRGB; they must be recomposed with the measured base curve (calibration of the instructions).
- **A real scene → Kodachrome measurement** (a chart photographed on Kodachrome with its values): nothing found published.
