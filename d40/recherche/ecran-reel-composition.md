> Report of October 2026. Its useful files are copied into `recherche/ecran-reel/` (tools `coins2.py` and `comparer.py`, scenarios `sc-*.txt`, sheets, trial patch `essai-style1.json`); the paths `…/scratchpad/ecran-reel/` below refer to it. The trial firmwares are not copied (to be rebuilt from the patch).

> **Continuation (October 2026, evening)**: Thomas chose the Graphic style everywhere. Kept: correction B (menus) and correction C (black JPEG background), plus forcing the info screen to Graphic (`0x9B874`). §4.1 is done (`--style` of the emulator). Detail and checks: README, "First flash and resuming in the cloud".

# Real screen of the D40 against the emulator: why the Pip-Boy menu is blue, white and green on the camera

Investigation of October 2026, firmware flashed `build/v1-sans-bandeau/BD400111.BIN` (sha256 `49b40233…`, rebuilt identically with `patch.py patchs/v1-sans-bandeau.json`). No project file was modified; everything produced is in this folder (`ecran-reel/`). **[V]** = verified (code read, bytes, emulator trace); **[H]** = hypothesis.

## In one sentence

There is neither a hidden video plane, nor transparency, nor an image under the menus: **the D40's menus have two color sets, chosen by the "Info display format" setting** (Classic = set 0, Graphic or Wallpaper = set 1). The emulator starts in Graphic (set 1), Thomas's camera is in Classic (set 0), and the Pip-Boy color patch recolored only set 1, plus a range 0x21–0x41 that catches by accident the background of the lists of set 0. Put in Classic (`poke8 0x83CED0FF 0x00`), the emulator reproduces the camera: navy blue background, light column, green rows in the sub-screens, light info screen (sheet `planche-boitier-vs-emulateur.png`).

## 1. How the screen is composed

### Display chain [V, emulator traces and pseudo-C]

1. **Everything is drawn in the interface buffer** (OSD) pointed to by `0x83CE0230` (= `0x83BD6510`): 640×480, Y then Cb (+0x4B000) and Cr (+0x5DC00) at 320×240. The CPU writes into it (`rectangle_remplir` `0x7D72A`, texts, icons, `osd_tracerBloc`); the 2D engine `0x40060000` does only the full-screen clear there (`osd_effacer` `0x7D5FA`, command `0x47vv`, vv = Y, Cb or Cr byte of palette `0xD87C3`) and, in Graphic style only, rectangle copies (command `0x4600`, see below).
2. **The resizing engine `0x40020000` copies the OSD into a screen image** (`FUN_00069730` for the LCD, `FUN_00069808` for the video output, called by task 18). Programming in `FUN_00060172`: **source = `0x4002100C`, destination = `0x40021008`** (CARTE §7 says the opposite: to be corrected), destination width/height `0x40020008`/`0x40020006`, source step `0x40021006`, destination step `0x40021004`, scale step `0x4002000C`/`0x4002000A` (8.8, computed by `0xBE78C`), fill value `0x4002002E` (0x00 for Y, 0x80 for Cb/Cr), mode through table `0xD0638`.
   - LCD: Y 640×480 → 960×240 in an intermediate buffer `0x83A2E900` (step 0x3C0) then second pass (`0x6A6F8`, registers `0x40020038`–`0x4002004C`) to the screen image; Cb and Cr 320×240 → 480×120.
   - Video: 640×480 → 640×432 centered at (32, 24) in a 720×480 image (`+0x43A8`).
3. **Two alternating screen images**, `0x83A66D10` and `0x83AE6510`, first filled with black by the 2D engine (commands `0x6F00` Y = 0 and `0x6F80` C = 0x80, `FUN_000698d4`, `FUN_000699da`).
4. **The display controller `0x40040000` reads a single image**: Y address `0x40040308`, Cb/Cr offsets `0x4004030C`/`0x40040310` (LCD: 0x38400 and 0x46500), size `0x40040318`/`0x4004031A` (LCD: 960×240; video: 720×480), on `0x40040300` = 0x4002 (LCD) or 0x4000 (video), output `0x40040004` = 0x4000 (`FUN_00069b22`, task 18). YCbCr→RGB matrix at `0x40040044`–`0x4004004C`, copied (`FUN_00069ade`) from a settings block pointed to by `0x83EB3A44` (+0x16A), default values in ROM `0xE252E`: `40 00 5A | 40 EA D3 | 40 71 FF | 00`, i.e. /64: R = Y + 1.406 Cr; G = Y − 0.344 Cb − 0.703 Cr; B = Y + 1.766 Cb. This is the **full-range** JFIF conversion, without the offset of 16 [strong H: role deduced from the values; a real camera may have different calibrated values].

**No plane under the OSD, no color key, no hardware alpha**: the only plane address register written is `0x40040308`, and the screen image receives only black then the resized OSD [V for the screens traced: startup, info screen, menus; H for playback and the Retouch menu, not traced]. Transparency exists only in software: bit 0 of the glyphs of `osd_tracerBloc` not written (CARTE §9), and saving/restoring of rectangles by the 2D engine (Graphic).

### Where the navy blue and the light column come from [V]

They are **CPU fills (and one clear by the 2D engine) with entries of palette `0xD87C3`**, chosen in tables with two columns (style 0, style 1):

- `style_courant` (`0x4C1C2`) returns 0 or 1: `*(0x83CE987C) != 0` [V, disassembly]; `0x83CE987C` is written by `FUN_0004c1d4` = bits 6-7 of `0x83CED0FF` if `(0x83CE98D9 >> 4) ≤ 3`, otherwise bits 4-5 [V]. These two fields are the two "Info display format" settings (P, S, A, M and Digital Vari-Program: 0 Classic, 1 Graphic, 2 Wallpaper, `desassemblage/menus.txt` screens 77-78) [V for the values 0/1/2, H for the exact assignment of bits 6-7 to modes P, S, A, M]. `0x83CE987C` appears only twice in the binary (`0x4C1C4`, `0x4C1E4`): only `style_courant` reads it [V].
- The emulator starts with `0x83CED0FF = 0x51` (Graphic everywhere) [V, `peek`]. Thomas's camera is in Classic for the mode it was in [V through the reproduction below].

Roles noted (`watchw` traces on dots of the screen, callers read):

| Table | Role | Style 0 (camera) | Style 1 (emulator) |
|---|---|---|---|
| `0xD8758` | full-screen clear (`osd_effacer`, command 0x47E3/0x4780/0x477B in style 0) **= background of the tab column** | **0x13** white (237, 249, 245), not recolored | 0xAD → black |
| `0xD8724` | menu background (`menu_fond`, RP `0x146F0E`) and box of the active tab | **0x17** navy blue (15, 21, 42), not recolored | 0xC8 → black |
| `0xD8728` | line of the column | 0x19 slate | 0xC9 → line green |
| `0xD872C`/`0xD8738`, `0xD8730`/`0xD8734` | boxes of the inactive tabs (`FUN_00147464`) | 0x50/0x4F, 0x4E/0x4D light grays, not recolored | 0xCA…0xCD → dark green |
| `0xD873C` | rows of the top-level screens (`FUN_001483dc`) and indent strip on the left of the lists (`FUN_001478ae`, RP `0x1478E4`) | **0x51** slate (44, 47, 67), not recolored | 0xCE → black |
| `0xD8740` | **list area of the sub-screens** (`FUN_00148484`, RP `0x1484D6`) | **0x22, recolored green** | 0xCF → black |
| `0xD8744` | text | 0x01 → green | 0xD2 → green |
| `0xD8748` | grayed text | 0x0D gray, not recolored | 0xD1 → soft green |
| `0xD8750` | title | 0x12 → line green | 0xD0 → green |

Complete table of the 40 tables (`0xD8720`–`0xD87BC`) with original and V1 colors: `tables-roles.txt`.

**Info screen**: `FUN_0009b7ae` computes its own style (`0x83CEE4BF`, same formula on `0x83CED0FF`) [V]:
- Classic (0): everything with the CPU with entries 0x6E (light cyan panel), 0x75, 0x76, 0x49, 0x4A, 0x22, plus 0x17/0x19/0x51; **no JPEG, no 0x46xx copy** (log of the 2D engine) [V]. This is the "light white / sky blue background" of the video: Nikon's Classic screen, which the patch hardly touched.
- Graphic (1): `FUN_000a6d70(0x22)` copies into RAM the **JPEG of `0xDFBB2`** (9,730 bytes, 640×480: light gray gradient with a gray disk and a strip on the right, extract `jpeg/0dfbb2.jpg`), decodes it with the codec `0x40030000` (`FUN_000690a4`; outputs Y `0x83902900`, Cb `+0x4B000`, Cr `+0x25800`: planar 4:2:2) then places it in the OSD with the resizing engine, entry 0x22 serving as the fill value [V for the code, H for the role of 0x22]. Then the background is saved (`0x4600` OSD → `0x83B65D10`) and restored by rectangles (52 `0x4600` copies at startup). **On the camera in Graphic, the Pip-Boy info screen will therefore have this light gray background**, not the black of the emulator [H for the rendering, V for the loading].
- Wallpaper (2): `FUN_000ab24e` (user background, flash `0x160010`) and a strip in 0xB1 [V].

## 2. Why the rows of the sub-screens are green

Drawing order of a sub-screen (Programme), noted with `watchw` on the dots (400, 160) and (120, 160) in style 0 [V]:
1. `menu_fond` fills with 0x17 (Y = 0x23);
2. `FUN_00148484` fills the whole list area {x 0x2A, y 0x28 or 0x43, w 0x10B, h 0xC4 or 0xA8 units} with `0xD8740[style]` → **0x22, green (Y = 0xA4)**;
3. `FUN_001478ae` repaints the indent strip of each row (0x2C units = 88 dots) with `0xD873C[style]` → **0x51 slate (Y = 0x3A)**: this is the navy blue strip on the left;
4. the text is drawn in `0xD8744[style]` = 0x01 → green on green, unreadable; the chosen row receives the bar (gradient 0x21–0x41, green) and the black text: the only one readable.

The primitive is `rectangle_remplir` (`0x7D72A`, CPU), not the gradient `0x7E0A0`. **What our patches changed**: `outils/pipboy.py` turns `list(range(0x21, 0x42))` green (roles noted with a probe in the emulator, hence in style 1 only, for the gradient of the bar); 0x22, 0x32, 0x33, 0x34 are also colors of style 0 (list background and other roles), turned green by accident. All the entries specific to style 1 (0xC8–0xDE, 0xAD, 0x93) were recolored, almost none of style 0 [V, `tables-roles.txt`].

**What the emulator does differently from the hardware for these points: nothing.** The drawing is the same code; only the starting setting differs. With `poke8 0x83CED0FF 0x00`, the emulator shows exactly the camera's image [V: `sorties/comp-00/programme.png`, `preglage.png`].

Detail of the video: at 13.5 s, "Portrait" and "Street" are half visible because the bar changes row during the exposure (persistence of the LCD) [H].

## 3. Possible corrections

### A. Without flashing: set the camera
Setup › Info display format › both rows on **Graphic**. The menus become those of the emulator (style 1) [V in the emulator, H on the camera]. Price: the Graphic info screen will have Nikon's light gray JPEG background under the green elements.

### B. Firmware, 2 bytes: menus always in style 1 (tried in the emulator)
`0x4C1CE` (file offset `0xC1CE`): `C0 04` (`LDI:8 #0,R4`, delay slot of the `BEQ:D`) → **`C0 14`** (`LDI:8 #1,R4`). `style_courant` then returns 1 on both paths. The changed instruction remains an `LDI:8`, allowed in a delay slot (the emulator's guards pass).
- Trial `essai-style1.json` = `v1-sans-bandeau.json` + this patch (145 patches, without overlap), firmware `fw-essai-style1/BD400111.BIN` (CRC `e8a3`, not to be flashed as is) [V].
- In Classic (`0x83CED0FF = 0x00`): PRISE DE VUE (shooting), Programme, Préréglage (preset), PERSO (custom), help: **0 dots different** from the captures in style 1; the info screen stays Classic (0 dots different from the Classic screen) [V].
- Scenario `secours` played in Classic: flashed firmware 91 checks OK and 20 failures (all of them colors of dots of the OSD, the navigation to Firmware version and "Update?" passes: 60 pointer and mode checks OK); trial firmware 111/111 [V]. The rescue route therefore already works on the camera, only its colors differ.
- The 126 callers of `style_courant` are interface code (122 between `0x120000` and `0x153000`, plus `0x5A76C`, `0x7EDF4` aide_effacer, `0x7F414`); the info screen does not use it [V for the list of callers and the two occurrences of `0x83CE987C`; H: no other reader through a computed address, role of `0x5A76C` not read].

Variant without code: copy in the tables `0xD8720`–`0xD87BF` the style 1 column over the style 0 column (and the block of icons per style `0xD97C4`, step 0x30). Longer, and other tables per style may exist: B is safer.

### C. Black Graphic info screen (data only)
Replace the JPEG `0xDFBB2` (offset `0x9FBB2`, 0x2602 bytes, immediately followed by other data at `0xE21B4`: no extra room) with a dark Pip-Boy background **of the same structure**: baseline JPEG, 640×480, Y 2×1 / Cb 1×1 / Cr 1×1 (4:2:2), one DQT with 2 tables, standard DHT (418 bytes), without APP0 or restart interval [V for the original structure]. A plain or almost plain background fits in 2 to 4 KB. The length 0x2602 is hard-coded twice (`LDI:20` at `0xA6DB4` and `0xA6DE0`): keep the length and pad with zeros after EOI [H: the codec stops at EOI], or change the two constants. Cannot be tested in the emulator as long as the codec is not emulated (§4).

### D. Classic info screen in green (optional)
Recolor its entries (0x6E, 0x75, 0x76, 0x49, 0x4A, 0x22, 0x17, 0x19, 0x51…). With B, the menus no longer use the entries of style 0, but other screens may share them: to be probed first, as for V1, with the emulator in Classic [H].

### E. Black
The controller converts in full range [strong H]: the "black" entry 10 80 80 (Y = 16) gives (16, 16, 16) on the LCD, a very dark gray. For a true black, Y = 0 (like entry 0x00 `00 80 80`) [H].

## 4. What has to be added to the emulator

In order of usefulness:
1. **The info display format as a parameter** (done without changing anything in the code: `poke8 0x83CED0FF <v>` at 1 M instructions, with the language). Play each interface scenario in Classic (`0x01`) and in Graphic (`0x51`, starting value of the emulator), or even Wallpaper (`0xA1`); by default, the settings of Thomas's camera. My trials used `0x00`, which also changes bit 0 (another setting, not identified): without effect on the menus (trial B at `0x00` is identical dot for dot to the captures at `0x51`) [V], effect on the info screen not verified. A color `expect8` is valid for one style only. This is the only correction needed to get back what Thomas films [V].
2. **JPEG codec `0x40030000`**: at the start (`0x40030F20` ← 0x4001), read the JPEG at `0x40030F28` (length passed to `FUN_000690a4`, 0x2602 here), decode it (ImageIO, then RGB → full-range YCbCr, or a decoder that returns the raw YCbCr) and write Y, Cb, Cr in planar 4:2:2 at the addresses `0x40030F10`, `0x40030F14`, `0x40030F18`; raise the ready state. Gives the Graphic and Wallpaper backgrounds.
3. **Resizing engine `0x40020000`**: a real change of scale (nearest neighbor is enough) with the registers of §1 (source `0x4002100C`, destination `0x40021008`, steps, sizes, fill `0x4002002E`). Necessary for the decoded JPEG to arrive in the OSD, and for the LCD screen image.
4. **2D engine, command `0x46xx`** (rectangle copy: source `0x40060094` step `0x4006008C`, destination `0x40060098` step `0x4006008E`, size `0x40060090`×`0x40060092`; `0x40060084` = 0 and `0x40060088` = 0xFFFFFFFF, no doubt color key and mask [H]) and `0x6Fxx` (fill, like `0x47xx`). Today neither one acts (only `0x47xx` and bit 0x2000 without 0x4000 are emulated): saving and restoring of the background of the Graphic info screen, hence the remains reported in the emulator's README.
5. **"What the LCD shows" capture**: read the image designated by `0x40040308` (+ `0x4004030C`, `0x40040310`, size `0x40040318`×`0x4004031A`) and convert with the matrix `0x40040044`–`0x4004004C` (full range) instead of the BT.601 conversion with offset 16 of `Ecran.java`. Keep the capture of the OSD (sharper) for the dot checks.

## 5. Verify against the camera's images

Tools written for this investigation (folder `recherche/ecran-reel/outils/`, to be taken into the project if useful):
- `coins2.py <photo>`: finds the 4 corners of the screen (mask of blue or green hue, or very light and barely saturated; skin is excluded); to be corrected by hand when a finger covers a corner (info screen at 8.5 s).
- `comparer.py <photo> <4 corners> <output> <capture>…`: straightens the screen to 640×480 (the rows, the column and the title fall on the emulator's to the dot) and classifies a 32×24 grid into green, blue, light, dark, robust to the phone's exposure; score = share of the cells of the same class.

Results (images straightened in `frames/redresse-*.png`, sheet `planche-boitier-vs-emulateur.png`) [V]:

| Image from the camera | Emulator Classic (0x00) | Emulator Graphic (0x51) |
|---|---|---|
| 10.5 s PRISE DE VUE | 72% | 5% |
| 13.5 s Programme | 84% | 11% |
| 23.5 s Préréglage | 76% | 12% |
| 28.5 s PERSO | 55% (reflection on the right, different custom settings) | 3% |
| 8.5 s info screen | 61% ("Lens not attached" banner, which the fake A does not send) | 2% |

A possible mechanical check: for each reference capture from the camera, a threshold (for example 70% in Classic) and a difference of at least 40 points from the other style.

## 6. To be corrected in the documentation (not done, read only)

- CARTE §9: "style = `FUN_0004c1c2`" → it is the Info display format setting (0 Classic, 1 Graphic or Wallpaper); the roles noted and the Pip-Boy palette are valid only for style 1.
- CARTE (redim_lancer, symbols): source `0x4002100C`, destination `0x40021008`, and not the opposite.
- README of the emulator, limit 1: the JPEG background exists only in Graphic (and Wallpaper); in Classic the info screen is entirely drawn by the CPU and the emulator renders it faithfully. The resizing engine is not used only for the LCD: it also places the decoded JPEGs in the OSD.
- README, "What a successful test proves": add that the colors are valid only for the simulated style.

## Files (all in this folder)

- `planche-boitier-vs-emulateur.png`: straightened camera, emulator Classic, emulator Graphic, 5 screens.
- `planche-styles.png`: the 6 screens in both styles.
- `tables-roles.txt`: the 40 color tables, original and V1 colors.
- `essai-style1.json`, `fw-essai-style1/BD400111.BIN`: trial of correction B (do not flash without going through the project's build).
- `jpeg/`: the embedded JPEGs (`0dfbb2.jpg` Graphic background, `160010.jpg` factory wallpaper, `152940.jpg` PictBridge, `0e8fe4.jpg`).
- Scenarios `sc-*.txt`, logs `log-*.txt`, captures `sorties/`.
