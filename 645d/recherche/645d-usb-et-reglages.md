# Pentax 645D: what USB really allows, measured on the camera (October 2026)

Thomas's rule: **no modification of the 645D's firmware, ever**. Everything that follows is **settings**: values that the camera's menus already know how to take, sent over USB, read back, then put back. The firmware was neither written nor executed outside the camera.

Key: **verified** = observed on Thomas's camera (firmware 1.33), with the log cited; **hypothesis** = deduction, to be confirmed. The static analysis that prepared the session: [`645d-firmware-usb.md`](645d-firmware-usb.md) (addresses of the code). Method taken from the D750: [`d750-picture-control-usb.md`](../../d750/recherche/d750-picture-control-usb.md).

## 0. In short

- **Manufacturer mode opens** (`0x9001 SetPentaxVendorMode (0x0D, 0x12E08, 1)` → `0x2001`) and the camera goes from 23 to 26 operations. Verified.
- **All of the useful Custom Image can be set over USB**: the mode (8), and for each mode saturation, hue, contrast, sharpness, fine sharpness, and in Monochrome **the filter** (`D024`, 9 filters including Blue and Cyan) and the toning (`D025`, strong hypothesis). Each mode keeps its own values. Verified for the mode and the filter, through the EXIF of the shot taken right after.
- **The shutter can be released over USB** (`0x9011 (0, 2, 0)`) and the files can be fetched (`GetObject`). The PEF's EXIF records the whole Custom Image (including High/Low Key, highlights and shadows, filter and toning): the USB ↔ menu correspondence therefore builds itself, shot by shot. Verified.
- **Out of reach of PTP**: white balance and Kelvin (read only), High/Low Key, separate highlight / shadow contrast, file format, exposure. Verified (firmware and probe). White balance would go through MSC mode: capturing the camera works as root, but macOS then refuses to open its storage interface (§6); the libusb route remains to be tried.
- **B&W**: the camera's Monochrome is too flat (gray shadows, dull highlights); contrast +3 to +4 brings it closer to Tri-X and HP5 by half or more. Filters measured: none for Tri-X, Cyan for HP5 (§8). Verified.
- **Pitfall**: the first write that follows a shot, in the same PTP session, freezes the camera's USB (battery to be removed, twice). A new session per shot avoids it (verified on 23 shots, §5).

## 1. The camera on the bus

| Fact | Status |
|---|---|
| USB: vendor `0x25FB` PENTAX, product **`0xF1`** "645D" in PTP (class 6, subclass 1, protocol 1), `bcdDevice` `0x0133` = firmware version 1.33, USB 2.0 | verified (`ioreg`) |
| Ordinary PTP: 23 operations (including `9001`, `9801` to `9805` MTP), 4 events (`4002` to `4005`), **5 properties** (`5001` battery, `5011` date, `D303`, `D406`, `D407`), extension `0x6` "microsoft.com/DeviceServices: 1.0; " | verified (`sondes/usb/2026-10.30/`), consistent with the analysis |
| 4 storage identifiers announced (`0x00010001` to `0x00040001`) for two card slots; shots taken with the shutter button are written to both cards (Thomas's setting) | two identical cards: verified (read in the card reader); role of the two extra identifiers: hypothesis |
| The camera's clock is one hour ahead (still on summer time): `5011` = Paris time | verified (`5011`, `DateTimeOriginal` of the PEF) |

## 2. Manufacturer mode

| Fact | Status |
|---|---|
| `0x9001 (0x0D, 0x12E08, 1)` returns `0x2001`; `(…, 0)` closes it (`0x2001`) | verified |
| In manufacturer mode: 26 operations, **`9003`, `9004`, `900F`, `9011`, `9012` added, `100B` DeleteObject and `100F` FormatStore removed**; extension announced `0x0D` "pentax.jp: 1.0; " | verified (`deviceinfo-constructeur.bin`) |
| **Contrary to the static analysis, `DeviceInfo` still announces 5 properties**, but `GetDevicePropDesc` answers for the 52 codes of the firmware's list | verified (`sondes/usb/2026-10.31/`) |
| **Complete sweep** of `0x5000` to `0x50FF` and `0xD000` to `0xD2FF` in manufacturer mode: no property apart from these 52 | verified (`sondes/usb/2026-10.32/proprietes.tsv`) |
| `0x900F` (GetAllConditions) returns 110 words: the number 109, then the array `D003` to within two words (`D003[8]` and `D003[32]`) | verified |

### 2.1 Properties read (decoded descriptor, Thomas's starting values)

| Code | Role | Type, access | Allowed values | Value read | Status of the role |
|---|---|---|---|---|---|
| `5004` | JPEG quality | UINT8, RW | 0, 1, 2 | 2 | verified (PTP) |
| `5014` | contrast of the current mode | UINT8, RW | 0 to 8 (4 = 0) | 4 | verified (PTP + EXIF) |
| `5015` | sharpness of the current mode | UINT8, RW | 0 to 8 | 4 | verified (PTP + EXIF) |
| `D013` | drive mode | UINT32, RW | 0 to 7 | 0 | hypothesis (pkTriggerCord) |
| **`D020`** | **Custom Image mode** | UINT8, RW | 0 to 7 | 0 (Natural) | verified: 0 = Natural, 5 = Monochrome (EXIF `ImageTone`); 1 to 4, 6, 7: to be read |
| `D021` | saturation (parameter 1) | UINT8, RW | 0 to 8 | 4 | verified (PTP); in Monochrome holds the filter |
| `D022` | hue (parameter 2) | UINT8, RW | 0 to 8 | 4 | verified (PTP) |
| `D023` | unknown | UINT8, RW announced | 0 to 8, default 4 | 0 | write always refused according to the firmware |
| **`D024`** | **Monochrome filter** | UINT8, RW | 0 to 8 | 0 in Monochrome | **verified**: `D024 = 6` gives `MonochromeFilterEffect : Blue` (order of the manual: none, green, yellow, orange, red, magenta, blue, cyan, infrared) |
| `D025` | Monochrome toning | UINT8, RW | 0 to 8 | 4 | strong hypothesis (twin of `D022`) |
| `D026` | fine sharpness | UINT8, RW | 0, 1 | 0 | strong hypothesis |
| `D027` | unknown (boolean parameter) | UINT8, RW | 0, 1 | 0 | to be read |
| `D028` | unknown | UINT8, RW announced | 0, 1 | 0 | write always refused according to the firmware |
| `D029` | color space | UINT32, RW | 0, 1 | 0 (sRGB) | verified (EXIF `ColorSpace : sRGB`) |
| `D032` | file prefix | STR, RW | | "THAM" (default "IMGP") | verified (name `THAM3246.PEF`) |
| `501E`, `501F` | artist, copyright | STR, RW | | "Thomas Hammoudi" | verified |
| `D001` | identity | AUINT32, R | | `0x12E08`, 487, … | verified |
| `D002` to `D005` | state arrays ([00 08] in full for `D003`, 109 words) | AUINT32, R | | | verified (content); meaning of the words: in progress |
| `5005`, `5007`, `500A` to `5013`, `501C` | white balance, aperture, focus, metering, flash, shutter speed, program, ISO, compensation… | **read only** | lists announced (white balance: 17 values, `0x0002`, `0x0006`, `0x0007`, `0x8001` to `0x800E`) | **the camera returns the property's code instead of its value** (`5005` → 20485); descriptor without a default or current value, followed by leftovers of a buffer | verified; firmware defect, without consequence |
| `D006`, `D011`, `D012`, `D014` to `D017`, `D01A`, `D01B`, `D01F`, `D030`, `D031` | empty shells | type 0, empty value | | | verified |

### 2.2 The 8 modes and their starting settings (read over USB)

Read by `645d_seance.swift --sauver`: the mode was changed 7 times over USB, then put back to Natural. **Each mode keeps its own values**, verified. Backup: [`sondes/usb/seance-2026-10/avant-reglages.json`](../sondes/usb/seance-2026-10/avant-reglages.json). Raw values (4 = 0).

| Mode (USB code) | saturation / filter | hue / toning | contrast | sharpness |
|---|---|---|---|---|
| 0 Natural | 4 | 4 | 4 | 4 |
| 1 Bright | 4 | 4 | 5 | 5 |
| 2 Portrait | 4 | 4 | 4 | 4 |
| 3 Landscape | 4 | 4 | 5 | 5 |
| 4 Vibrant | 4 | 4 | 4 | 4 |
| 5 Monochrome | 0 (no filter) | 4 | 4 | 6 (+2) |
| 6 Muted | 4 | 4 | 1 (−3) | 2 (−2) |
| 7 Reversal Film | 4 | 4 | 4 | 4 |

Names of modes 1 to 4, 6, 7: those of pkTriggerCord, to be confirmed through the EXIF (§4).

## 3. Releasing the shutter and fetching

| Fact | Status |
|---|---|
| `0x9011 (p1, p2, p3)`: p1 = 0 single shot, 1 burst, 2 bulb (internal commands `[10 0C]` and `[10 0D]`); p2 = press passed to `[10 05]` (2 = full, 1 = half-press according to pkTriggerCord); p3 ≤ 1, not used in the handler | code: verified (`0x10821140`). Ghidra displayed `FP+4` for the argument of `[10 05]`: its FR60 module wrongly extends `ADDN2 #i4` (bytes `a1 4c` = −12, hence `FP−12` = p2) |
| `0x9011 (0, 2, 0)` releases the shutter; the PEF appears in `GetObjectHandles` and is fetched with `GetObject` (44 to 53 MB) | verified |
| **A shot released over USB is not written to the card**: the camera keeps it in memory under a provisional name, serves it through `GetObject`, then forgets it at the end of the session. The 23 shots of the session, not fetched at the time, are absent from both cards, whose counter stops at `THAM3248`; the trial shot `THAM3246` and the shot `THAM3246` taken with the shutter button carry the same number | verified (cards read in the card reader, session log) |
| The camera was in PEF only (`Quality : RAW`): the PEF's JPEG preview is only 640 × 480. The format (RAW+ = PEF + JPEG) cannot be set over USB | verified (EXIF; absence from the PTP dispatcher) |
| **The PEF's Pentax EXIF records the whole Custom Image**: `ImageTone`, `Saturation`, `Hue`, `Contrast`, `Sharpness`, `FineSharpness`, `HighLowKeyAdj`, `ContrastHighlight`, `ContrastShadow`, `ContrastHighlightShadowAdj`, `MonochromeFilterEffect`, `MonochromeToning` | verified (`exiftool` 13.55) |

## 4. USB ↔ menu correspondence (through the EXIF)

| Written over USB | EXIF of the shot | Status |
|---|---|---|
| `D020 = 5`, `D024 = 6` | `ImageTone : Monochrome`, `MonochromeFilterEffect : Blue`, `MonochromeToning : 0`, `Sharpness : Hard` (Thomas's +2) | verified (shot 1, `01-mono-d024-6-THAM3247.PEF`) |
| the rest of the plan (toning, fine sharpness, `D027`, Natural, modes 1 to 7) | | to be done: session interrupted (§5) |

## 5. The pitfall: writing right after a shot

| Fact | Status |
|---|---|
| **In one and the same PTP session, the first `SetDevicePropValue` that follows a shutter release `0x9011` gets no answer**, and nothing answers any more afterwards (the reads before it pass): the camera had to be switched off, battery removed. Twice: (`D021` after shot 1) (`D024` after shot 1, despite a 2 s pause and a successful read) | verified (session logs) |
| **Workaround**: after each shot, close manufacturer mode and the PTP session, open a new one, wait until the array `D003` stops moving (reads), then write. No blocked write during the measurement session (shots 2 to 24) | verified (measurement session) |
| Exact cause: not found. The handler of `0x9011` goes through `[00 09]` (2) and the commands of group `0x10`; group `0x18` (writes) waits for a state condition (`0x10659670`); `0x9012` (end of capture, `[10 0C]` 0 and `[10 0D]` 0) was not tried | hypothesis |
| **Removing the battery erases everything that has changed since the last normal switch-off**: the USB mode went back from PTP to MSC, and the two writes (Monochrome mode, Blue filter) had disappeared at restart. A setting is kept only when switching off with the power switch | verified (readings before and after) |
| While the camera was in MSC, Image Capture showed "645D" and "645D 1": these are the two cards mounted as disks, not ghost connections. The tools now ignore mass storage devices | verified (`transportType` = `ICTransportTypeMassStorage`) |

Rules adopted: a new session per shot; Monochrome filter written through `D024` (`D021` is the same slot); the tool stops dead at the first command without an answer; the camera's auto power off at its longest during a session; if a restart is needed, first the power switch.

## 6. MSC mode

| Fact | Status |
|---|---|
| The R2 menu "USB Connection" offers MSC or PTP; PTP sets neither white balance nor Kelvin, which the firmware accepts through the Pentax SCSI commands `[18 10]`, `[18 11]`, `[18 24]` in MSC | verified (manual, firmware analysis) |
| macOS: the mass storage driver keeps the interface for itself; the only way without an extension or third-party software is to **capture the device** with the `IOUSBHost` framework (supplied with macOS) and to speak Bulk-Only (CBW/CSW) oneself. Apple's header says so: "If the caller has root privelages the entitlement and authorization is not needed"; the capture unmounts the card and cuts off the other drivers, which come back at the end | verified (`IOUSBHostDefinitions.h` of the macOS SDK) |
| This would therefore take: a Swift client of about 200 lines (capture, CBW with opcode `0xF0` and the subcommands `0x24`, `0x4F`, `0x26`, `0x49` of pkTriggerCord), **run with `sudo` by Thomas** (password typed by Thomas), camera in MSC. Nothing to install. libusb (Homebrew) would do the same thing, but it is an installation | verified (header); acceptance of the commands by the 645D: to be tested |
| In MSC (product **`0xF0`**, interface class 8, subclass 6 SCSI, protocol `0x50` Bulk-Only), the camera presents **two logical units** (LUN 0 and 1 = the two slots), SCSI identity "PENTAX / DSC_645D / 1.33", type 0; macOS mounts both cards (`/Volumes/645D`, `/Volumes/645D 1`) | verified (`ioreg`, `diskutil`) |
| `0xF0` = MSC and `0xF1` = PTP: the two identifiers in the firmware's header | verified |
| **October trial** (`645d_scsi.swift` run as root through the macOS authorization window, `645d_scsi.sh`): unmounting both cards and **capturing the device succeeded**; macOS then **refuses to open the storage interface**: `IOServiceOpen` returns `0xe00002e2` (kIOReturnNotPermitted), even as root, even once the storage driver is gone (0 clients), for 10 s. The 2nd route (reconfiguration without a driver) could not be judged: the tool got stuck on its own reading of the registry (fixed since). No command reached the camera | verified (log `sondes/usb/scsi-essais-2026-10.txt`) |
| IOUSBHost crashes (NSException "attempt to insert nil object") instead of returning the error when opening is refused, as root: the tool therefore does the opening itself before calling the framework | verified (disassembly of `-[IOUSBHostObject openWithOptions:error:]`, 3 crashes) |
| Route left without installing anything: that of libusb, IOKit's older USB API (`USBDeviceReEnumerate` with `kUSBReEnumerateCaptureDeviceMask` as root, then `USBInterfaceOpen`); or libusb itself (Homebrew, installation to be requested) | hypothesis (libusb detaches drivers this way as root on macOS); not tried |
| The USB mode cannot be changed from the computer: it is chosen on connection according to the R2 menu | verified (no PTP or SCSI command seen for it in the firmware); in use |

## 7. Export of the settings (`MODSET.487` → `KB487.USR`)

Not done: waiting for Thomas's explicit agreement, after an explanation (see [`645d-firmware-usb.md`](645d-firmware-usb.md) §6 and §8, lead 2).

## 8. Custom presets: what is feasible

### 8.1 Measurement of the Monochrome (session 2, October)

30 shots over USB, tripod, crankset, 1/4 s, f/4, ISO 200, auto white balance; only one thing changes from one shot to the next. Each gray of the JPEG embedded in the PEF (7264 × 5440, Custom Image rendering) is compared with the linear RGB of the same place taken from the RAW (`raw_lineaire`), by uniform 8 px blocks common to all the Monochrome shots (1,224 blocks); fit gray = T(w · RGB), T any increasing function (`645d_mesure.py nb`, results `sondes/usb/seance-2026-10/nb-mesure-2.json`).

| `D024` (filter) | R / G / B weights (linear sRGB) | Status |
|---|---|---|
| 0 none | 0.255 / 0.519 / 0.226 | verified (measurement) |
| 1 green | 0.139 / 0.670 / 0.191 | verified |
| 2 yellow | 0.293 / 0.514 / 0.193 | verified |
| 3 orange | 0.596 / 0.236 / 0.167 | verified |
| 4 red | 0.694 / 0.113 / 0.192 | verified |
| 5 magenta | 0.491 / 0.206 / 0.303 | verified |
| 6 blue | −0.081 / 0.151 / 0.930 | verified |
| 7 cyan | −0.043 / 0.391 / 0.652 | verified |
| 8 infrared (simulated) | 0.651 / 0.926 / −0.577 | verified |

- Contrast, toning, `D026` and `D027` do not change the weights (difference ≤ 0.002). Verified.
- **Toning** `D025`: 2 = cool (R − B = −40 levels), 6 = warm (+57); 4 = neutral. Verified (measurement).
- `D026` and `D027` at 1: no effect on the tones of the blocks. Verified; effect on fine detail not measured.

### 8.2 The camera's B&W compared with Tri-X and HP5

The main fault is the **curve**, not the filter. At contrast 0 (starting setting), camera gray / film gray per EV around middle gray: −2 EV 42/37, −1 EV 79/67, 0 EV 121/120, +1 EV 173/180, +2 EV 213/223 (Tri-X target, `donnees-films/hp5-trix-cibles.json`): gray shadows, dull highlights. Mean difference, in levels out of 255:

| Contrast | −4 | −2 | 0 (start) | +2 | +4 |
|---|---|---|---|---|---|
| Tri-X | 14.5 | 10.1 | 6.7 | 4.6 | **4.2** |
| HP5 | 17.6 | 13.1 | 9.8 | 6.4 | **3.3** |

Color (filter alone, RMS difference in EV over the 18 colored patches of a ColorChecker): **Tri-X** none 0.44, green 0.48, yellow 0.51; **HP5** cyan 0.52, green 0.71, none 0.72. No filter comes closer: a light blue filter would be needed (the films see more blue than the camera without a filter, less than with the Cyan filter). Verified (calculation on the measured weights); the sky will remain darker than with Tri-X.

### 8.3 Color compared with the D750's targets (without a new shot)

Same 30 shots: modes 0 to 7 (except 5) **with all parameters at 0** (saturation, hue, contrast, sharpness), and Natural with saturation −4, −2, +2, +4 and hue −2, +2. Each rendering is compared with the targets built for the D750 (`d750/outils/d750_cibles.py`, same blocks, free exposure from −1.5 to +1.5 EV; median ΔE2000; `sondes/usb/seance-2026-10/couleur-mesure-2.json`).

| Target | Best 645D rendering | median ΔE (p90) |
|---|---|---|
| Classic Chrome | Natural, hue −2 | **1.9** (3.9) |
| Portra (the preset as Thomas sets it) | Bright, everything at 0, −0.2 EV | 2.3 (4.9) |
| Portra spirit (preset pulled toward Thomas's scans) | Natural saturation +2, −0.5 EV; Bright with everything at 0: 3.2 | 3.1 (4.7) |
| Positive | Natural saturation +4 | 3.5 (5.5) |
| Classic Neg | Natural, hue −2 | 3.2 (7.9) |

Limit: the crankset has few vivid colors (median chroma 5); the ranking is mostly about tonality and the hue of the grays. Skin, sky, foliage: not verified (a shot of the library or of a face would tell). Hypothesis for the saturated colors.

### 8.4 Recipes loaded in the camera (October)

| Where (menu name, fixed) | Recipe | USB values | Status |
|---|---|---|---|
| Natural (active mode) | **Classic Chrome** | `D022` 2 (hue −2), the rest at 0 | verified (EXIF, shots `THAM3303`, `THAM3311`) |
| Bright | **Portra** (expose −⅓ to −½ EV) | everything at 0 (contrast and sharpness were at +1) | verified (EXIF `THAM3302`) |
| Monochrome | **Tri-X** | `D024` 0, `D025` 4, contrast +3 (`5014` 7), sharpness +2 | verified (EXIF `THAM3304`, `THAM3307`, `THAM3310`); contrast +3 itself not measured (between +2 and +4) |
| **USER** dial | **HP5** | Monochrome, `D024` 7 (Cyan), contrast +4 (`5014` 8), sharpness +2 | verified: shot taken with the dial on USER (`THAM3309`) in Monochrome Cyan, and outside USER the Monochrome stays Tri-X |
| Portrait, Landscape, Vibrant, Muted, Reversal Film | unchanged | | no plan writes there (logs); values of §2.2 |

- **The names cannot be changed**: they are in the firmware, no USB property carries one (the only string that can be set is the file prefix, `D032`). Verified (52 codes read, §2).
- **The USER preset keeps its own Custom Image** (mode and parameters): it is a 2nd Monochrome slot. Verified. It is saved in the menu (A4), not over USB.
- **Grain**: no setting in Custom Image. More modeling: highlight / shadow contrast and High/Low Key, in the menu only (§0), to be measured the same way.
- **Loading**: over PTP, `645d_seance.swift` (JSON plan, one check shot per recipe); plans in `sondes/usb/seance-2026-10/plan-recettes-*.json`. Back to the October state: `--remettre` (verified twice). The recipes remain after switching off with the power switch, not after removing the battery (§5).

## 9. Map of the functions

What each route allows on the 645D (firmware 1.33). Verified on the camera unless noted; "menu only" = neither PTP nor SCSI reaches it.

```mermaid
mindmap
  root((645D over USB<br/>and through the card))
    Ordinary PTP
      Images: list, transfer, thumbnails
      Delete, format
      Battery, date
    PTP manufacturer mode 0x9001
      Custom Image, per mode
        Mode: 8 renderings
        Saturation, hue
        Contrast, sharpness
        Fine sharpness D026 strong hypothesis
        B&W filter D024: 9 filters
        B&W toning D025 strong hypothesis
      Files
        JPEG quality, color space
        Prefix, artist, copyright, date
      Shooting
        Shutter release 0x9011
        Shot in memory, not on the card
        Complete state D003 and 0x900F
      Read only
        White balance, ISO
        Shutter speed, aperture, focal length
        Focus, metering
    MSC mass storage
      Two cards seen as disks
      Pentax SCSI commands: capture as root OK, interface refused by macOS
        White balance: 17 modes
        Fine adjustment per mode
        Three Kelvin 2,500 to 10,000 K
    Card, service mode, not used
      MODSET.487 export KB487.USR
      Import: all the settings, refused without agreement
    Menu only
      High/Low Key
      Highlights and shadows
      Format PEF, DNG, JPEG
      Exposure and USB mode
      USER preset
```

## Tools and logs

- [`../outils/645d_ptp.swift`](../outils/645d_ptp.swift): read-only probe (`--constructeur`, `--balayage`), descriptors decoded in `proprietes.tsv`.
- [`../outils/645d_etat.swift`](../outils/645d_etat.swift): reading of the state compared with the previous one, or continuous tracking while Thomas makes settings in the menu (read only).
- [`../outils/645d_seance.swift`](../outils/645d_seance.swift): `--sauver`, `--essai`, shot plan, `--remettre`, `--rapatrier`.
- [`../outils/645d_mesure.py`](../outils/645d_mesure.py): `extraire` (blocks of the embedded JPEG ↔ linear RAW), `nb` (filter weights, curves, comparison with Tri-X / HP5).
- [`../outils/645d_scsi.swift`](../outils/645d_scsi.swift) and [`../outils/645d_scsi.sh`](../outils/645d_scsi.sh): Pentax SCSI client in MSC (read only), run as root through the macOS authorization window; blocked when opening the interface (§6).
- Recipes and loading plans: [`../recettes/`](../recettes/recettes-645d.json); instructions: [`../README.md`](../README.md).
- Logs: [`../sondes/usb/`](../sondes/usb/).
