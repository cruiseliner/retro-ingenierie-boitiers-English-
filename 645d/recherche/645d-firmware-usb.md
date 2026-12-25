# Pentax 645D: what USB and the card make it possible to set (firmware 1.33, static reading)

October 2026. Thomas's rule: **no modification of the 645D's firmware, ever**. Everything that follows is **settings**: sending to the camera, over USB or through a file on the card, values that its menus already know how to take. The firmware was only read (downloaded, decoded, disassembled outside the camera), never executed or sent back.

Key: **verified** = read in the bytes or the code of the firmware (address given, base `0x10000000`), or in a source cited with a link; **hypothesis** = deduction, to be confirmed on the camera before acting. Related reports: `carte/645d.md` (menus, manual, scrambling), [`d750-picture-control-usb.md`](../../d750/recherche/d750-picture-control-usb.md) (same approach on the D750), `carte-des-possibles.md`.

> **Verified on the camera in October 2026**: [`645d-usb-et-reglages.md`](645d-usb-et-reglages.md). One correction: `DeviceInfo` still announces only 5 properties in manufacturer mode, but the 52 codes answer when they are queried one by one. The rest of §0 on the PTP side is confirmed; the SCSI side could not be tried (macOS refuses the storage interface).

## 0. In short

- **The 645D can be controlled over USB, but only after a manufacturer handshake.** In ordinary PTP, it announces only 5 properties (battery, date, three MTP properties) and refuses to write anything else. After the operation **0x9001 SetPentaxVendorMode (0x0D, 0x12E08, 1)**, it announces 52 properties and accepts writing the Custom Image. Verified (code `0x106c5fa0`, `0x106d29ee`, `0x108209f0`).
- **Can be set over PTP (manufacturer mode)**: the Custom Image mode (8 modes), its saturation, its hue, its contrast, its sharpness, the fine sharpness toggle, the color space, the JPEG quality, the drive mode, the artist, the copyright. Verified (code). **Not** the white balance, nor High/Low Key, nor Contrast Highlight/Shadow. Verified (absence from the dispatcher `0x106d29ee`).
- **Can be set through the Pentax SCSI commands (MSC mode, pkTriggerCord's protocol)**: all of the above, plus **the white balance (17 modes), its fine adjustment per mode, and three Kelvin temperatures from 2,500 to 10,000 K**. Verified (code `0x10615238`, subcommands `[18 10]`, `[18 11]`, `[18 24]`). No software does it today for the 645D.
- **Through a file on the card**: `MODSET.487` (service mode) can export (`DSP_USR_DAT_READ`) and re-import (`DSP_USR_DAT_WRITE`) an 8 KB block of user settings, `KB487.USR`. The export is without risk for the camera; the import is the only route that would reach **all** the parameters (Key, highlights and shadows, Monochrome filter and toning), but it goes through service mode, with no checksum seen. Verified (code `0x1066b6f4`, `0x1066b7b2`); exact content of the block: hypothesis.
- **The three leads** (details §8): 1) PTP manufacturer mode, with the Swift tool already written, extended by one operation; 2) export of `KB487.USR` to map the bytes, then import if Thomas accepts it; 3) SCSI client for the white balance and the Kelvin.

## 1. Source and method

| Fact | Status |
|---|---|
| Most recent official firmware: **1.33**, `645v133.zip` (sha256 `6529bf7121556bc89c4b6e1c0f893b131d1ae52e89ff579aece0fefe57bfc886`), contains `fwdc207b.bin` of 17,301,504 bytes (sha256 `faa8f38aa9dd8908a07a0e91bcfe2deca86f68c1d2b97044c72fc1c19c063d8e`) | verified ([Ricoh page](https://www.ricoh-imaging.co.jp/english/support/digital/645d_s.html), [archive](https://www.ricoh-imaging.co.jp/english/support/digital/firmware/645v133.zip)) |
| Decoding: XOR of `pfwtool`, big-endian, section 1 from `0x100` to `0x1000000`, section 2 from `0x1000080` on (start of block `0x80`). Result sha256 `08e07c0e6d0767c28839a079ab6eff89b59cb27828e63ed15e4f00c227003647`; sum of the 32-bit words zero over the file and over section 2 | verified (script `pfw_deobf.py` taken from the report `carte/645d.md`) |
| Fujitsu FR core, big-endian, image loaded at `0x10000000`, code from `0x100e8000` to `0x10970000`; initialized data of the file (`0x4fa4` to `0x14000`) copied to RAM from `0x80000000` on (RAM address = file offset + `0x7fffb05c`) | verified (consistent disassembly, PTP tables found through these addresses, §3) |
| Header in clear: `0x10` = 487 (model code of the files `KB487…`, `MODSET.487`), `0x14` = **`0x00012E08`** (model identifier, same family as those of pkTriggerCord: 645Z = `0x13010`); `0x74`: `25FB 00F0 00F1` (Pentax USB vendor `0x25FB`, two probable PIDs, MSC and PTP); strings `PENTAX`, `645D`, `DSC_645D` | verified (bytes); role of the two PIDs: hypothesis |
| Tools: Python run with `-I`, Ghidra 12.2 with the FR60 module (without automatic analysis, decompilation function by function), a small FR interpreter written for the occasion (`frmini.py`) to compute type, access and range of the PTP properties | verified |
| No tool installed; none was missing. No complete FR emulator: only leaf functions were executed | verified |

Scripts and decompilations: [`../desassemblage/`](../desassemblage/README.md) (brought here in October). The decoded firmware and the Ghidra project can be redone from the official file, kept in `../firmware/645v133.zip` (working folder `2026-10-645d-firmware` emptied in November 2026).

## 2. Architecture: a single internal mechanism, three ways in

| Fact | Status |
|---|---|
| The firmware executes **numbered internal commands (group, number)**, exactly those of the SCSI protocol documented by pkTriggerCord (`[18 1B]` = Image Tone, `[18 20]` = saturation…). The function `0x108204b2(ctx, group, number, nb_args, args, …)` launches them; it returns a non-zero value on success | verified (code; [pkTriggerCord protocol](https://github.com/asalamon74/pktriggercord/blob/master/pentax_scsi_protocol.md)) |
| **Way in 1, ordinary PTP**: standard operations (reading the images). Properties announced: `5001`, `5011`, `D406`, `D407`, `D303`. `GetDevicePropDesc` answers only for these five; `SetDevicePropValue` accepts only `D406`, everything else returns `0x200F` (access denied) | verified (code `0x106c5fa0`, `0x106d29ee`; lists `0xa7b8`, `0xa822`) |
| **Way in 2, PTP manufacturer mode**: opened by `0x9001`. The properties `5004`, `5014`, `5015`, `D013`, `D020` to `D029`, `D032` become readable and writable; each write is translated into an internal command of group `0x18` (table §4) | verified (code `0x106d29ee` and its callees `0x106d2c58` to `0x106d3372`) |
| **Way in 3, Pentax SCSI in MSC mode** (opcode `0xF0`, subcommands `0x24` sending a command, `0x4F` arguments, `0x26` status, `0x49` reading the result, like pkTriggerCord): the handler of group `0x18` (`0x10615238`) executes 33 numbers, including those of the white balance that PTP does not expose | handler and numbers: verified (code); USB MSC path to this handler: strong hypothesis (same numbering, signatures `USBC`/`USBS` present), to be confirmed on the camera |
| Group `0x18` refuses everything (`0x84`) if a state condition is not met (`0x10659670(…, 2)` must return 2 or 3); exact meaning unknown (PC mode active? connection screen?) | condition: verified (code); meaning: hypothesis |
| Groups `0x20`/`0x21` (pkTriggerCord's "Write Setting" / "Read Setting", custom function settings by offset) **do not exist** on the 645D: group `0x20` accepts only number 0, group `0x21` numbers 1 to 4, and they go off to the other processor | verified (code `0x10605dfa`, `0x1060bac0`, `0x1060baca`) |
| No PTP operation relays an internal command chosen by the computer: each of the six manufacturer operations calls fixed commands | verified (code of the six handlers, §3) |

## 3. Expected PTP operations

`GetDeviceInfo` returns a different list depending on the mode (`0x106d0c6a` chooses the list according to the manufacturer mode flag, byte `+0x308` of the PTP context). Verified (code and lists `0xa7b8`, `0xa7e6`).

| Code | Name | Ordinary mode | Manufacturer mode | What the 645D does | Status |
|---|---|---|---|---|---|
| `1001` to `100D`, `1014` to `1016`, `101B` | GetDeviceInfo, OpenSession, CloseSession, GetStorageIDs, GetStorageInfo, GetNumObjects, GetObjectHandles, GetObjectInfo, GetObject, GetThumb, SendObjectInfo, SendObject, GetDevicePropDesc, GetDevicePropValue, SetDevicePropValue, GetPartialObject | yes | yes | standard | verified (lists) |
| `100B` DeleteObject, `100F` FormatStore | | yes | **no** | removed in manufacturer mode | verified (lists) |
| `9801`, `9802`, `9803`, `9805` | MTP: GetObjectPropsSupported, GetObjectPropDesc, GetObjectPropValue, GetObjectPropList | yes | yes | object properties `DC01`… | verified (lists, `0x106d11d2`) |
| **`9001`** | **SetPentaxVendorMode** (name from IMAGE Transmitter 2) | yes | yes | 3 parameters: **`0x0000000D`** (PTP's Pentax vendor identifier), **`0x00012E08`** (must equal the word `0x10000014` of the header), **mode 0 or 1**. Otherwise `0x201D`. Internally launches `[00 00]` Set Connect Mode, then `[00 09]` with 2 | verified (code `0x108209f0`, `0x108208ce`; name: IT2 strings `requestSendSetPentaxVenderMode:modelNumber:vendorMode:`) |
| `900F` | GetAllConditions (probable) | no | yes | returns the complete state `[00 08]` (`0x6d` words) completed with two settings | code: verified (`0x10820e92`); name: hypothesis (IT2: `receiveGetAllConditions:inData:vendorMode:modelNumber:`) |
| `9011` | InitiatePentaxCapture (probable) | no | yes | 3 bounded parameters (≤ 2, ≤ 3, ≤ 1), releases the shutter through group `0x10` | code: verified (`0x10821140`, `0x10821316`); name: hypothesis |
| `9012` | TerminatePentaxCapture (probable) | no | yes | `[10 0C]` then `[10 0D]` | code: verified (`0x10820c12`); name: hypothesis |
| `9003`, `9004` | (SetCardWritingMode, InvokeCameraTask?) | no | yes | `9003`: one parameter passed to `0x106c42d6`; `9004`: one parameter from 0 to 3 converted into two flags | code: verified (`0x10820658`, `0x10820adc`); names: hypothesis |

Events announced: `4002` to `4005` (object added or removed, storage added or removed). Formats: `3000`, `3001`, `3006`, `3800`, `3801` (JPEG), `380D` (TIFF). Verified (lists `0xa81a`, `0xa89a`).

## 4. Expected PTP properties

In manufacturer mode, the list announced has 55 entries (52 distinct codes), read at `0xa82c`. Type, access and form computed by executing the firmware's functions `0x1081f59c`, `0x1081f8d8`, `0x1081fbea`; internal command read in the write handlers. Verified, unless noted.

| Code | Name (PTP or deduced) | Type, access | Writing triggers | Reading comes from | Status of the name |
|---|---|---|---|---|---|
| `5001` BatteryLevel | | UINT8, R, range | | | verified (PTP) |
| `5004` CompressionSetting (JPEG quality) | | UINT8, RW, list | `[18 13]` | block `[18 00]` word `0x19` | verified (PTP + code) |
| `5005` WhiteBalance | | UINT16, **R only**, list | (none) | | verified |
| `5007`, `5008`, `500A` to `5010`, `5012`, `5013`, `501C` | FNumber, FocalLength, FocusMode, ExposureMeteringMode, FlashMode, ExposureTime, ExposureProgramMode, ExposureIndex, ExposureBiasCompensation, CaptureDelay, StillCaptureMode, FocusMeteringMode | read only | | | verified (PTP) |
| `5011` DateTime | | STR, RW | | | verified |
| **`5014` Contrast** | contrast of the current Custom Image | UINT8, RW, list | `[18 22]` (parameter 3) | word `0x1E` | verified |
| **`5015` Sharpness** | sharpness of the current Custom Image | UINT8, RW, list | `[18 21]` (parameter 4) | word `0x1D` | verified |
| `501E` Artist, `501F` CopyrightInfo | | STR, RW | | | verified (PTP) |
| `D001` to `D005` | state arrays (`[00 04]`+`[00 06]`+`[00 07]`, `[00 01]`, `[00 08]` complete, `[1A 00]`, `[1A 01]`) | AUINT32, R | | | content: verified (code `0x106c66ec`); meaning of each word: hypothesis (close to pkTriggerCord) |
| `D006`, `D011`, `D012`, `D014` to `D017`, `D01A`, `D01B`, `D01F`, `D030`, `D031` | unknown | type not resolved; announced RW except `D006`, `D016` | **refused** (`0x200F`): absent from the write dispatcher | | verified (refusal); role: unknown |
| `D013` | drive mode | UINT32, RW, list | `[18 1C]` | word `0x0E` | verified (code + pkTriggerCord enum) |
| **`D020`** | **Custom Image mode** (USB codes 0 to 7) | UINT8, RW, list | `[18 1B]` | word `0x1B` | verified |
| **`D021`** | **saturation** (0 to 8) | UINT8, RW, list | `[18 20]` (parameter 1) | word `0x1C` | verified |
| **`D022`** | **hue** (0 to 8) | UINT8, RW, list | `[18 25]` (parameter 2) | word `0x36` | verified |
| `D023` | unknown | UINT8, RW announced | **always refused** (`0x201C`): the handler reads the byte and returns 0 | | verified (disassembly `0x106d314c`) |
| `D024` | duplicate of `D021` on the camera side (Monochrome filter for the software?) | UINT8, RW, list | `[18 20]` | word `0x1C` | code: verified; role: hypothesis |
| `D025` | duplicate of `D022` (Monochrome toning for the software?) | UINT8, RW, list | `[18 25]` | | code: verified; role: hypothesis |
| `D026` | **fine sharpness** yes/no (parameter 6) | UINT8, RW, 0 or 1 | `[18 26]` | word `0x37` | code: verified; name: strong hypothesis (manual: "Sharpness or Fine Sharpness") |
| `D027` | setting `0x3B` yes/no (highlight correction?) | UINT8, RW, 0 or 1 | `[18 27]` | setting `0x3B`, word `0x39` of block `[18 00]` (PTP read path not followed) | code: verified; name: hypothesis |
| `D028` | unknown | UINT8, RW announced | **always refused** (`0x201C`) | | verified (`0x106d32f0`) |
| `D029` | color space (sRGB / AdobeRGB) | UINT32, RW, list | `[18 23]` | setting `0x5A`, word `0x1F` of the block (PTP read path not followed) | verified (code + pkTriggerCord) |
| `D032` | prefix of the file names | STR, RW | writes "`_`" + 3 characters | | code: verified; name: strong hypothesis (`IMGP` / `_IGP`) |
| `D303`, `D406`, `D407` | UseDeviceStageFlag, SessionInitiatorInfo, PerceivedDeviceType (MTP) | | | | verified (ptp.h) |

The values 0 to 8 of the ±4 settings probably read as −4 to +4 with 4 = 0 (hypothesis, to be confirmed by reading the value after a setting in the menu).

## 5. Image settings in the firmware

### 5.1 Custom Image: 8 modes × 10 parameters, per bank

| Fact | Status |
|---|---|
| Each mode keeps its own values: one byte per parameter at `base + bank × 0x412 + 0x178 + mode × 10 + parameter`; the current mode is a 16-bit word at `+0x170` of the bank. Two copies are written each time (`ctx+0x14` and `ctx+0xC`) | verified (code `0x1060112c`, `0x10601154`, `0x1066e5de`) |
| The **bank** is by default the byte `ctx+0x11B8`; all the settings (Custom Image and others) are stored per bank | verified (code `0x1066e5de`, `0x1066f114`) |
| One bank = the **USER** position of the dial, the other the normal setting: **two Monochromes** (Tri-X and HP5) could therefore be kept, one per bank | hypothesis (the manual describes only one USER slot, `carte/645d.md`) |
| USB codes of the mode (pkTriggerCord): 0 Natural, 1 Bright, 2 Portrait, 3 Landscape, 4 Vibrant, 5 Monochrome, 6 Muted, 7 Reversal Film; internal conversion 0→0, 1→1, 2→2, 3→3, 4→4, 5→7, 6→5, 7→6 | conversion: verified (`0x106181b2`); names: verified (pkTriggerCord, and 8 modes in the manual) |
| Parameters reached over USB: **1** saturation (`[18 20]`), **2** hue (`[18 25]`), **3** contrast (`[18 22]`), **4** sharpness (`[18 21]`), **6** boolean (`[18 26]`) | verified (code `0x10616d06`, `0x10616e94`, `0x10616dae`, `0x10616d5a`, `0x10616ee8`) |
| Parameters **without a USB command**: **0** (High/Low Key?), **5**, **7** (boolean), **8**, **9**. The manual indeed announces five more than those of USB: High/Low Key, Contrast Highlight, Contrast Shadow, the toggle between simple contrast / highlights and shadows, the Monochrome filter and toning | indices and absence: verified (`0x107eb52a` reads all 10; accessors `0x107a56f8` to `0x107a5a64`); index ↔ name correspondence: hypothesis |
| The Monochrome filter and toning perhaps share the saturation (1) and hue (2) slots, since the manual removes saturation and hue in Monochrome and since PTP has two twin properties (`D024`, `D025`) pointing to the same commands | hypothesis; it is the first point to settle on the camera (§9) |
| A table of default values exists per mode (up to 29 entries), read by the in-camera RAW development (`0x107934da`) | verified (code); values: not read |

### 5.2 White balance

| Fact | Status |
|---|---|
| 17 modes: 0 auto, 1 daylight, 2 shade, 3 cloudy, 4 to 6 fluorescents, 7 tungsten, 8 flash, 9 to 11 manual 1 to 3, 12 to 14 **Kelvin 1 to 3**, 15 fluorescent L, 16 CTE. `[18 10]` chooses them (internal setting `0x0B`, and stores the subtype in `0x0C`, `0x0D`, `0x0E`) | code: verified (`0x106166ca`); names: verified ([pkTriggerCord](https://github.com/asalamon74/pktriggercord/blob/master/pentax_scsi_protocol.md)) |
| **Fine adjustment per mode**: `[18 11] (mode, a, b)` writes two settings specific to the mode (table of 17 rows at `0x108b9db0`: mode 0 → settings `0x0F`/`0x10`, … , mode 16 → `0x23`/`0x24`). Block `[18 00]` reads back those of the current mode (words `0x15`, `0x16`). No range check in the handler | verified (code `0x1061674e`, `0x10615cd8`); axes (green-magenta, blue-amber ±7) and encoding: hypothesis |
| **Kelvin**: `[18 24] (slot 0 to 2, value in K)` rounds to the first step ≥ value of a table of 89 steps from 2,500 to 10,000 K and stores the index in setting `0x2D`, `0x30` or `0x33`. The table mixes the 100 K steps and the 20 mired steps (2,630, 2,780, 2,940, 3,130, 3,330, 3,570, 3,850, 4,170, 4,550, 5,560, 6,250, 7,140, 8,330 K) | verified (bytes `0x108b47d8`, code `0x10616e38`, `0x105f8b4a`) |
| The white balance **cannot** be set over PTP on the 645D, even in manufacturer mode (`5005` read only, no property `D0xx` toward `[18 10]`, `[18 11]`, `[18 24]`) | verified (code `0x106d29ee`) |

### 5.3 Settings block `[18 00]` (58 32-bit words)

Read without side effects; it is what `GetDevicePropValue` reads in manufacturer mode. Words identified (verified, code `0x10615cd8` and `0x106c66ec`): `0x0E` drive mode, `0x14` white balance mode, `0x15`/`0x16` fine adjustment of the current mode, `0x17` to `0x1A` format and quality (`0x19` = JPEG quality), `0x1B` Custom Image mode, `0x1C` saturation, `0x1D` sharpness, `0x1E` contrast, `0x1F` color space, `0x35` current Kelvin temperature (in K), `0x36` hue, `0x37` parameter 6, `0x39` setting `0x3B`. The other words (exposure, ISO, AF) were not named.

### 5.4 Other readable data

| Fact | Status |
|---|---|
| Six 3 × 3 matrices in 16-bit integers, rows summing to 256, repeated three times at `0x613c` and `0x813c` (for example `444 −182 −6 / −18 304 −30 / −8 −61 325`) | verified (bytes); role (color matrices per mode, lighting or color space): hypothesis; useful to the simulator, not to be modified |
| No table of R/G/B weights of a Monochrome filter found in the form of a matrix with equal rows | verified (absence, scan `scan_mono.py`); the weights remain to be measured (method of §A.3 of `carte/645d.md`) |
| `SYSPARAM.TXT` (card) sets only service parameters for sensor and noise (`FORCENR`, `SENSORREG0`…, `FORCE_FINE_SHARPNESS`), nothing on the curves or the colors | verified (strings `0x944868` to `0x944dd4`) |
| The playback digital filters exist in the code (`DigitalFilterMonotone`, `Retro`, `Custom`, `BaseMake`, `HighContrast`…) | verified (strings); they apply after the fact, image by image |

## 6. Files read or written on the card

| File | Role | Status |
|---|---|---|
| `MODSET.487` | Service command file, one per line: `DEBUG_MODE EN/DIS`, `SCRIPT_EN_MODE EN/DIS`, `OPEN_DEBUG_MENU`, `USR_DAT_CLEAR`, `DSP_USR_DAT_READ`, `DSP_USR_DAT_WRITE`, `CPU_ADJ_DAT_READ/WRITE`, `DSP_ADJ_DAT_READ/WRITE`, `CPU_ROM_STORE`, `DSP_ROM_STORE`, `REGION_CODE 0` to `5`, `CRE_RECOVERY_FW`, tests | strings: verified (`0x942994` to `0x942d24`); effect of each line: not tested |
| **`KB487.USR`** | **8 KB block (0x2000) of user settings.** `DSP_USR_DAT_READ` reads non-volatile area no. 2 and writes it to the card; `DSP_USR_DAT_WRITE` reads the file (refused if it is not exactly 0x2000 bytes), writes it to area no. 2, then reloads the settings | verified (code `0x1066b6f4`, `0x1066b7b2`; both lines are recognized by `0x1080025c` and executed by `0x108008a6`, file name `C:\KB%03d.USR`); no checksum seen on import: verified in these two functions, no further; content = Custom Image, white balance, etc.: hypothesis (settings reloaded right after) |
| `AUTORUN.487`, `CHKDAT.487` | Interpreter of service scripts (`#DEFINE`, `GOTO`, `IF`, `WHILE`, `WAIT`, `PRINT`, `FILEOUT`, `TIMERON`…), enabled by `SCRIPT_EN_MODE EN`; messages "Command Not Support", "Command is Rejected" | strings: verified; that a script sends commands `[18 xx]`: strong hypothesis |
| `SYSPARAM.TXT` | Service parameters for sensor and noise (§5.4) | verified (strings) |
| `KB487ADJ.CSV`, `KB487.ADJ`, `KB487CPU.ADJ`, `KB487CPU.BIN`, `KB487DSP.BIN`, `KB487CAM.LOG`, `KB487INF.TXT` | Factory settings (calibrations) and memory backups | strings: verified; **never to be rewritten** |
| `FWDC207B.BIN`, `KB487.BIN`, `LENSCPU.bin` | Firmware updates (camera, secondary processor, lens) | verified (strings); **off topic, forbidden** |

The PentaxForums thread "Debug mode MODSET file 645D" says that `MODSET.487` opens a debug menu without a code ([thread](https://www.pentaxforums.com/forums/48-pentax-medium-format/128289-debug-mode-modset-file-645d.html)): not verified (page inaccessible), consistent with the strings.

## 7. Pentax and free software

| Software | 645D? | What it sends | Status |
|---|---|---|---|
| IMAGE Transmitter (1), 2012, paid, Windows 7 / Mac OS X, USB 2.0 | yes, made for it | remote release and transfer; the press release mentions no other setting | verified ([Ricoh press release](https://www.ricoh-imaging.co.jp/english/news/announce/20120208_2.html)); sold on CD-ROM, no downloadable package found, so nothing read |
| IMAGE Transmitter 2, v2.6.2 of 2023-04-28 | **no** (645Z, K-1, K-3 III…) | same family of operations: `SetPentaxVendorMode(modelNumber, vendorMode)`, `GetAllConditions`, `InitiatePentaxCapture`, `SetCardWritingMode`, `InvokeCameraTask`; handles `saturation`, `hue`, `key`, `contrast`, `exContrastHightLight`, `exContrastShadow`, `sharpness`, `fineSharpness`, `filterEffect`, `monotoneToning` | verified (strings of the Mac binary, read without installing or launching it; [Ricoh page](https://www.ricoh-imaging.co.jp/english/support/digital/image_transmitter2_mac.html)) |
| Digital Camera Utility 4 (4.40 Windows, 4.41 Mac) | yes | RAW development on the computer; no camera control described | verified (Ricoh download page) |
| REMOTE Assistant 3.51 | no (K10D, K20D) | | verified |
| libgphoto2 (`camlibs/ptp2`, master branch) | **no**: no 645; only Pentax property described: `0xD00F` shutter speed (Ricoh) | | verified (`library.c`, `ptp.h`) |
| pkTriggerCord | **no**: no identifier `0x12E08` (645Z = `0x13010`); it speaks the SCSI protocol of §2, way in 3 | | verified (`pslr_model.c`) |

## 8. Leads for loading renderings

### Lead 1: PTP manufacturer mode, with the existing Swift probe (the quickest)

Add to [`../outils/645d_ptp.swift`](../outils/645d_ptp.swift) (ImageCaptureCore, already used to send `0x90CD` to the D750): `0x9001 (0x0D, 0x12E08, 1)`, then `SetDevicePropValue` on `D020` (mode), `D021` (saturation), `D022` (hue), `5014` (contrast), `5015` (sharpness), `D026` (fine sharpness), then `0x9001 (0x0D, 0x12E08, 0)`. One rendering = 5 to 6 bytes. Nothing else to install. Covers: the base of each color rendering (Muted or Natural for Portra, Reversal Film for Kodachrome) and, if the filter and the toning share slots 1 and 2, the whole Monochrome except Key and highlights / shadows. Does not cover: white balance, Key, Contrast Highlight / Shadow. Status: mechanism verified (code); real behavior of the camera: to be confirmed (§9).

### Lead 2: `KB487.USR`, first as an export only (the most complete)

1) `MODSET.487` with the single line `DSP_USR_DAT_READ`: the camera writes `KB487.USR` to the card, without touching its settings (verified, code). 2) Change **one** parameter in the menu (for example Monochrome, Blue filter), export again, compare the two files: each byte of the Custom Image, of the Key, of the highlights and shadows, of the filter, of the toning, of the white balance fine adjustment is found this way, bank by bank. This is the "one setting, one byte" calibration of the D750. 3) Only if Thomas accepts it: re-import a modified file (`DSP_USR_DAT_WRITE`) to load a complete rendering at once, with `USR_DAT_CLEAR` as the way back to the factory settings. This is still settings (no byte of firmware), but through service mode and with no checksum seen: an out-of-range byte would go straight into the settings. Status: export and import verified (code); need for `DEBUG_MODE EN` before these lines: unknown; content of the block: hypothesis.

### Lead 3: SCSI client (white balance and Kelvin without service mode)

A small client for the pkTriggerCord protocol (`[18 10]` mode, `[18 11]` fine adjustment, `[18 24]` Kelvin, plus the whole Custom Image of §5.1) in USB MSC mode. pkTriggerCord itself refuses an unknown identifier: `0x12E08` would have to be declared on the computer side (no change in the camera). Under macOS, sending a manufacturer SCSI command to a mounted card requires unmounting it and a special IOKit access; under Linux, pkTriggerCord already does it. Status: commands verified (code); real acceptance in MSC and feasibility under macOS: hypothesis.

### Other routes

- **In-camera RAW development**: replays the 10 Custom Image parameters on a PEF; without risk, manual, it is the measuring tool (weights of the Blue and Cyan filters against the HP5 datasheet). Verified (manual, code `0x107934da`).
- **`AUTORUN` script**: would put a rendering back at each power-on. Hypothesis, service mode.

### What each rendering requires, and through which route

| Rendering | Settings | Lead 1 (PTP) | Lead 2 (file) | Lead 3 (SCSI) |
|---|---|---|---|---|
| Tri-X | Monochrome, filter (none or light Cyan), strong contrast, highlights / shadows, Key, sharpness | mode, contrast, sharpness; filter if slot 1 | everything | like lead 1 |
| HP5 | Monochrome, **Blue or Cyan** filter, moderate contrast, toning 0 | same | everything | like lead 1 |
| Portra 400 | Muted or Portrait, saturation −1/−2, low contrast, hue ±1, **warm balance through fine adjustment** | everything except the white balance | everything | everything |
| Kodachrome | Reversal Film or Vibrant, saturation and contrast +, **fixed Kelvin** | everything except the white balance | everything | everything |

## 9. To be confirmed on the connected camera

1. **With the probe as it is** (ordinary PTP, read only): `GetDeviceInfo` must announce 23 operations (including `9001`) and **only 5 properties** (`5001`, `5011`, `D303`, `D406`, `D407`); the `--balayage` over `0xD000`-`0xD2FF` must fail everywhere else (`0x200A` or empty answer). This is expected, not a fault. Prediction: verified (code `0x106c5fa0`, `0x106c61ec`).
2. **Open manufacturer mode**: `0x9001` with `0x0000000D`, `0x00012E08`, `1`. Expected: response `0x2001`; another identifier returns `0x201D`. Then `GetDeviceInfo`: 26 operations (with `900F`, `9011`, `9012`, `9003`, `9004`, without `100B` or `100F`) and 55 properties. This operation changes a connection mode, not a setting; it must be added deliberately to the probe's allow list `lectures`. Close with `0x9001 (0x0D, 0x12E08, 0)`.
3. **Read** (`GetDevicePropDesc`) `D013`, `D020` to `D029`, `D032`, `5004`, `5005`, `5014`, `5015`: ranges, default and current values; verify the encoding 0 to 8 = −4 to +4.
4. **Settle the Monochrome**: in the menu set Monochrome, Blue filter, toning +2; read back `D021`, `D022`, `D024`, `D025`. If `D024` = index of Blue and `D025` = toning, filter and toning are in slots 1 and 2 and lead 1 is enough for black and white.
5. **Writing** (only with Thomas's agreement): write `D021` on a little-used mode, check on the screen, put the value back; switch off and on again to see whether the value holds (Memory function); start again with the dial on USER to find out whether the bank changes.
6. **MSC mode** (menu R2 "USB Connection"): does the volume appear, does `[00 04]` (identity) return `0x12E08`? Without a SCSI client, this point waits for lead 3.
7. **`KB487.USR` export** (lead 2, step 1): size of 8,192 bytes expected; two successive exports without a change must be identical.

## 10. Limits

- Static analysis only: no setting was sent, no USB packet observed. The names `900F`, `9011`, `9012`, `9003`, `9004` come from the IT2 strings, not from the 645D's code.
- The internal path between the SCSI opcode `0xF0` and the handler of group `0x18` was not followed instruction by instruction.
- The Custom Image indices 0, 5, 7, 8, 9 are not named; lead 2 names them without risk.
- `D011`, `D012`, `D014` to `D017`, `D01A`, `D01B`, `D01F`, `D030`, `D031`: announced but neither typed nor writable by the code read; reading them on the camera will tell what they contain.

## Sources

- Firmware 1.33: [Ricoh 645D page](https://www.ricoh-imaging.co.jp/english/support/digital/645d_s.html).
- Pentax SCSI protocol: [pkTriggerCord, `pentax_scsi_protocol.md`](https://github.com/asalamon74/pktriggercord/blob/master/pentax_scsi_protocol.md), [`pslr_model.c`](https://raw.githubusercontent.com/asalamon74/pktriggercord/master/pslr_model.c).
- PTP: [libgphoto2 `camlibs/ptp2`](https://github.com/gphoto/libgphoto2/tree/master/camlibs/ptp2) (`ptp.h`, `library.c`).
- IMAGE Transmitter 2: [Mac page](https://www.ricoh-imaging.co.jp/english/support/digital/image_transmitter2_mac.html), [Windows page](https://www.ricoh-imaging.co.jp/english/support/digital/image_transmitter2_win.html); IMAGE Transmitter (1): [press release of 2012-02-08](https://www.ricoh-imaging.co.jp/english/news/announce/20120208_2.html); compatibility: [PentaxForums](https://www.pentaxforums.com/reviews/pentax-image-transmitter-2/compatibility.html).
- Service mode: [thread "Debug mode MODSET file 645D"](https://www.pentaxforums.com/forums/48-pentax-medium-format/128289-debug-mode-modset-file-645d.html).
- 645D menus and manual: see `carte/645d.md`.
