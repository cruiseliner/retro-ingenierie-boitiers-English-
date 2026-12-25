# Nikon D200: modified firmware, five renderings straight to JPEG

Same approach as for the D40: firmware B 2.01 is mapped, emulated, then modified **through data only** (rendering tables, curves, menu texts), starting from Nikon's official file. **V2 flashed and validated by the author on their own camera (October 2026).**

## Download or rebuild

- **Ready to flash** (modified Nikon firmware, provided for convenience, without warranty; Nikon's rights reserved): [`d200-v2.zip`](https://github.com/ThomasHMD/retro-ingenierie-boitiers/releases/download/d200-v2/d200-v2.zip), with its `LISEZMOI.txt`.
- **Rebuild it** from the official firmware: download the D200's 2.01 update from Nikon (`F-D200-V201W.exe`), open it with `unar`, put `B2000201.bin` in `~/Library/Caches/retro-ingenierie-boitiers/firmware/d200-201/` (or the folder given by the `D200_FIRMWARE` variable), then, from the root of the repository:

```bash
python3 d40/patch.py d200/patchs/d200-v2.json --sortie <folder>
```

`patch.py` verifies the sha256 of the official firmware and each original byte (by its checksum), refuses any patch outside the ranges the update rewrites or inside the flasher, recomputes the CRC and writes `B2000201.BIN`, with sha256 `428473ff8f915932327add759fd68dcec6c4c5ae2e0ce7b0c6530403e4aedbce`.

## Flashing

1. Setup › Firmware version: read **A 2.01 and B 2.01**. Any other version: do not flash.
2. EN-EL3e battery full, or AC adapter: a power cut during writing is the only real risk of bricking.
3. First prepare a **return card**: a card formatted in the D200, with only Nikon's official `B2000201.bin` (sha256 `b7cee24dd2034645337cca500109d2ce987bee4ba8bfb521c3285c623f3407d1`) at the root.
4. Flashing card formatted in the D200, the modified `B2000201.BIN` alone at the root; check its sha256.
5. Setup › Firmware version › update › Yes; touch nothing until the final message; switch off, switch on again.
6. Check: Optimize image displays Normale, Chrome, Positive, FP4, HP5, Personnalisée, Tri-X (the French menu: Personnalisée is Custom).

Going back to Nikon: same procedure with the return card. The renderings run only when a picture is taken and the texts are used only by the menus: the Setup menu stays reachable for reflashing. Flashing a modified firmware is done at your own risk (see the main README, "Legal notes").

## What V2 does

| Nikon's entry | Becomes | Target |
|---|---|---|
| Normal, Custom | unchanged | |
| Softer | **Chrome** | measured Classic Chrome (RAW + JPEG pairs) |
| Vivid | **Positive** | measured Positive Film (Ricoh GR III) |
| More vivid | **FP4** | Ilford datasheet |
| Portrait | **HP5** | Ilford datasheet |
| Black-and-white | **Tri-X** | after a preset I bought and liked a lot, checked against the Kodak datasheet |

V2 changes only data (the four rendering slots and the Tri-X curve) and the CRC, no code; all the emulator's checks pass; an independent review validated it before flashing: [`recherche/d200-v2-relecture.md`](recherche/d200-v2-relecture.md).

- **V1**: flashed and verified shot by shot, but the renderings looked too much alike: Chrome and Positive at a median ΔE2000 of 1.0 to 1.3 from each other, the three black and whites 5 to 10 levels out of 255 from one another.
- **Color, V2**: for Chrome and Positive, the matrix and the 16-sector stage are fitted together on the RAW + JPEG pairs of the original cameras. The largest differences drop (Chrome, 90th percentile: 1.9 → 1.6 on held-out images). Then a deliberate typing: saturation × 0.8 for Chrome, × 1.2 for Positive, which doubles the difference between the two (from 2.4 to 5.4 and from 1.4 to 3.2 depending on the shot).
- **Black and white, V2**: each film has its own printing paper, the scene's gray kept at 118.

  | Film | Print | Levels from −2 to +2 EV |
  |---|---|---|
  | Tri-X | hard paper, deep blacks, clean whites | 17 / 47 / 118 / 200 / 241 |
  | HP5 | soft paper, matte blacks | 55 / 78 / 118 / 162 / 203 |
  | FP4 | medium contrast, long highlights | 34 / 64 / 118 / 180 / 224 |

The renderings in images (simulations, which match the camera JPEG to within the measurement floor): [`../README.md`](../README.md#the-nikon-d200-in-simulation).

## What we learned

- **The 16-sector color stage is decoded.** A wheel of 48 hues photographed over USB, then three flashed probes (each one changes only data, reviewed before flashing: `patchs/d200-sonde-secteurs*.json`): 16 nodes every 22.5° of hue in the (Cb, Cr) plane, each carrying a 2×2 matrix, with linear interpolation between two neighboring nodes. The difference between the simulator and the camera JPEG, measured in (Cb, Cr), goes from 5.5-7.1 to 1.1-1.4, that is, the measurement floor (1.3 on a neutral control); on Nikon's settings, which were not used to build the model, it drops by 19 to 38%. Code: [`outils/d200_etage.py`](outils/d200_etage.py); details: [`recherche/d200-preglages.md`](recherche/d200-preglages.md) §7.
- The firmware, its image tables, its texts and the areas never to touch: [`recherche/d200-firmware-image.md`](recherche/d200-firmware-image.md); which table for which rendering: [`recherche/d200-choix-des-tables.md`](recherche/d200-choix-des-tables.md); what USB allows: [`recherche/d200-ptp-usb.md`](recherche/d200-ptp-usb.md).

## Folders

| Folder | Content |
|---|---|
| [`outils/`](outils/) | JPEG simulator based on the firmware's tables, 16-sector stage, color and black and white renderings, presets (combined patch), menu texts, USB control (probes, sessions) |
| [`patchs/`](patchs/) | `d200-v2.json` (the complete V2), its pieces, V1 and the measurement probes; Nikon's bytes given by their checksum |
| [`recettes/`](recettes/) | `etage-v2.json` (fitted matrices and 16 sectors), `matrices.json` |
| [`emulateur/`](emulateur/README.md) | runs the functions of the firmware's image engine in the FR core of the D40's emulator, to check a patch before flashing |
| [`desassemblage/`](desassemblage/) | symbols and Ghidra scripts to redo the analysis from the official firmware |
| [`recherche/`](recherche/) | the reports |
| [`sondes/usb/`](sondes/usb/) | raw USB readings from the camera (settings, banks, curves), serial number erased |

The D200's tools reuse those of the D40 (`d40/outils/`, `d40/patch.py`, the emulator) and its measured renderings (`d40/recettes/mesures/`).
