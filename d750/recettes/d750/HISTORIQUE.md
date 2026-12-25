# D750: history of the Picture Controls C-1 to C-9

File rebuilt by `python3 outils/d750_historique.py` from the write logs (`sondes/d750/usb/ecriture-*/`): do not edit it by hand. To return to any state: `swift outils/d750_ecrire.swift ecrire <.bin file> C-n` (simulation), then with `--ecrire --remplacer`. The test sessions write only C-9 and put it back as before.

## In the camera today

| Slot | Name | Base | Settings | Source | Written | Block (to return to it) |
|---|---|---|---|---|---|---|
| C-1 | KODACHROME | Standard | saturation -1, hue -3, sharpening 4, clarity +1, curve | Kodachrome v2 "vivid", renamed without a version: `recettes/d750-v1/usb/kodachrome-v2.json` | October 2026 | `sondes/d750/usb/ecriture-2026-10.14/apres_201_0.bin` (sha 84c713a2fa) |
| C-2 | CLASSIC CHROME | Standard | saturation -1.25, hue -3, sharpening 3, clarity +0, curve | November 2026 v3, re-fitted on the NX Studio rendering and 7 scenes (`recettes/d750-v3/`) | November 2026 | `sondes/d750/usb/ecriture-2026-11.43/apres_202_0.bin` (sha 14552d6403) |
| C-3 | CLASSIC NEG | Standard | saturation -1, hue -0.75, sharpening 3, clarity +0, curve | November 2026 v3, re-fitted on the NX Studio rendering and 7 scenes (`recettes/d750-v3/`) | November 2026 | `sondes/d750/usb/ecriture-2026-11.44/apres_203_0.bin` (sha 11d2c735fe) |
| C-4 | POSITIVE | Standard | saturation +1.75, hue -3, sharpening 3, clarity +0, curve | November 2026 v3, re-fitted on the NX Studio rendering and 7 scenes (`recettes/d750-v3/`) | November 2026 | `sondes/d750/usb/ecriture-2026-11.45/apres_204_0.bin` (sha 5bf9b2702f) |
| C-5 | PORTRA 400 | Standard | saturation +2.75, hue +0.25, sharpening 4, clarity +0, curve | November 2026 v3, re-fitted on the NX Studio rendering and 7 scenes (`recettes/d750-v3/`) | November 2026 | `sondes/d750/usb/ecriture-2026-11.46/apres_205_0.bin` (sha 104a75929b) |
| C-6 | HASSELBLAD | Standard | saturation +1, hue -3, sharpening 3, clarity +0, curve | same recipe, renamed without a version (`recettes/d750-v1/usb/`) | October 2026 | `sondes/d750/usb/ecriture-2026-10.17/apres_206_0.bin` (sha a9f2b16dfe) |
| C-7 | TRI-X | Monochrome | filter none, contrast +0, sharpening 5, clarity +1, curve | Tri-X v2 (no filter, curve for the real WB gains at 10,000 K), `recettes/d750-v2/usb/tri-x.bin` | October 2026 | `sondes/d750/usb/ecriture-2026-10.29/apres_207_0.bin` (sha 9f742fd580) |
| C-8 | HP5+ | Monochrome | filter none, contrast +0, sharpening 4, clarity -1, curve | same recipe, renamed without a version (`recettes/d750-v1/usb/`) | October 2026 | `sondes/d750/usb/ecriture-2026-10.18/apres_208_0.bin` (sha c0c76b1152) |
| C-9 | FP4+ | Monochrome | filter none, contrast +0, sharpening 4, clarity +0, curve | same recipe, renamed without a version (`recettes/d750-v1/usb/`) | October 2026 | `sondes/d750/usb/ecriture-2026-10.18/apres_209_0.bin` (sha c57325f623) |

## All the writes

| Date | Slot | Before | After | Previous block (to return to it) |
|---|---|---|---|---|
| October 2026 | C-1 | Kodachrome (Thomas's setting, before the project) | KODACHROME V2 (sha ee3ab9eb85) | `sondes/d750/usb/ecriture-2026-10.10/avant_201_0.bin` |
| October 2026 | C-2 | TRI-X (Thomas's setting, before the project) | CLASSIC CHROME V1 (sha 18f634f844) | `sondes/d750/usb/ecriture-2026-10.10/avant_202_0.bin` |
| October 2026 | C-3 | Portra 400 (Thomas's setting, before the project) | CLASSIC NEG V1 (sha 1c732167d7) | `sondes/d750/usb/ecriture-2026-10.11/avant_203_0.bin` |
| October 2026 | C-4 | TRI-X Foret (Thomas's setting, before the project) | POSITIVE V1 (sha 16166240b4) | `sondes/d750/usb/ecriture-2026-10.11/avant_204_0.bin` |
| October 2026 | C-5 | TRI-X Paysage (Thomas's setting, before the project) | PORTRA 400 V2 (sha 6c9a5a2457) | `sondes/d750/usb/ecriture-2026-10.12/avant_205_0.bin` |
| October 2026 | C-6 | HP5+ (Thomas's setting, before the project) | HASSELBLAD V1 (sha 3a0f275ba6) | `sondes/d750/usb/ecriture-2026-10.12/avant_206_0.bin` |
| October 2026 | C-7 | empty | TRI-X V1 (sha 644b455b4c) | erase: `d750_ecrire.swift effacer C-7` |
| October 2026 | C-8 | empty | HP5 V1 (sha d69e004783) | erase: `d750_ecrire.swift effacer C-8` |
| October 2026 | C-9 | empty | FP4 V1 (sha 30a7b4aac6) | erase: `d750_ecrire.swift effacer C-9` |
| October 2026 | C-1 | KODACHROME V2 (Kodachrome v2 "vivid" (spektrafilm target × 1.2, WB 6,250 K), October delivery: `recettes/d750-v1/usb/kodachrome-v2.json`) | KODACHROME (sha 84c713a2fa) | `sondes/d750/usb/ecriture-2026-10.14/avant_201_0.bin` |
| October 2026 | C-3 | CLASSIC NEG V1 (first October delivery, v1 recipe with recomputed curve (`recettes/d750-v1/usb/`)) | CLASSIC NEG (sha 78243f9ed1) | `sondes/d750/usb/ecriture-2026-10.16/avant_203_0.bin` |
| October 2026 | C-4 | POSITIVE V1 (first October delivery, v1 recipe with recomputed curve (`recettes/d750-v1/usb/`)) | POSITIVE (sha 15397862f9) | `sondes/d750/usb/ecriture-2026-10.16/avant_204_0.bin` |
| October 2026 | C-5 | PORTRA 400 V2 (Portra 400 v2 "Portra spirit", October delivery: `recettes/d750-v1/usb/portra-400-v2.json`) | PORTRA 400 (sha 386743f90b) | `sondes/d750/usb/ecriture-2026-10.17/avant_205_0.bin` |
| October 2026 | C-6 | HASSELBLAD V1 (first October delivery, v1 recipe with recomputed curve (`recettes/d750-v1/usb/`)) | HASSELBLAD (sha a9f2b16dfe) | `sondes/d750/usb/ecriture-2026-10.17/avant_206_0.bin` |
| October 2026 | C-7 | TRI-X V1 (first October delivery, v1 recipe with recomputed curve (`recettes/d750-v1/usb/`)) | TRI-X (sha 27b0d557a6) | `sondes/d750/usb/ecriture-2026-10.18/avant_207_0.bin` |
| October 2026 | C-8 | HP5 V1 (first October delivery, v1 recipe with recomputed curve (`recettes/d750-v1/usb/`)) | HP5+ (sha c0c76b1152) | `sondes/d750/usb/ecriture-2026-10.18/avant_208_0.bin` |
| October 2026 | C-9 | FP4 V1 (first October delivery, v1 recipe with recomputed curve (`recettes/d750-v1/usb/`)) | FP4+ (sha c57325f623) | `sondes/d750/usb/ecriture-2026-10.18/avant_209_0.bin` |
| October 2026 | C-2 | CLASSIC CHROME V1 (first October delivery, v1 recipe with recomputed curve (`recettes/d750-v1/usb/`)) | CLASSIC CHROME (sha a5e0c5f4e1) | `sondes/d750/usb/ecriture-2026-10.19/avant_202_0.bin` |
| October 2026 | C-7 | TRI-X (same recipe, renamed without a version (`recettes/d750-v1/usb/`)) | TRI-X (sha 9f742fd580) | `sondes/d750/usb/ecriture-2026-10.29/avant_207_0.bin` |
| November 2026 | C-2 | CLASSIC CHROME (same recipe, renamed without a version (`recettes/d750-v1/usb/`)) | CLASSIC CHROME (sha 14552d6403) | `sondes/d750/usb/ecriture-2026-11.43/avant_202_0.bin` |
| November 2026 | C-3 | CLASSIC NEG (same recipe, renamed without a version (`recettes/d750-v1/usb/`)) | CLASSIC NEG (sha 11d2c735fe) | `sondes/d750/usb/ecriture-2026-11.44/avant_203_0.bin` |
| November 2026 | C-4 | POSITIVE (same recipe, renamed without a version (`recettes/d750-v1/usb/`)) | POSITIVE (sha 5bf9b2702f) | `sondes/d750/usb/ecriture-2026-11.45/avant_204_0.bin` |
| November 2026 | C-5 | PORTRA 400 (Portra 400 v2 "Portra spirit", renamed without a version: `recettes/d750-v1/usb/portra-400-v2.json`) | PORTRA 400 (sha 104a75929b) | `sondes/d750/usb/ecriture-2026-11.46/avant_205_0.bin` |

## Outside the Picture Controls

- White balance presets d-1 to d-3: comments "KODACHROME 6250K", "TRI-X 10000K", "PORTRA 400 5600K" written in October 2026 (`sondes/d750/usb/ecriture-2026-10.20/`, old comments saved as `avant_d02*.bin`). The values are loaded through the menu.
- Modes U1 and U2: set by hand in the camera, not read back over USB.
- v2 recipes: [`recettes/d750-v2/`](../d750-v2/README.md) (Tri-X v2 written to C-7 in October 2026 at the start of batch no. 2).
