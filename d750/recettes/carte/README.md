# D750: the nine Picture Controls on the memory card

To load the nine recipes into a D750 **without a computer or USB**, through the camera menu. These are exactly the settings loaded in C-1 to C-9 on the author's camera (base, quarter steps, clarity, name, byte-exact custom curve): same precision as over USB.

## Loading

1. Copy the `NIKON` folder from this folder to the root of the card in **slot 1** (the files go in `NIKON/CUSTOMPC/`).
2. Photo Shooting menu › Manage Picture Control › Load/save › **Copy to camera**, choose a file, then a slot C-1 to C-9 (D750 manual, p. 171 to 174).
3. Set the white balance for each look (it is not in the Picture Control): the recipe was computed for it.

| File | Author's slot | Name | Base | White balance |
|---|---|---|---|---|
| `PICCON01.NP2` | C-1 | KODACHROME | Standard | 6,250 K |
| `PICCON02.NP2` | C-2 | CLASSIC CHROME | Standard | 5,600 K |
| `PICCON03.NP2` | C-3 | CLASSIC NEG | Standard | 5,600 K |
| `PICCON04.NP2` | C-4 | POSITIVE | Standard | 5,600 K |
| `PICCON05.NP2` | C-5 | PORTRA 400 | Standard | 5,600 K |
| `PICCON06.NP2` | C-6 | HASSELBLAD | Standard | 5,600 K |
| `PICCON07.NP2` | C-7 | TRI-X | Monochrome | 10,000 K |
| `PICCON08.NP2` | C-8 | HP5+ | Monochrome | 10,000 K |
| `PICCON09.NP2` | C-9 | FP4+ | Monochrome | 10,000 K |

Yes, 10,000 K in black and white too: white balance changes how the colors mix into gray.

> **Translator's note on HP5+ and FP4+:** the 10,000 K above is what the original guide says, but it contradicts the rest of the repository. [`../d750-v1/resume.json`](../d750-v1/resume.json) and [`../../README.md`](../../README.md) both give **5,600 K** as the temperature these two recipes were computed for. Only Tri-X was computed for 10,000 K.

## How they are made

[`../../outils/d750_carte.py`](../../outils/d750_carte.py) starts from the blocks read back over USB right after each write to the camera (`sondes/d750/usb/`, list in [`../d750/HISTORIQUE.md`](../d750/HISTORIQUE.md)), writes each file with `picture_control.ecrire_np2(…, courbe=…)` (the camera's curve copied as is), then reads it back and compares it with the block: name, base, settings, the 257 curve values. `python3 outils/d750_carte.py --self-test` redoes everything in a temporary folder.

**NP2** format rather than NCP: it is the format the D750 looks for on the card (strings `B:\NIKON\CUSTOMPC\`, `PICCON`, `NP2` in its firmware), and NCP keeps neither the quarter steps nor the clarity these recipes use. The firmware's card loader expects the same 578-byte curve as USB (see [`../../recherche/d750-picture-control-usb.md`](../../recherche/d750-picture-control-usb.md)).

Status: files read back and verified against the camera's blocks; an NP2 written by `picture_control.py` is rendered by NX Studio exactly like the NEF carrying the same settings. Loading an NP2 written here from the card has not yet been tried on a D750: if the camera refuses one, open an issue.

## Other cameras

Nikon cameras that read NP2 (list in the Picture Control Utility 2 help) should accept these files, but the recipes are computed on the D750's Standard rendering: on another sensor, the colors will no longer land as accurately. Not tried.
