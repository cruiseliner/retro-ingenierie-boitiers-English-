# Pentax 645D: film looks through settings, over USB

**The 645D's firmware is never modified.** Everything goes through settings that the camera's menus already know how to take (the Custom Image), sent over USB. Firmware 1.33 was only read, outside the camera, to understand what USB accepts.

## What is in the camera (October 2026, verified through the EXIF)

| Where (menu name, fixed) | Recipe | Menu settings |
|---|---|---|
| Natural (active mode) | **Classic Chrome** | hue −2, the rest at 0 |
| Bright | **Portra 400** (expose −⅓ to −½ EV) | everything at 0 |
| Monochrome | **Tri-X 400** | filter none, toning 0, contrast +3, sharpness +2 |
| USER dial | **HP5 Plus** | Monochrome, cyan filter, toning 0, contrast +4, sharpness +2 |
| Portrait, Landscape, Vibrant, Muted, Reversal Film | unchanged | |

USB values and measured differences: [`recettes/recettes-645d.json`](recettes/recettes-645d.json). The names of the modes cannot be changed (they are in the firmware). The recipes survive switching off with the power switch, **not removing the battery**: they then have to be loaded again.

The rendering, on the same scene on a tripod: [`../README.md`](../README.md#what-it-does), section "What it does".

## What was learned

Details and level of proof of each fact: [`recherche/645d-usb-et-reglages.md`](recherche/645d-usb-et-reglages.md) (measured on the camera) and [`recherche/645d-firmware-usb.md`](recherche/645d-firmware-usb.md) (reading of the firmware).

- **The 645D can be controlled over USB after a manufacturer handshake**: `0x9001 SetPentaxVendorMode (0x0D, 0x12E08, 1)`. After that the whole Custom Image can be written (mode, saturation, hue, contrast, sharpness; in Monochrome, filter and toning), each mode keeps its values, and the shutter can be released (`0x9011 (0, 2, 0)`). No known software did this (neither pkTriggerCord nor libgphoto2 knows the 645D).
- **A shot released over USB is not written to the card**: it exists only in the camera's memory and has to be fetched before closing the session.
- **Pitfall**: the first write that follows a shot, in the same session, freezes the camera's USB (battery to be removed). A new session per shot avoids it (`645d_seance.swift` does this).
- **The PEF embeds a full-size JPEG** rendered with the Custom Image: each shot is a RAW ↔ rendering pair, so the measurement needs neither RAW+ nor a color chart.
- **Black and white**: the fault of the original Monochrome is its curve, which is too flat (gray shadows, dull highlights). Contrast +3 to +4 reduces the difference from Tri-X and HP5 by half or more. The 9 filters are measured (R/G/B weights): none for Tri-X, cyan for HP5; what is missing is a "light blue" that the camera does not have.
- **Color**: Classic Chrome at ΔE 1.9 (Natural, hue −2), Portra at 2.3 (Bright at 0), on a scene with little color (skin, sky, foliage not verified).
- **The USER preset keeps its own Custom Image**: it is the 2nd Monochrome slot (HP5). It is saved in menu A4, not over USB.
- **Out of reach of PTP**: white balance and Kelvin, High/Low Key, highlight and shadow contrast, exposure. White balance would go through MSC mode (Pentax SCSI commands): capturing the camera works as root, but macOS then refuses to open its storage interface (`0xe00002e2`); the libusb route remains, not tried.

## Loading or undoing the recipes

Camera on, menu R2 "USB Connection" = PTP, connected, Photos and Image Capture closed. From the root of the repository, with a working folder `$T` (the plan writes its shots there):

```bash
swiftc -O 645d/outils/645d_seance.swift -o "$T/645d_seance"
cp -R 645d/recettes/charger "$T/" && "$T/645d_seance" "$T/charger" --sauver && "$T/645d_seance" "$T/charger"
```

- `charger/`: Portra, Classic Chrome, Tri-X, then Natural active (4 check shots).
- HP5 on USER: `hp5-pour-user/` (Monochrome HP5 active), **A4 › Save USER mode** in the menu, then `retour-trix/`.
- Undo: `645d_seance <folder> --remettre` puts back the state saved by `--sauver`.
- Then switch off with the power switch.

## Folders

| Folder | Contents |
|---|---|
| [`outils/`](outils/) | `645d_ptp.swift` (read-only probe), `645d_etat.swift` (reading and tracking of the state), `645d_seance.swift` (save, shot plan, put back, fetch), `645d_mesure.py` (filter weights, curves, comparison with the films), `645d_vues_demo.py` (demonstration shots taken from the PEFs), `645d_scsi.swift` + `645d_scsi.sh` (Pentax SCSI client in MSC, read only, blocked by macOS) |
| [`recettes/`](recettes/) | the recipes and the plans that load them |
| [`desassemblage/`](desassemblage/README.md) | tools for reading the firmware (deobfuscation, Ghidra FR60, FR interpreter) |
| [`recherche/`](recherche/) | the two reports |
| [`sondes/usb/`](sondes/usb/) | raw USB readings of the camera, sessions and MSC trials (serial number erased); results `nb-mesure-2.json`, `couleur-mesure-2.json` |

Tools shared with the D750: [`../d750/outils/raw_lineaire.swift`](../d750/outils/raw_lineaire.swift) (RAW → linear RGB), film targets in [`../d750/recherche/donnees-films/`](../d750/recherche/donnees-films/) and [`../d750/outils/d750_cibles.py`](../d750/outils/d750_cibles.py).

## Leads

- A Tri-X shot at contrast +3: +3 is loaded, only +2 and +4 are measured.
- A colorful scene (library, face) to validate Portra and Classic Chrome on skin, sky and foliage.
- Measure High/Low Key and the highlight and shadow contrast (in the menu) to get closer to the films.
- MSC: try the libusb route (IOKit's USB API, re-enumeration with capture) to read then set the white balance.
- `MODSET.487` export (`DSP_USR_DAT_READ`, read only): the camera writes its settings to the card without changing anything.
