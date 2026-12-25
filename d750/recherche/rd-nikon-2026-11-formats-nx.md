# Nikon R&D, November 2026: NP2, NP3, vignetting and how general NX Studio is

Follows `veille-picture-control-2026-11.md` §4. Code: `outils/picture_control.py` (NP2 written, NP3 read), `outils/nx_rendu.py` (vignetting, sidecar, batches). Nothing was loaded into a camera. About 390 SaveProcess renders in all. Statuses: **measured** = figure from a render; **hypothesis** = not established.

## 1. NP2 against NCP in NX Studio

**No real .NP2 file** exists on this Mac (searched in the repository, in `references/nikonpc/brut/`, which contains only text decodings of NCPs, and in `/Library/Application Support/Nikon/`, which contains only two `.NOP` files from 2008). The NP2 format written here is therefore reconstructed: records from the existing reader + layout of the records of gerard662's NP3 + trials in NX. **It has never been verified by Picture Control Utility 2 or by the camera** (hypothesis). What is measured: NX Studio accepts it and interprets it like the NEF.

### Format written (`ecrire_np2`)
Records type(4) length(4) data, end = type 0: 0x100 version `0200`, 0x200 name in ASCII 20 bytes (the old code read UTF-16: corrected, gerard662's NP3 is in ASCII), 0x300 base (2 bytes, same identifiers as the NCP, Flat included), 0x400 `0000`, 0x500 `FF01`, 0x600 sharpening, 0x700 clarity, 0x800 contrast, 0x900 brightness, 0xA00 saturation, 0xB00 hue, 0xC00 filter, 0xD00 toning, 0xE00 strength, then 0x2 curve (578 bytes identical to the NCP). Setting record = (value, step 4) with value = 0x80 + 4 × points. Filter and toning: (0x80 + index, 0).

### Trials in NX (measured)
- Version `0100` with NP2 records: ignored (render = NEF as is). Version `0200` or `0210`: read. Variant with the NP3's records 0xF00 to 0x1D00 added: silently rejected (falls back to a Standard at zero). Trap: a malformed NP2 looks like a normal render.
- **The sidecar setting that counts is `SavedPicConProcess`** (version of the Picture Control processing). With 0 (gerard662's value), NCP and NP2 give exactly the same render and differ from "as is" by 1.0 to 1.8 codes (median ΔE 0.8 to 1.05). With 1 (2 gives the same), **the NP2 renders the NEF bit for bit**: difference 0.000 in ΔE and in codes. `SelectedPictureControlVersion2`, `SelectedPictureControl` and `PictureControl` (0, 1, 2, 4, 8, 17, 32): no effect. The NEF does in fact carry `PictureControlVersion 0200`.
- Negative controls (NP2, process 1, shot 01): Neutral base +2.6 ΔE, saturation −3 +4.1, contrast +3 +3.3, brightness +1.5 +6.2, clarity +5 +2.0: the records are indeed read, this is not a fallback to the NEF. Sharpening 9: minimal effect (0.4 code), its record is read (high-frequency noise goes up) without changing the color.
- NP2 process 1 against NEF as is, **0.000 on 12 shots**: 01, 02, 04, 05, 07 (Flat), 08 (sat −3), 11 (hue +3), 33 (contrast +3), 35 (mono contrast +3), 36 (identity curve), 42 (CHROME_V0, curve + sharpening 3, block `blocs/42.bin`), 47 (TRI-X, mono curve).
- NCP process 1 against NEF: exact on Neutral (02) and Portrait (05), **0.34 to 0.45 ΔE of difference on Standard and Monochrome** (01, 36, 42, 04, 35, 47). Consistent with the hypothesis "the NCP carries the version 1 Picture Control bases": the Standard and Monochrome bases differ in version 2 (hypothesis; the mechanism has not been seen).

Median ΔE2000 against the camera JPEG (`comparer`, vignetting 300, radial gain removed):

| shot | NEF as is = NP2 (process 1) | NCP process 0 | NCP process 1 |
|---|---|---|---|
| 01 Standard | 0.76 | 0.84 | 0.96 |
| 02 Neutral | 0.60 | 1.04 | 0.60 |
| 05 Portrait | 0.45 | 0.94 | 0.45 |
| 36 Standard identity curve | 0.86 | 0.95 | 1.11 |
| 42 CHROME_V0 | 0.71 | 1.15 | 0.92 |
| 04, 35, 47 (mono) | 0.92 / 0.95 / 0.96 | not measured | 1.12 / 1.12 / 1.14 |

**Conclusion**: to reproduce the camera in NX, impose an **NP2 with `SavedPicConProcess=1`**. `nx_rendu.rendre` does it on its own when the Picture Control passed is an NP2; NCP and NP3 keep the old behavior (`pc_options={'SavedPicConProcess': 1}` to try). The 1 to 1.7 codes observed at the start did not come from the format but from this sidecar setting.

Remaining hypotheses: "auto" (0x00) renders as in an NCP and gives huge differences in SaveProcess (ΔE 12 to 19: no scene analysis); the "curve" marker of a record (0x01 or 0xFF or explicit 0) makes no difference when the curve is present (measured, 0.000); the mono toning is written like the NCP and renders the same tint to within 0.5 code (measured, sepia strength 4), but records 0xC00 to 0xE00 of a real NP2 may differ.

## 2. NP3 reading

`picture_control.py lire file.NP3`: saturation (0x1E00), Color Blender (0x1F00: 8 hues × hue, chroma, brightness + 4 trailing bytes), Color Grading (0x2000: 3 zones × hue in degrees, chroma, brightness; blending, balance), curve (0x2, same 257 values as the NCP), common records. Layout after gerard662's `np3lib.py` (MIT, attribution in the code). Tested on its two models, copied into `references/gerard662/` (with a README and its license): the first reads as saturation −3, red (−6, +9, +17), blending 78, highlight hue 116°; the second falls on zeros and blending 50, as expected. The values are those of the file (v − 0x80), not the camera's display (hypothesis: units ≠ display). Bytes not understood: records 0x400, 0x500, 0xF00 to 0x1D00, 4 bytes after the Color Blender, 6 bytes of the Color Grading (kept in hexadecimal).

## 3. Vignetting in NX

- The filter is called `nikon::Vignette`. Its parameter is **explicit**: `<integer name="intensity">N</integer>` in `<parameters>`. The implicit form `<intensity>N</intensity>` (the one suggested by the order of the strings in `libRome2`) is read without any effect, as is `<double name=…>` (10 trials, all with zero difference: at first my test harness was also reading back a stale output file, corrected). Without a filter, the engine applies 50 (measured: render identical to `intensity=50`).
- Monotone effect: corner/center against the JPEG at f/5.6: −100 → 0.48; 0 → 0.60; 50 → 0.66; 100 → 0.73; 1000 → 2.10. The control does not go through `.hyd` (no key in SaveProcess).
- **The right setting depends on the aperture** (AF-S 28 mm f/1.8G, "Normal" control, ISO 200):

| condition | default (50): NX / JPEG corner | best setting | NX / JPEG radial profile after setting |
|---|---|---|---|
| f/1.8 (portrait session, 01) | 1.41 (NX over-corrects) | **10** (rms 0.010) | flat to ±1%: 1.00 to 0.99 |
| f/5.6 (library, 01) | 0.67 | **≈ 300** (rms 0.028) | 4% dip at mid-radius, corner 1.02 |
| f/9 (outdoors, 03) | 0.86 | **300** (rms 0.026) | 4% dip, corner 1.01 |
| manual lens without CPU 135 mm f/4, control "Off" | 1.00 | **pass nothing** | flat (1.000 to 1.005) |

  With the appropriate setting, the corner / center difference disappears (to within ±2% in the corner; at f/5.6 and f/9 a 4% dip remains at mid-radius: the shape of NX's correction is not the camera's, hypothesis). The radial gain of `comparer` still gets fitted (0.15 to 0.25 in r²) at f/5.6: "without radial gain" is therefore only reached at f/1.8 and on the manual lens; at f/5.6 the ΔE without gain goes from 1.45 (setting 200) to 0.91 (300).
- Option added: `nx_rendu.rendre(..., vignetage=N)` (default `None` = previous behavior), `--vignetage N` on the command line. The "right" setting per aperture/lens is not computed: to be chosen (table above). No aperture law found with three points; high ISO unresolved (see §4).

## 4. How general it is, on the D750 batches

NX as is (settings of the NEF) against the camera JPEG, median ΔE2000 over blocks of 32 px, radial gain removed. One median per shot, then the median and the worst shot of the batch. Data per shot (with EXIF, radial profile, gain): `recherche/rd-nikon-2026-11-lots-nx/`.

| batch | shots | lens, aperture, ISO | vignetting passed | median of the shots | worst shot |
|---|---|---|---|---|---|
| library session | 47 (all) | 28 mm f/1.8G, f/5.6, 200 | 300 | **0.72** | 1.01 (09 STANDARD SAT+3) |
| complement session | 14 (all) | same | 300 | **0.86** | 0.93 |
| October outdoors | 9 (all) | 28 mm, f/8 to f/10, 200 | 300 | **0.82** | 1.16 (PORTRA 400) |
| portrait session | 12 of 24 | 28 mm, f/1.8, 200 | 10 | **0.96** | 1.38 (KODACHROME V0) |
| indoor scene session | 12 of 47 | 28 mm, f/1.8, ISO 1250 to 2000 | 10 | **1.07** | 1.63 (09 STANDARD SAT+3) |
| crankset session | 12 of 47 | 135 mm without CPU, f/4, 200, control Off | default | **0.35** | 0.71 (SATURE SAT+3) |
| v1 test (v1 recipes) | 5 of 10 | same as crankset | default | **0.42** | 0.75 (POSITIVE V1) |

(Samples: one shot in 2 or 4 to stay within the render budget. The complete passes at 300 on portrait, indoor scene, crankset and v1 test are also in `vignetage300-complet/`, but at 300 the vignetting is wrong for f/1.8 and the manual lens: their raw ΔE, 2.2 to 10 "without gain", are meaningless; their ΔE with radial gain are 0.95 / 2.22 / 1.24 / 1.55.)

Reading:
- **The NX render fits the JPEG to ≈ 0.4 to 1.1 ΔE on all the batches**, the same orders of magnitude as the library (0.5 to 1.6 noted at the start). No clear dependence on the scene or the lens apart from vignetting.
- Rising difference: ISO 1250 to 2000 (indoor scene, median 1.07, worst 1.63) against 0.96 at f/1.8 ISO 200. The radial profile at high ISO is no longer flat with setting 10 (corner 0.83 against 0.99 at ISO 200), so either the camera's correction depends on ISO or on exposure, or the high noise biases the measurement (hypothesis not settled).
- Best batches: crankset and v1 test (lens without CPU, no vignetting correction applied, 0.35 and 0.42). This suggests that most of the difference remaining on the other batches comes from the vignetting correction and its residuals, not from the Picture Control (hypothesis).
- Limits: a single camera, two lenses, ISO 200 in most of the batches, studio scenes.

## 5. Self-tests
- `python3 outils/picture_control.py --self-test`: OK (added: NP2 round trip, mono, curve identical byte for byte to the NCP's, limits, gerard662's NP3s if present).
- `python3 outils/nx_rendu.py --self-test`: OK (`.nksc` sidecar and `.hyd` without NX, choice of process for NP2, control render: vignetting 300 brightens the corner from 0.31 to 0.49 of the center at 1,500 px).

## 6. API (unchanged for the other agent)
`nx_rendu.rendre(nef, sortie=None, pc=None, largeur=6016, vignetage=None, pc_options=None)`; `comparer(nx, jpeg, s=32)` and `lire_jpeg(p)` unchanged; `nksc(pc)` remains valid (byte for byte identical to the previous one). New: `ecrire_np2`, `np2_recette`, `lire_np3`, `profil_radial`, `exif`, `lot(..., sortie_json, pas)`, CLI `picture_control.py np2 recipe.json output.NP2`. `ecrire_ncp`, `bloc_recette`, `lut_points`, `BASES`, `BORNES_PTP` intact.

## 7. To do / uncertain
- A real NP2 (Picture Control Utility 2 on a PC, or export from a camera) to validate the writing outside NX.
- Law of the vignetting setting as a function of aperture and ISO (three apertures measured, a single shot each).
- Opening NX Studio by hand on a NEF with the vignetting box ticked and reading the `.nksc` it writes would give the ground truth of the slider's range (not done, no interface launched).
