# Nikon D40: V5

A D40 from 2006 that produces five looks straight out of the camera as JPEG (Hasselblad, Classic Chrome, Positive, Tri-X, HP5), with a Pip-Boy style menu and real exposure programs. Flashed on my camera in October 2026, in use since.

| Entry in the Préréglage (preset) menu | Name kept in the EXIF | Look | Measured difference (ΔE2000 median, p90) |
|---|---|---|---|
| Hasselblad | Soft | HNCS rendering of the Hasselblad X2D | 2.7 (3.8), 1 shot |
| Chrome | Vivid | Classic Chrome (JPEG of the Fujifilm X-T4) | 1.4 (2.7), 1 shot |
| Positive | More Vivid | Positive (Ricoh GR III) | 1.6 (2.8), 3 shots |
| Tri-X | Portrait | Tri-X 400, based on a preset I bought and liked a lot | 0.5 (2.8), 4 shots |
| HP5 | Black And White | HP5+ (Ilford datasheet, grade 2 print) | 2.7 (4.6), 11 shots |

The menu also keeps Nikon (original rendering) and Personnalisée (custom); the photo records the preset in Nikon's "Optimize Image" field, reused. Measurements and reservations: [`../d750/recherche/resultats-mesures.md`](../d750/recherche/resultats-mesures.md) (D40 part).

Programs (in P only), with the on-camera names in French: Standard (Nikon's program line), Sujet rapide (fast subject: wide open, 1/500 minimum), Portrait (wide open, 1/125), Street (f/5.6, 1/250), Profondeur (depth of field: f/11, 1/focal length), Piqué max (maximum sharpness: wide open + 2 EV, bounded to f/5.6–f/8, 1/focal length). A program switches Auto ISO on, with the maximum ISO that is set: the ISO rises to hold the aperture and the shutter speed.

## The Pip-Boy menu

These are **captures from the emulator**, not photos of the screen: the real V5 firmware runs on the computer ([`emulateur/`](emulateur/README.md)), and each image is its screen as it displays it. The 27 captures and how to redo them: [`captures-emulateur-v5/`](captures-emulateur-v5/LISEZMOI.txt). The menu itself is in French.

| | |
|---|---|
| <img src="captures-emulateur-v5/pipboy-00-infos.png" width="320" alt="shooting info screen, in green"> | <img src="captures-emulateur-v5/pipboy-01-prise-de-vue.png" width="320" alt="PRISE DE VUE (shooting) tab: Préréglage, Programme, ISO auto"> |
| Shooting info screen | PRISE DE VUE (shooting) tab |
| <img src="captures-emulateur-v5/pipboy-03-preglage.png" width="320" alt="Presets: Nikon, Hasselblad, Chrome, Positive, Tri-X, HP5, Personnalisé (custom)"> | <img src="captures-emulateur-v5/pipboy-05-programme.png" width="320" alt="Programs: Standard, Sujet rapide, Portrait, Street, Profondeur, Piqué max"> |
| The presets, one per look | The exposure programs, in P |
| <img src="captures-emulateur-v5/pipboy-02-aide-preglage.png" width="320" alt="help of the Préréglage menu"> | <img src="captures-emulateur-v5/pipboy-13-si-trop-sombre.png" width="320" alt="ISO auto, Si trop sombre (if too dark): lower the shutter speed, raise the ISO, underexpose"> |
| The "?" help of each entry | Auto ISO: what to do if the scene is too dark |

## How it was done

The details, day by day and proof by proof: [`NOTES-TECHNIQUES.md`](NOTES-TECHNIQUES.md); the firmware map: [`CARTE.md`](CARTE.md).

1. **The firmware is on Nikon's site, in clear.** Two processors: the B (4 MB: image, interface, files, USB) and the A (256 KB: exposure, flash, command dial). Each file ends with a CRC16 XMODEM; the camera also checks the size and a signature. Nothing else: a modified file with the right CRC is accepted.
2. **The map**: disassembly with Ghidra and the ghidra-fr60 extension (Fujitsu FR processor, µITRON kernel), symbols named and verified one by one ([`desassemblage/`](desassemblage/), `regenerer.sh` redoes everything from the binary). In it were found the 28 tone curves (format decoded, re-encoded byte for byte), the color matrices, a correction stage with 16 hue sectors, the settings of each preset, the texts and the menus.
3. **The probes**: two "data only" firmwares that change tables in a recognizable way, photographed, to establish what each table does (for example the order and the angle of the 16 hue sectors).
4. **The simulator** ([`outils/simulateur.py`](outils/simulateur.py)) remakes the D40's JPEG from a NEF, with the original or patched tables: 0.9 to 2.8 of ΔE against the real JPEGs. The looks are computed on it: matrices per white balance, 12-bit curve with a film shoulder, hue sectors, YCbCr matrix ([`outils/recettes_v1.py`](outils/recettes_v1.py), recipes in [`recettes/v1/`](recettes/v1/), measured renderings in [`recettes/mesures/`](recettes/mesures/)).
5. **The emulator** ([`emulateur/`](emulateur/README.md)) runs the real B firmware on the Mac (startup, kernel, 24 tasks, menus, buttons, screen captures), and the exposure chain of the A. Each patch goes through a battery of scenarios there before any flash.
6. **The patches** ([`outils/pipboy.py`](outils/pipboy.py), [`outils/preglages_v1.py`](outils/preglages_v1.py), [`outils/programmes_a.py`](outils/programmes_a.py)): a 200-byte hook in the loading of the image processing chip replaces matrix, sectors and curve when one of the five presets is chosen (in P, S, A, M); the Pip-Boy menu is made of rewritten texts, palettes, glyphs and menu lists; the programs go through a byte that the B already sends to the A: step 9 diverts the preparation of the copy sent to the A (`liaisonA_preparer`, `0xA9516`) to slip the program into it, in P only, and 230 bytes added to the A stay dormant as long as the B does not ask for them.

## Building V5 from the official firmware

The repository contains no byte of Nikon's firmware: only the replacements, and the sha256 checksum of each original area to verify that one starts from the right file.

1. Download from Nikon (accept their terms):
   - the **A firmware 1.12**: <https://downloadcenter.nikonimglib.com/en/download/fw/6.html> (`F-D40-V112W.exe`);
   - the **B firmware 1.11**: <https://downloadcenter.nikonimglib.com/en/download/fw/119.html> (`d40v111en.exe`).
   These are self-extracting RAR archives: `brew install unar` (or 7-Zip) opens them without executing anything. The script also accepts the already extracted `.bin` files (`AD400112.bin`, `BD400111.bin`).
2. Run:
   ```
   python3 d40/fabriquer_v5.py F-D40-V112W.exe d40v111en.exe
   ```
   It verifies the originals (Nikon's sha256), stores them in `d40/firmware/` (outside git), applies [`patchs/a-programmes-112.json`](patchs/a-programmes-112.json) to the A and [`patchs/v5-programmes.json`](patchs/v5-programmes.json) to the B, and checks the result:

   | File | CRC | sha256 |
   |---|---|---|
   | `d40/build/V5/1-en-premier-processeur-A/AD400112.BIN` | `ee7d` | `45a686a71b65d964390c3d6d1095fd6e9bd5467d87bfa55b34e663b3ac8f9df2` |
   | `d40/build/V5/2-ensuite-processeur-B/BD400111.BIN` | `14b3` | `bfa6eb0b0e528cbc4bed37ff12c884b95029d1e5d85093e0dc43bb58c9efd1ba` |

   Exit code 0 only if both checksums are those of the flashed and tested V5. The same files are in the release `d40-v5`, provided for convenience: this is a modified Nikon firmware, without warranty, whose rights remain Nikon's.

## Flashing

**Risk**: a modified firmware can make the camera unusable. The B can be flashed again as long as the camera starts; for the A, there is no rescue route through the card (study: [`recherche/etude-a/`](recherche/etude-a/)). The A patch was replayed in the emulator (12 checks out of 12, including 120 exposure cases) and flashed on my camera, but the emulator does not prove everything (the two processors never run together in it). To be done only if you accept losing the camera.

1. Check the version: CONFIG (Setup) › Firmware version must display **A 1.12 and B 1.11** (Nikon's latest; otherwise, do the official update first).
2. EN-EL9 battery full. Card formatted in the camera.
3. **First the A**: copy `1-en-premier-processeur-A/AD400112.BIN` alone to the root of the card, Setup › Firmware version › Update › Yes. Do not switch off during the update. The camera must then work **exactly as before** (the code added to the A is not executed with Nikon's B): take a photo in P to verify it.
4. **Then the B**: card formatted again with `2-ensuite-processeur-B/BD400111.BIN` alone, same procedure.
5. Check: the menu is green on black, the PRISE DE VUE tab offers Préréglage and Programme; one photo in P with each preset.

**Going back to Nikon**: first Programme › Standard (a V5 B with a Nikon A would read a minimum shutter speed outside the table), then flash the official files, A then B, with the same procedure.

## Known limits

- The looks apply only in **P, S, A and M**; in Auto mode and in the scene modes, the rendering remains Nikon's. The programs act only in **P**.
- The Pip-Boy menu is written **in French**: in the other languages, the new entries keep Nikon's old labels, and the words of the banner stay in French. The Retouch menu is removed.
- **HP5**: 0.11 EV too bright, because of a gain that Nikon's Black-and-white mode adds; **Hasselblad**: the slightly tinted white of the target is not reproduced, by choice; under mixed light, Nikon's auto white balance may choose a matrix other than the one planned. Can be corrected in a V6.
- **Profondeur** does not open back up to f/8 when the ISO reaches its ceiling: the shutter speed then drops below 1/focal length.
- "Si trop sombre" (if too dark) can be set but does not act yet.
- No grain and no halation: the D40 has nothing for that.

## The folder

| Path | Contents |
|---|---|
| `patch.py` | apply a patch file to the official firmware (original bytes verified, CRC recomputed); `--self-test` |
| `fabriquer_v5.py` | rebuild V5 and check it |
| `patchs/` | all the patches of the project: `v5-programmes.json` (B of V5) and `a-programmes-112.json` (A), then each step alone (`pipboy-1` to `-9`, `preglages-v1`, `v1`, fallback `v1-sans-bandeau`, probes, Classic Chrome and HNCS trials) |
| `outils/` | decode and re-encode the tables (`courbes.py`, `chaines.py`, `menus.py`, `palette.py`, `icones.py`, `liaison_a.py`), simulate the JPEG (`simulateur.py`, `matrices_spectrales.py`), measure the renderings (`rendus.py`, `films_nb.py`, `fuji_lut.py`), write the recipes and the patches (`recettes_v1.py`, `preglages_v1.py`, `pipboy.py`, `programmes_a.py`, `sonde_secteurs.py`) |
| `emulateur/` | the emulator of the two processors and its scenarios (GPL-3.0 license, see [`../LICENCES-TIERS.md`](../LICENCES-TIERS.md)) |
| `desassemblage/` | symbols, tables of the screens and of the A/B link, Ghidra scripts; the pseudo-C is not published, `regenerer.sh` redoes it |
| `recettes/` | measured renderings (`mesures/`) and data of the five looks (`v1/`) |
| `recherche/` | studies: emulation, A processor and recovery, programs, real screen, critical reviews |

Requirements in addition to Python: `unar` or 7-Zip (Nikon packages), `exiftool` (simulator), a JDK 17 or later (emulator), Ghidra, a JDK 25 and the ghidra-fr60 extension (disassembly). The D40 tools look for the official firmware in `d40/firmware/` (stored there by `fabriquer_v5.py`). Those that build patches (`pipboy.py`, `preglages_v1.py`) write the original bytes in clear, on your own machine: do not republish their output as is.
