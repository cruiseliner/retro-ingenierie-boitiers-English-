# D200 B 2.01: choice of the matrix set, hue, saturation

Reading of the pseudo-C `d200-tout.c` (line numbers = lines of that file) and of the bytes of `B2000201.bin` (address − `0x50000` = file offset). Nothing was modified in the project. Each fact carries a status: **verified** (read in the code or the bytes, or recomputed by script on the bytes) or **hypothesis** (deduced, not read as such).

Reading done in October 2026 by an agent (throwaway scripts, not kept); note copied from the Ghidra working folder.

## 0. In three sentences

1. The set number is not read from an opaque tree: it is **`set = 42 × E + 7 × F + (6 − K)`** with E = color processing class (mode I/II/III × Adobe space), F = lighting "family" (estimated color temperature, illuminant class, flag of byte `0xA1`), K = "step" = curve number modulo 7. Verified on 8,918 combinations (mechanical translation of the tree, 0 differences).
2. **Hue goes neither through a set nor through the sectors**: `FUN_000d846a` (`0xD846A`) rotates the Cb and Cr rows of the YCbCr matrix already chosen, with a table of 7 rotations at `0x388318`. Verified; it reproduces your measured angles to within a constant offset.
3. **Saturation does not go through the set**: it chooses one column out of 48 in a 1024 × 48 table at `0x3A62DD`, copied to `0x5001EC00`. Auto/Normal/Moderate/Enhanced = columns of level 0 (Auto depending on the scene)/0/7/6. Verified (path and values), consistent with your scales 0.84 and 1.2.

## 1. Call chain (verified)

| Step | Function (address, line) | Role |
|---|---|---|
| 0 | `FUN_0005d616` (`0x5D616`, l. 9694) | calls the preparation of the shooting record with a mode 0, 1 or 2 |
| 1 | `FUN_000cd9a2` (`0xCD9A2`, l. 94762) | chains everything that follows; in mode 2 it reads back the values stored in the record instead of recomputing them (`0x5C0`, `0x5F0`, …) (reprocessing of a shot: hypothesis); mode 3 imposes `c` = `0x5A`, `e40` = 1 |
| 2 | `FUN_000ce09c` (`0xCE09C`, l. 94983) | reads ISO (`e3C`), flag `e38`, scene metering `e48` |
| 3 | `FUN_000ce4fa` (`0xCE4FA`, l. 95141) | reads the Optimize image settings (bytes `0x4C` to `0x4F` of the record) and sets `e00`, `e08`, sharpening, saturation, hue |
| 4 | `FUN_000cdfbe` (`0xCDFBE`, l. 94941) | reads the white balance mode (byte `0x56`) and the fine-tuning |
| 5 | `FUN_000cf7b0` → `FUN_000d319a` → `FUN_000d31b0` (l. 98064) | classifies the scene then reads `ff4` (tone value of the scene) in table `0x37ACD8` |
| 6 | `FUN_000cf7e8` (l. 95499) → `FUN_000d3348` (l. 98169) → `FUN_000d38a6` (l. 98347) | mixes `c` and `ff4` with those of the previous shot (weights `a74`, `a78`) |
| 7 | `FUN_000cf86a` (`0xCF86A`, l. 95553) | `d3bea` (classes) → `d3dea` (automatic step) → `d3ee6` (curve number) → `d4108` (white balance) → `d54ec` → **`d57e6` (set)** → **`d846a` (hue)** → `d87fc` (sharpening, noise) → **`dd1ca` (saturation)** → `d93a6` (writes everything back to the record) |
| 8 | `isp_chargerPuce` (`0x5D716`, l. 9750) | copies the record to `0x5001xxxx` (matrices, sectors `E400`-`E460`, curves, `0x5001EC00`) |

The set number chosen is written back at record+`0x422` (16 bits) and the curve number at record+`0x424` (`FUN_000d93a6`, l. 102032-102033); they are also sent to registers `0x500A0010` and `0x500A0012` (`FUN_0005ace8`, l. 7799-7800, use not studied). I found no copy of this number in the MakerNote: it is therefore probably not readable in a NEF (hypothesis).

## 2. Question 1: the variables of the tree

### 2.1 Table of variables

| Variable (RAM) | Name here | What it is | Written by (line) | Status |
|---|---|---|---|---|
| `_DAT_97be0a14` | set | number of the matrix set, 0 to 293 | `FUN_000d57e6`, l. 99733-101076 | verified |
| `_DAT_97be0a18` | `a18` | curve number: 0-20 built-in, **23 (`0x17`) = custom curve** | `FUN_000d3ee6`, l. 98647-98778 | verified |
| `FUN_000cad3a(x, 7)` | `K` ("step") | **remainder of the division** of `a18` by 7 (read in the division loop: returned value = high part, reset to 0 if equal to the divisor; only consistent use: value 0-6) | l. 99719 | verified |
| `_DAT_97be3e00` | **`E`** | color processing class, 7 values (0, 1, 2, 5, 6 reachable; 3 and 4 never produced) | `FUN_000ce4fa`, l. 95159-95171, 95232-95275, 95283-95297 | verified (code) |
| `_DAT_97be3e38` | `e38` | 1 if `record[0xA1] & 0xC0` ≠ 0, otherwise 0. Leads to family F5 and to the value 3 written at record+`0x5A8` | `FUN_000ce09c`, l. 95005-95011; l. 95308-95313 | verified (code); "flash fired": **hypothesis** |
| `_DAT_97be1c3c` | `c` | index 0-255 of the **hue of the lighting**: low = cool/blue, high = warm/orange (direct sunlight 84, shade 21-52, incandescent 172-221); also used to index the gain table `0x381AA8` by `255 − c` (l. 99049) | auto: `FUN_000d2ce2` (l. 97801), smoothed by `FUN_000d38a6` (l. 98357); manual: `FUN_000d83ec` (l. 101615), `FUN_000dd848` (l. 103300), `0x5A` for PRE (l. 99723) | verified (origin and scale) |
| `_DAT_00040e38` | `e40` | **illuminant class 1 to 4**: in auto white balance, index of the largest of four accumulations (`FUN_000d17cc`, l. 96960-97068, tie rules included); in a manual setting, read from a table (almost always 1) | `FUN_000d17cc` l. 97017-97068; `FUN_000d38a6` l. 98380; `FUN_000d83ec` l. 101616; `FUN_000dd848` l. 103301 | verified (origin); what the 4 classes are: **hypothesis** (daylight / shade / fluorescent / other) |
| `_DAT_97be3df4` | `df4` | white balance mode = `record[0x56] & 0x1F`: 0 auto, 1 incandescent, 2 fluorescent, 3 direct sunlight, 4 flash, 5 cloudy, 6 shade, 7 K, 8 PRE | `FUN_000cdfbe`, l. 94948 | verified for the encoding 0 to 8 of the byte; the assignment of names to numbers 1 to 6 is deduced from table `0x3B36E0` (shade 21-52 < cloudy 52-76 < direct sunlight 72-96 < incandescent 172-221): strong hypothesis |
| `_DAT_97be3df0` | `df0` | white balance fine-tuning (signed nibble) | `FUN_000cdfbe`, l. 94949-94978 | verified |
| `_DAT_97be3dec` | `dec` | temperature index K (byte `0x5B`) | `FUN_000cdfbe`, l. 94970 | verified |
| `_DAT_97be3e08` | `e08` | **Tone compensation**: 0 Auto, 1 Normal, 2 Less contrast, 3 More contrast, ≥ 4 Custom (`= (record[0x4C] & 0x1F) >> 2`) | `FUN_000ce4fa`, l. 95152, 95231-95274 | verified (code); agrees with `0xD02B` of your PTP note |
| `_DAT_97be3dd4` | `dd4` | **Sharpening** (`record[0x4C] >> 5`), 0 Auto to 6 None | l. 95226 | verified (code); correspondence with the menu: see §2.3 |
| `_DAT_97be3df8` | `df8` | **Saturation** (`record[0x4C] & 3`): 0 Auto, 1 Normal, 2 Moderate, 3 Enhanced | l. 95174 | verified by the table's values (§4) |
| `_DAT_97be3de8` | `de8` | **Hue + 3** (signed `record[0x4F]` + 3), 0 to 6 | l. 95179 | verified |
| `_DAT_97be3dfc` | `dfc` | bit 7 of `record[0x4D]` | l. 95154 | reading verified; meaning "Adobe RGB color space": **strong hypothesis** (§2.4) |
| `_DAT_97be3e3c` | `e3C` | **sensitivity** in APEX × 12: `0x3C` = ISO 100, `0x48` = 200, … `0x78` = 3200 (Hi-1) | `FUN_000ce09c` | verified by the class bounds (step of 12 from `0x3C` to `0x78`); exact unit: hypothesis |
| `_DAT_97be3e48` | `e48` | scene metering: weighted average of 5 signed bytes of the record (`0x105` ×5, `0x106` ×2, `0x107` ×2, `0x108` ×3, `0x109` ×3) ÷ 15 + `0x80` | `FUN_000ce09c`, l. 94997-95002 | formula verified; meaning (brightness of 5 zones?): **hypothesis** |
| `_DAT_97be3e04` | `e04` | signed byte record+`0x90` | l. 95153 | reading verified; nature undetermined |
| `_DAT_97be0ff4` | `ff4` | "tone value" of the scene 0-6, read in table `0x37ACD8` (key: `0xFF8×0x80 + 0x1004×8 + 0x100C + 0xFFC×0x20`); forced to 0, 3 or 6 if tone compensation is not Auto | `FUN_000d31b0` (l. 98071), smoothing l. 98359-98362; forcing `FUN_000d3bea` | verified |
| `_DAT_97be3dcc` | `dcc` | bit 4 of `DAT_9798D753` | `FUN_000ce4fa`, l. 95177 | reading verified; **no writer of bit 4 found** (only bits 6 and 7 are written, l. 55797-55806): hypothesis "always 0", the hard-coded matrix branch (l. 101278-101580) would be dead |
| `_DAT_97be3dbc`, `_DAT_97be3db8` | B&W, variant | 1 for "Black-and-white"; variant B&W/sepia/cyano (`record[0x4E] >> 6`) | l. 95228-95279 | verified |

### 2.2 Curve number and step (verified, `FUN_000d3ee6`, l. 98636-98782)

`a18 = 7 × a28 + step` where `a28` = group (0 mode I, 1 mode II, 2 mode III, derived from `E`: 0→0, 1→1, 2→2, 3→0, 4→2, 5→0, 6→2, l. 98574-98593) and `step` depends on `e08`:

| `e08` | step |
|---|---|
| 0 (Auto) | `a1C`, read in the automatic table `0x37BCD8` (see below) |
| 1 (Normal) | 3 |
| 2 (Less contrast) | 0 |
| 3 (More contrast) | 6 |
| ≥ 4 (Custom) | `a18 = 23` (custom curve), hence `K = 23 mod 7 = 2` for the set |

Portrait (Optimize image = 4) then limits `a18`: step ≤ 4 for groups I and III, 7 to 11 for group II (l. 98755-98782).

**Automatic step** (`FUN_000d3dea`, `0xD3DEA`, l. 98599; table `0x37BCD8`, 5,880 words, ending exactly at `0x3818B8` where the next table starts): key = `e38×2940 + a2C×3 + a28 + a38×12 + a34×84 + a30×588`, step = bits 3-5 of the word. Key variables: `a28` curve group, `a2C` class 0-3 of `e04`, `a38` tone value `ff4` (0-6), `a34` class 0-6 of `e48` (thresholds `0x80, 0x8C, 0x98, 0xAA, 0xB6, 0xC2`), `a30` ISO class 0-4 (thresholds `0x3C, 0x48, 0x54, 0x60, 0x6D`). In the data, the step follows `a38` to within one step (average 0.4 / 1.2 / 1.9 / 2.9 / 3.9 / 4.9 / 5.5 for `a38` = 0…6): **this is the source of "curve 2 then 1" for Normal and Portrait** in your note.

### 2.3 From the Optimize image menu to the variables (verified, `FUN_000ce4fa`, l. 95226-95297)

| Optimize image (PTP `0xD140`) | tone `e08` | sharpening `dd4` | saturation `df8` | hue | `E` (sRGB / Adobe) |
|---|---|---|---|---|---|
| 0 Normal | 0 Auto | 0 Auto | 0 Auto | forced to 0 | 0 / 5 |
| 1 Softer | 2 Less contrast | 2 Low | 0 Auto | forced to 0 | 0 / 5 |
| 2 Vivid | 1 Normal | 4 Medium high | 3 Enhanced | forced to 0 | 2 / 6 |
| 3 More vivid | 3 More contrast | 5 High | 3 Enhanced | forced to 0 | 2 / 6 |
| 4 Portrait | 0 Auto (step ≤ 4) | 3 Medium low | 0 Auto | forced to 0 | 0 / 5 |
| 5 Custom | from the record | from the record | from the record | from the record | depending on the color mode: see §2.4 |
| 6 B&W | 1 | 1 | 1 | forced to 0 | hard-coded matrices (§2.7) |

The numbering of sharpening (0 Auto, 1 Normal, 2 Low, 3 Medium low, 4 Medium high, 5 High, 6 None) is that of your PTP note: the values the code gives to the presets (Softer = 2, Portrait = 3, Vivid = 4, More vivid = 5) fall right into place, which confirms it (strong hypothesis).

### 2.4 Calculation of `E` (verified for the code, hypothesis for the meaning of bit 7)

For "Custom": `dfc` = bit 7 of `record[0x4D]`, `m` = bits 5-6 (0 mode I, 1 mode II, 2 mode III; rewritten from `a28` by table `0x3BC11C = (0, 1, 2)`, l. 102174).

| `dfc` | m = 0 (I) | m = 1 (II) | m = 2 (III) |
|---|---|---|---|
| 0 | `E` = 0 | `E` = 2 (degenerate case, refused by PTP) | `E` = 2 |
| 1 | `E` = 5 | `E` = 1 | `E` = 6 |

For the presets, `E` is first 0 or 2 (table §2.3), then `dfc` = 1 turns it into 5 or 6 (l. 95281-95297).

**Why I think that `dfc` = Adobe RGB color space.** I computed M(E=5) · M(E=0)⁻¹ and M(E=6) · M(E=2)⁻¹ on the table's camera matrices: this gives the linear sRGB → Adobe RGB matrix (0.715 0.285 0 / 0 1 0 / 0 0.041 0.959) to within 0.03-0.09, rows summing to 1. The sets E = 5 and 6 are therefore "Adobe RGB" versions of modes I and III, and mode II (E = 1) exists only with `dfc` = 1, which matches PTP's refusal of mode II in sRGB. Your fits point the same way: mode II fitted on 66 and 52 (range E = 1), mode III on 93 and 94 (range E = 2, hence `dfc` = 0), mode I reference on 8 and 9 (range E = 0).

### 2.5 The tree summarized: conditions → set number (verified)

**`set = 42 × E + 7 × F + (6 − K)`**, with K = `a18 mod 7`.

Family F (test order of the tree, same thresholds as the code: `c < 0x9D` and `c > 0x33`):

| Condition | F | Reading |
|---|---|---|
| `e38` ≠ 0 | **5** | "flash" (hypothesis) |
| `e38` = 0, `e40` ∈ {1, 4}, `c` ≥ 157 | 0 | warm lighting (incandescent) |
| `e38` = 0, `e40` ∈ {1, 4}, 52 ≤ `c` ≤ 156 | **1** | medium lighting (direct sunlight, cloudy, manual flash, auto daylight) |
| `e38` = 0, `e40` ∈ {1, 4}, `c` ≤ 51 | 2 | cool lighting (shade) |
| `e38` = 0, `e40` = 2, `c` ≤ 156 | 3 | illuminant class 2 (fluorescent in a manual setting: 6 of the 7 types) |
| `e38` = 0, `e40` ∉ {1, 2, 4} (in practice 3), `c` ≤ 156 | 4 | illuminant class 3 (a single fluorescent type in manual) |
| `e38` = 0, `e40` ∈ {2, 3}, `c` ≥ 157 | 0 | (warm prevails) |

Base number `42 × E + 7 × F`; `6 − K` is added (K = 6 gives the base, K = 0 gives base + 6):

| E | F0 | F1 | F2 | F3 | F4 | F5 |
|---|---|---|---|---|---|---|
| 0 (I sRGB) | 0 | 7 | 14 | 21 | 28 | 35 |
| 1 (II Adobe) | 42 | 49 | 56 | 63 | 70 | 77 |
| 2 (III sRGB) | 84 | 91 | 98 | 105 | 112 | 119 |
| 3, 4 | never reached: sets 126 to 209, empty in the table | | | | | |
| 5 (I Adobe) | 210 | 217 | 224 | 231 | 238 | 245 |
| 6 (III Adobe) | 252 | 259 | 266 | 273 | 280 | 287 |

The tree contains branches for the 294 sets (0 to 293 without a gap), but those of E = 3 and 4 (84 sets) are never activated: no path of `FUN_000ce4fa` produces these values.

### 2.6 Where `c` and `e40` come from depending on the white balance (verified)

At the start of `FUN_000d57e6` (l. 99717-99732), if the mode is not Auto, `c` and `e40` are **replaced** by table values, then restored on exit (l. 101581-101582). The set therefore does not depend on what the white balance really computes in manual mode.

| Mode | `c` | `e40` |
|---|---|---|
| Auto (0) | computed on the scene (`FUN_000d4160`, `d2ce2`), smoothed with the previous shot | argmax of 4 accumulations |
| 1 to 6 (manual) | `0x3B36E0[7×row + fine-tuning]` | `0x3B370A[…]` |
| 7 (K) | 84 (table `0x39B07D`: 84, 31 times) | 1 |
| 8 (PRE) | `0x5A` = 90 | 1 |

Rows of `0x3B36E0` (row = f(`df4`): 6→0, 5→1, 3→2, 1→3, 2→4, 4→5; columns = fine-tuning −3 to +3, reading centered on the middle of the row):

| Mode | `c` for −3 … +3 | `e40` |
|---|---|---|
| Shade | 21, 24, 27, 32, 38, 45, 52 | 1 |
| Cloudy | 52, 56, 60, 64, 68, 72, 76 | 1 |
| **Direct sunlight** | **72, 76, 81, 84, 90, 93, 96** | **1** |
| Incandescent | 172, 179, 184, 192, 201, 210, 221 | 1 |
| Fluorescent (7 lamp types) | 43, 54, 90, 119, 144, 192, 221 | 2, 2, 2, **3**, 2, 2, 2 |
| Flash | 46, 50, 54, 58, 62, 66, 70 | 1 |

Status: values verified in the bytes; the centered reading (signed fine-tuning) is a hypothesis (the pseudo-C shows `& 0xF` for the low nibbles), without effect at fine-tuning 0: in both readings one lands on 84 for Direct sunlight.

**Consequence for your session (Direct sunlight, fine-tuning 0, no flash)**: `c` = 84, `e40` = 1, hence **F = 1 for all the photos**. For each menu setting, the expected set is therefore `42 × E + 7 + 6 − K`, with no dependence on the scene except through K when tone compensation is Auto.

### 2.7 Internal structure of the table of 294 sets (verified, computed on the bytes)

| Content of a set | Depends on | Remark |
|---|---|---|
| 3×3 camera matrix (9 words) | `E` and `F` only | identical for the 7 steps; F5 = F1 for all the values of `E` (same matrix) |
| YCbCr matrix (9 words) | `E` and K only | identical for the 6 families; Y row always (0.297 0.590 0.113) |
| last 6 words ("others") | K (and `E`, `F`) | one value per ISO class 100, 200, 400, 800, 1600, 3200; interpolated by `FUN_000dd27e` (l. 102979) to register `0x50010056`; role not established (hypothesis: ISO-dependent chroma noise setting) |
| 5 blocks of 16 sectors | `E` (I/III against II) and `F` | see §3.4 |

The **step** K modulates the **saturation of the YCbCr matrix**: for E = 0, F = 1, the scale of (Cb, Cr) is 1.170 / 1.092 / 1.057 / 1.000 / 0.968 / 0.918 / 0.852 for K = 0 to 6 (sets 13 to 7). This is the compensation for the saturation that the more contrasty curve adds; it explains why your measurement finds (Cb, Cr) "unchanged" between tone Normal and More contrast (hypothesis on the intention, figures verified).

Special cases:
- **Black and white** (`dbc` = 1, l. 101133-101276): camera matrix, Y row, sectors and saturation table overwritten with hard-coded values after the set is loaded. Already documented in your §4.
- **`dcc` ≠ 0** (l. 101278-101580): three complete hard-coded matrices per group `a28`. Branch probably never taken (see `dcc`, §2.1).

### 2.8 Why "the best-reproducing set changes from one scene to another"

| Cause | Status | Effect |
|---|---|---|
| Tone = Auto (Normal, Portrait, or Custom in Auto): K follows `a1C`, which depends on the scene (`ff4`, brightness `e48`, ISO, `e04`, flash) and is **mixed with the previous shot** (`FUN_000d38a6`, l. 98357-98362) | verified | the set varies by ±1 to ±3 steps, that is, ±15% on the chroma scale |
| Auto white balance: `c` and `e40` computed on the scene, smoothed with the previous shot | verified (code) | jumps between F families; the camera matrices of two families differ by 0.12 to 0.28 on one element |
| Auto saturation (Normal, Softer, Portrait): the gain level varies from 0 to 6 with `e48` | verified (§4) | chroma scale ×1.0 to ×1.3 depending on the scene, **outside the set** |
| Your fit has only the 294 sets to absorb a saturation gain, a hue rotation and a curve: it chooses the neighbor with the right gain | hypothesis | explains that "Vivid" (predicted 94) comes out as 19 and 97 and "More vivid" (predicted 91) as 15 and 93, sets of stronger chroma; and that "Moderate" comes out as 7 and "Enhanced" as 12 (predicted 10): sets of weaker, then stronger chroma |
| Mixing from one shot to the next (weights `a74`, `a78`) | verified (code), temporal nature: hypothesis | the same scene can give a different step depending on the previous shot |

With explicit settings (tone Normal/Less/More, Direct sunlight balance, Normal saturation), the set is **constant**: 10, 13, 7 for E = 0; 94, 97, 91 for E = 2.

Comparison with your fits (F = 1, sRGB except mode II):

| Setting | set predicted by the code | fitted sets (library, crankset) |
|---|---|---|
| Reference Custom (tone Normal, mode I) | 10 | 8, 9 |
| Softer; Custom tone Less contrast | 13 | 11, 12 |
| Custom tone More contrast | 7 | 21, 7 |
| Color mode II (Adobe) | 52 | 66, 52 |
| Color mode III | 94 | 93, 94 |
| Vivid | 94 | 19, 97 |
| More vivid | 91 | 15, 93 |
| Normal, Portrait (curves 2, 1) | 11, 12 | 9, 11 |
| Saturation Moderate / Enhanced (curve 3) | 10 | 72, 7 / 26, 12 |

The fits land either on the predicted value or on a neighbor of the same family (same matrices, different chroma): **the code's predictions are consistent with the measurements, the differences are explained by the saturation and the hue not modeled in the fit**. Hypothesis. Simple test: redo the fit limiting it to the 7 sets of the predicted family (F = 1) and leaving free a chroma gain (saturation table) and an angle (hue table).

The lines "Color mode III; Vivid" of your note (same rotation +6 to +7°, same scale 1.09) are also explained: mode III and Vivid/More vivid share **the same sets E = 2**.

## 3. Question 2: how hue is applied

### 3.1 Reading (verified)

`record[0x4F]` (signed byte, −3 to +3) → `_DAT_97be3de8` = value + 3 (`FUN_000ce4fa`, l. 95179) → written back at record+`0x4F` and `0x45F` (`FUN_000d93a6`, l. 102178-102180). For all the presets except Custom, hue is forced to 3, that is, 0 (l. 95234, 95242, …): **hue acts only in Custom**. The link between the PTP property `0xD02D` (−9 to +9 in steps of 3) and byte `0x4F` was not looked for (it is presumably value ÷ 3).

### 3.2 Application: `FUN_000d846a` (`0xD846A`, l. 101621-101755) (verified)

After the set is chosen, the function copies the live YCbCr matrix (`0x97BE09CC`, 9 integers) into `0x97BE09A8`, then, for the Cb row (`09D8…09E0`) and the Cr row (`09E4…09EC`), computes in software floating point:

```
Cb' = t1 × Cb + t2 × Cr
Cr' = t3 × Cb + t4 × Cr          (Y row unchanged, result bounded to ±0x1FF)
```

where `t1…t4` = `int16` of table **`0x388318`** divided by 10,000, at index `((E × 4 + i) × 7 + h) × 2` with `h` = hue + 3 (0 to 6). The final values are written at record+`0x34E` (sign-magnitude, bit 9 = sign) then loaded by `isp_chargerPuce` into `0x50010034`…

Table (identical for the seven values of `E`, verified on the bytes; ends at `0x3884A0`, just before the curve table `0x3884D8`):

| Menu | h | t1 = t4 | t2 | t3 | angle α = atan(t2/t1) | (Cb, Cr) rotates by |
|---|---|---|---|---|---|---|
| −9 | 0 | 0.9921 | +0.1253 | −0.1254 | +7.20° | −7.20° |
| −6 | 1 | 0.9969 | +0.0784 | −0.0785 | +4.50° | −4.50° |
| −3 | 2 | 0.9993 | +0.0366 | −0.0367 | +2.10° | −2.10° |
| 0 | 3 | 1.0000 | 0 | 0 | 0 | 0 |
| +3 | 4 | 0.9994 | −0.0332 | +0.0331 | −1.90° | +1.90° |
| +6 | 5 | 0.9980 | −0.0620 | +0.0619 | −3.55° | +3.55° |
| +9 | 6 | 0.9961 | −0.0872 | +0.0871 | −5.00° | +5.00° |

Determinant 1.000 to within 2·10⁻⁴: **pure rotation, no change of saturation** (you find a scale of 0.96 to 1.01). The scale is non-linear: about 0.9 degree per menu degree near −9, 0.5 near +9, 0.6 on average.

Agreement with your measurements (measured angle minus the table's angle, per menu step −9 … +9):
- crankset: −7.8 / −4.9 / −2.4 / +1.0 / +2.9 / +4.3 against −7.2 / −4.5 / −2.1 / +1.9 / +3.55 / +5.0: differences −0.6, −0.4, −0.3, −0.9, −0.65, −0.7 (constant to within ±0.3°);
- library: −5.3 / −2.7 / −0.5 / +3.7 / +5.3 / +6.4: differences +1.9, +1.8, +1.6, +1.8, +1.75, +1.4 (constant to within ±0.25°).

The shape (unequal steps, compression towards +9) is that of the table; the constant offset, different from one scene to another, is the remainder of your fit (neighboring set with a different chroma slope). Verified (numerical agreement), mechanism confirmed by the code.

### 3.3 What hue does not affect (verified)

- No choice of set: `de8` is involved neither in the tree nor in `FUN_000dd27e`.
- No write to `0x5001E400`-`E47F`: the sectors come only from the set (§3.4).
- It is applied **after** the set and therefore changes neither the camera matrix nor the sectors.
- The rotation does not depend on `E`: the seven copies of the table are identical, so they can be modified separately.

### 3.4 Format of the 16 sectors

Table `0x38B6C0` (file offset `0x33B6C0`): per set, **160 bytes = 80 big-endian `int16` = 5 blocks of 16**. End of the table at `0x396E80` (294 × 160). Verified.

| Block | Offset in the set | Destination RAM → record → register | Neutral values | Content observed |
|---|---|---|---|---|
| 0 | `+0x00` | `0x97BE0868` → record `0x37A` → **not loaded** by `isp_chargerPuce` | 0 | always 0 in the 294 sets |
| 1 | `+0x20` | `0x97BE0828` → `0x39A` → **`0x5001E400`** | 256 | 184 to 256 |
| 2 | `+0x40` | `0x97BE07E8` → `0x3BA` → **`0x5001E420`** | 0 | −94 to +3 |
| 3 | `+0x60` | `0x97BE07A8` → `0x3DA` → **`0x5001E440`** | 0 | −96 to +1 |
| 4 | `+0x80` | `0x97BE0768` → `0x3FA` → **`0x5001E460`** | 256 | 170 to 256 |

Written to the record in 10-bit sign-magnitude (`negative value → |v| | 0x200`, `FUN_000d93a6`, l. 102049-102105). The value 256 (0x100) is the neutral of blocks 1 and 4; the hard-coded branches of the code (l. 101278-101580) use 255 as the neutral for these blocks.

**Verified in October 2026 by three flashed probes** (`d200-preglages.md` §7): the 2×2 matrix below is right, not transposed, at full strength; on the other hand the sectors are not slices starting from +Cb: 16 nodes every 22.5°, interpolated, sectors 0, 4, 8, 12 on the axes −Cb, +Cb, −Cr, +Cr (map in `d200/outils/d200_etage.py`). Original hypothesis: for each sector s (0 to 15), the four words form a 2×2 matrix applied to (Cb, Cr): `[block1 block2; block3 block4] / 256`, neutral = identity. The non-neutral values do look like that (diagonal 170-256, cross terms −96 to 3), but the exact wiring is in the chip. If the 16 sectors are slices of 22.5° of the (Cb, Cr) plane starting from +Cb (also a hypothesis), the corrected sectors (4 to 7 and 10-11 for mode I) cover the reds-oranges-yellows (Cr > 0, Cb < 0) and the greens (Cr < 0, Cb < 0).

Really distinct sector sets: **only 6** over 294 sets, constant over the 7 steps:

| Sector set | Sets concerned (E, F) | Non-neutral sectors |
|---|---|---|
| mode I, F0 | (0, 0), (5, 0) | 10, 11 (block1 184, 214; block2 −57, −19; block3 −15, −6; block4 250, 244) |
| **mode I, F1** | (0, 1), (5, 1) | 4 to 7, 10, 11 (e.g. sector 5: 245, −94, −14, 237) |
| mode I, F2 | (0, 2), (5, 2) | 10, 11 |
| mode III, F0 | (2, 0), (6, 0) | 10, 11 |
| **mode III, F1** | (2, 1), (6, 1) | 5 to 7 (e.g. sector 6: 230, −54, −45, 221) |
| neutral | all the rest (mode II, F3, F4, F5, mode III F2…) | none |

For your session (Direct sunlight): modes I and III have their F1 sectors, mode II has none, and nothing depends on the hue.

## 4. Question 3: saturation

### 4.1 Path (verified)

`df8` (`record[0x4C] & 3`) → `FUN_000dd1ca` (`0xDD1CA`, l. 102934) → `FUN_000dd084` (`0xDD084`, l. 102848) → copy of **one column** of table `DAT_003A62DD` (1,024 rows × 48 columns, stride `0x30`) to `0x97BE7F18` (`FUN_000dcff8` returns this address) → `isp_chargerPuce` copies it as 1,024 words to **`0x5001EC00`** (l. 9838-9839). The table ends at `0x3B22DD`, start of the B&W curve (`0x3B22DD`): consistent with your symbols.

Choice of the column:

| `df8` | Menu | Column = 8 × (ISO class) + level | Reading of the level |
|---|---|---|---|
| 0 | Auto | level read in `0x3A5CCB[e48 × 6 + ISO class]` (256 × 6 bytes) | level 0 if `e48` < `0xAB`, then 1 (`0xAB`), 2 (`0xB3`), 3 (`0xBA`), 4 (`0xC2`), 5 (`0xCA`), 6 from `0xD7` |
| 1 | Normal | level 0 | |
| 2 | Moderate | level **7** | |
| 3 | Enhanced | level **6** | |

Selection at `0x3A62CB`: rows `df8 − 1` = (0, 8, 16, 24, 40, 40), (7, 15, 23, 31, 47, 47), (6, 14, 22, 30, 46, 46) for the six ISO classes (100, 200, 400, 800, 1600, 3200). Columns 32 to 39 are never chosen. Between two ISO classes (difference `e3C − 0x3C − 12 × class`, in twelfths of an EV), `FUN_000dd084` (l. 102856-102929) takes the column of the upper class for a difference of 6, 8 or 10, and that of the lower class in all other cases (0 to 5, odd values included).

### 4.2 Content (verified; reading "gain ×128": hypothesis)

Gain as a function of the row index (0 to 1023, which I read as the chroma amplitude, hypothesis), ISO 100, 128 = ×1:

| Row | 8 | 32 | 64 | 128 | 256 | 512 | 768 | 1023 |
|---|---|---|---|---|---|---|---|---|
| level 0 (Normal) | 80 | 115 | 128 | 128 | 128 | 118 | 98 | 89 |
| level 6 (Enhanced) | 80 | 117 | 157 | 166 | 137 | 124 | 100 | 89 |
| level 7 (Moderate) | 80 | 108 | 108 | 108 | 108 | 103 | 94 | 89 |

Level 7 is a **plateau at 108/128 = 0.84** (your 0.82 to 0.84); level 6 rises to 1.23-1.30 for low to medium chromas then comes back towards 1 (your 1.16 to 1.21 on average). Levels 1 to 5 are intermediate between 0 and 6; they are reached only by the Auto mode. At high ISO, the start of the curve is lower (43 against 80 at row 8, ISO 1600): reduction of the chroma of near-neutral tones.

### 4.3 What stays outside the saturation path

- **The set**: its YCbCr matrix carries a chroma scale that depends on K and `E` (§2.7), not on the saturation setting.
- **The color mode**: III is more saturated than I because its sets are, independently of `df8`.
- Presets: Vivid and More vivid force `df8` = 3; Normal, Softer, Portrait force `df8` = 0 (Auto, hence dependent on the scene through `e48`); B&W forces 1 then overwrites the table with `0x3B32DD` (l. 102967-102972).

## 5. Question 4: resources used by a single Optimize image entry

Method: I simulated `FUN_000ce4fa` + `FUN_000d3ee6` (Auto step included, all the step values of the table) for the 7 presets and for Custom (4 tone settings × 3 color modes, `dfc` = 0 or 1), then noted who reaches what (`reach.py`). Status: verified (on the code read).

| Resource | Reached by | Replaceable on its own? |
|---|---|---|
| **B&W**: hard-coded matrix and Y row (`0xD7840`-`0xD78A6`), curve `0x3B22DD`, saturation table `0x3B32DD`, forced sectors | B&W only | **yes** (already exploited in your §5) |
| **Sets E = 1 (42 to 83)** and **curves 7 to 13** (group II) | **Custom + color mode II** only (the presets never produce E = 1 nor group II) | **yes**, but mode II assumes `dfc` = 1 (Adobe RGB, hypothesis): the JPEG then comes out in Adobe RGB |
| Hue rotation table `0x388318` | Custom only (presets: hue forced to 0) | **yes**, and per value of `E` separately |
| Saturation columns of level 7 (7, 15, 23, 31, 47) | Custom + Moderate only | yes |
| Columns of levels 1 to 5 | Auto mode of saturation (Normal, Softer, Portrait, Custom in Auto) | no, shared between these entries |
| Columns of level 0 | Custom + Normal, and the Auto mode when `e48` < `0xAB` | no |
| Columns of level 6 | Vivid, More vivid, Custom + Enhanced | no |
| Curves 14 to 20 / sets E = 2 | Vivid (curve 17, step 3), More vivid (curve 20, step 6) **and** Custom mode III (all steps) | no: a preset is only a special case of Custom |
| Curves 0 to 6 / sets E = 0 | Normal (steps 0 to 6 in Auto), Softer (step 0), Portrait (steps 0 to 4), Custom mode I | no; only steps 5 and 6 escape Softer and Portrait |
| Sets E = 5 and 6 | the same entries as E = 0 and 2, with the Adobe space | reserved for the Adobe space, not for one entry |
| Curve 23 (custom) and K = 2 | Custom + tone "Custom" | yes for the curve; the set (step 2) is shared with the automatic steps 2 |
| Sets E = 3 and 4 (126 to 209) | **no entry** (never produced) | free but unusable without changing the code |
| Families F0, F2, F3, F4 (all values of E) | only through Incandescent/Shade/Fluorescent/Flash balance (low case) or Auto | independent of Optimize image, but reachable by Auto white balance |

Conclusion: **no set and no curve belongs to a single preset** (apart from B&W). Normal, Softer and Portrait share the sets E = 0 and differ by the step and the sharpening; Vivid, More vivid and mode III share the sets E = 2. The collision-free resources are those of **Custom + mode II** (sets 42 to 83, curves 7 to 13), the hue table, and the saturation columns of level 7.

## 6. Other useful findings

- The three other 256-entry tables loaded at `0x5001E600`, `E800`, `EA00` (`FUN_000dcfe0`, `dcfb0`, `dcfc8`; `0x3A22CB`, `0x3A1557`, `0x3A0B57`, 10 sets each) are chosen by the ISO (record+`0x425`, `0x427`, `0x426`; `FUN_000d54ec` and `FUN_000d87fc`): nothing to do with Optimize image, but they influence the rendering at high ISO.
- Sharpening and noise (`FUN_000d87fc`, `0xD87FC`) go through `0x38AED8` (10 words per parameter set), `0x38B3D8` and `0x384818`/`0x384058`/`0x383C78` (depending on bits 5-6 of byte `0x56` (unidentified setting, noise reduction: hypothesis)). Outside the questions, not detailed.
- Useful file offsets: sets `0x334BF8` (+ 48 × n), hue rotation `0x338318`, sectors `0x33B6C0` (+ 160 × n), automatic step table `0x32BCD8`, scene tone value `0x32ACD8`, manual white balance `0x3636E0` and `0x36370A`, saturation columns `0x3562DD` (+ column; stride 48), selectors `0x355CCB` and `0x3562CB`, curves `0x3384D8` (+ `0x200` × n).

## 7. What remains uncertain (not to be written as a fact)

| Point | Why | How to resolve it |
|---|---|---|
| Exact meaning of `e38` (flash?) | byte `record[0xA1]` bits 6-7 not traced to a source | look for the writer of the flash status byte in the record, or a shot with flash and a reading of family F5 |
| Meaning of the four classes `e40` and of `e48`, `e04` | the scene metering comes from `FUN_000ceb7c`/`FUN_000cfc38` (not read in detail) | read these two functions |
| Signed reading of the white balance fine-tuning | `& 0xF` in the pseudo-C for the low nibbles | read the assembly of `FUN_000cdfbe`; no effect at fine-tuning 0 |
| `dfc` = Adobe RGB | deduced from the matrices (M5 ≈ A · M0) and from PTP's refusal of mode II | trace the writer of byte record+`0x4D` bit 7 on the interface/PTP side |
| Role of the last 6 words of a set (per ISO) | only `FUN_000dd27e` reads them, the chip cannot be read | compare two ISOs with a fixed set |
| Exact format of the 16 sectors (2×2 matrix, angle of each sector) | the calculation is in the chip | measure a colored patch with a set with non-neutral sectors and the same without |
| Branch `dcc` ≠ 0 | no writer of bit 4 found, but a write through a pointer cannot be excluded | look for writes through a structure on `DAT_9798D750`+3 |
| Smoothing with the previous shot (`a74`, `a78`) | temporal nature deduced from `FUN_000d3348` (it starts by comparing two timestamps, `0xA98` and `0xB5C`) | read `FUN_000d3348` in full; to be tested with two shots close together with tone Auto |
