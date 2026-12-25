#!/usr/bin/env python3
"""V1 presets of the D40: each entry of the Préréglage (preset) menu produces its own JPEG rendering.

Mechanism (README, "V1: code of the presets"): two hooks in the shooting path.
The first: `FUN_0004b41c` (called for each photo by `FUN_0004b260`, just before the image
engine is started) loads the chip from the shooting record, then calls `tonalite_construire` through
`LDI:32 #0x323C22,R12 ; CALL:D @R12` (0x4B5B2). Only the constant of this LDI:32 is changed (4 bytes,
no instruction added in a delay slot): it points to `preglage_crochet`, which calls
`tonalite_construire` itself, then, if a V1 preset is active, rewrites in the chip:
  - the camera → RGB matrix (0x40010022, 9 values), chosen according to the balance as Nikon does;
  - the RGB → YCbCr matrix (0x40010034, 9 values): neutral BT.601 by default (saturation 1, that
    of the simulator), or the key `ycc` of the recipe;
  - the 4 × 16 values of the 16-sector stage (0x4001E400-0x4001E47F), set chosen according to the balance;
and returns the address of ITS curve (4,096 values) instead of Nikon's table: Nikon's code itself copies it
into the three tables of the chip (0x40018400, 0x4001A400, 0x4001C400). The raw data of the NEF
are not touched (this hook writes nothing in the record or in Nikon's RAM buffers).

Sharpness and saturation (Thomas's request, October 2026: "crisp without artifacts"): second
hook, same technique. `FUN_0031b22e` calls `modesScene_reglages` through `LDI:32 #0x31ED1A,R12 ;
CALL @R12` (0x31B230); the constant points to `preglage_reglages`, which calls `modesScene_reglages`
then, for a V1 preset (same conditions), replaces the sharpness `_DAT_83eb3d20` and the saturation
`_DAT_83eb3d44` chosen by the recycled Nikon preset with those of the slot: by default
Medium high (4) and Normal (1), and the tone compensation `_DAT_83eb3d50` with Normal (1): as the curve
and YCbCr are replaced, it only set the halfword 0x40010056 (Nikon's "Normal" value,
same computations). The hue `_DAT_83eb3d34` acts only on the YCbCr (replaced) and is 0° in the 5
recycled presets: nothing to do. Nikon and Custom keep their settings. All the rest of
Nikon's computation follows from it: sharpness → `FUN_003229ca` (`_DAT_83eb3a84` → register 0x40010054);
saturation → `FUN_003232d8` (table of 1,024 values loaded at 0x4001EC00); the record follows as for
a setting made by hand (+0x2C sharpness and saturation, +0x46D, +0x48B: measured in the emulator). The
raw data of the NEF do not change; its metadata state the sharpness and the saturation applied.

Active preset = optimization mode of the record (`(+0x2D & 0x3F) >> 2`, copied from 0x83CED225 by
FUN_0004793a): 1 Hasselblad, 2 Chrome, 3 Positive, 4 Tri-X, 6 HP5; 0 Nikon and 5 Custom keep
the factory rendering. Only in P, S, A, M (`+0x5A >> 4` < 4) and on the normal path of the matrices
(`_DAT_83eb3d3c` = 0). Balance index = Nikon matrix of THIS photo (0 to 17) modulo 6, read in the
record, +0x4FE: `image_parametres` stores `_DAT_83eb3ab4` there right after `couleur_chargerMatrice`
(FUN_0031b362), in the record block +0x498 that it points to with `_DAT_83eb3a48`. Not the global itself:
`FUN_0004b168` skips `image_parametres` when the record already has its parameters (burst, paths of
task 16), and the global can then come from another photo (critical review, October 2026).

Recipes: recettes/v1/<name>.json, keys `matrices` (6 × 9 integers, scale 512, order of the ROM:
row by row), `courbe` (4,096 integers 0..4095, input = 12-bit linear signal), `secteurs`
(6 × 64 integers: tables 1 to 4 of 16 sectors, neutral = 256, 0, 0, 256), optional `ycc` (9 integers,
scale 256), `nettete` (sharpness: 0 Auto, 1 Normal, 2 Low, 3 Medium low, 4 Medium high,
5 High, 6 None; default 4) and `saturation` (0 Auto, 1 Normal, 2 Moderate, 3 Enhanced; default 1).
A missing recipe is replaced with clearly visible test data (marked
"test" in the patch).

  preglages_v1.py construire     patchs/preglages-v1.json, and patchs/v1.json (menu-pipboy + V1)
  preglages_v1.py build          construire, then build/v1/BD400111.BIN (patch.py: CRC, sha256)
  preglages_v1.py build --sortie DIR   everything (JSON and firmware) in DIR, without touching patchs/ or build/
  … --recettes DIR               another recipe folder (empty: test data)
  preglages_v1.py asm            listing of the hook
  preglages_v1.py --self-test
"""
import argparse
import hashlib
import json
import math
import pathlib
import struct
import subprocess
import sys

ICI = pathlib.Path(__file__).resolve().parent
PROJET = ICI.parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(PROJET))

import patch as patchpy  # noqa: E402
import courbes  # noqa: E402
from pipboy import Asm, remplace, mot, PROG_OCTET, SOMBRE_OCTET  # noqa: E402

BASE = 0x40000
PATCHS = PROJET / 'patchs'
RECETTES = PROJET / 'recettes' / 'v1'

# ---------------------------------------------------------------- addresses
APPEL_TONALITE = 0x4B5B2          # LDI:32 #0x323C22,R12 in FUN_0004b41c, followed by CALL:D @R12
TONALITE = 0x323C22               # tonalite_construire(record) -> table 4,096 × 12 bits (0x83EB586C)
CODE = 0x3F3000                   # free space after the table of help texts of menu-pipboy (0x3F2905)
TABLES = 0x3F3200
EMPLACEMENTS = 0x3F3400
FIN_LIBRE = 0x400000              # glyph sheet of menu-pipboy
MATRICE_CAM = 0x40010022          # registers of the chip (CARTE §7, research §1.2)
MATRICE_YCC = 0x40010034
SECTEURS = 0x4001E400
FICHE_INDICE = 0x4FE              # record +0x4FE: copy by image_parametres of _DAT_83eb3ab4 (matrix 0..17)
CHEMIN_SPECIAL = 0x83EB3D3C       # _DAT_83eb3d3c: ≠ 0 → hard-coded matrices (no preset)
MATRICES_ROM = 0x332888           # tblMatricesCamRgb, 18 × 9 int16, scale 512
APPEL_MODES = 0x31B230            # LDI:32 #0x31ED1A,R12 in FUN_0031b22e, followed by CALL @R12 (without a slot)
MODES_SCENE = 0x31ED1A            # modesScene_reglages: sharpness, tones, color mode, saturation, hue
FICHE = 0x83EB5864                # _DAT_83eb5864: pointer to the shooting record
NETTETE = 0x83EB3D20              # _DAT_83eb3d20 (0 Auto … 4 Medium high … 6 None), read by FUN_003229ca
SATURATION = 0x83EB3D44           # _DAT_83eb3d44 (0 Auto, 1 Normal, 2 Moderate, 3 Enhanced), read by FUN_003232d8
NETTETE_DEFAUT = 4                # Medium high, for the 5 renderings (Thomas, October 2026)
SATURATION_DEFAUT = 1             # Normal: the saturation of the rendering is in its matrix and its sectors
APPEL_REINIT = 0x135678           # LDI:32 #0x138546,R12 ; CALL @R12 at the end of the reset of the custom settings
REINIT_ENVOI = 0x138546           # (FUN_00135570, "Réinitialiser" (Reset): Yes): sending of the custom settings to the A
TONS = 0x83EB3D50                 # _DAT_83eb3d50, tone compensation (0 Auto, 1 Normal, 2 Less contrast … 6 Custom)
TONS_NORMAL = 1                   # the curve and the YCbCr are replaced; what remains is 0x40010056, set to its "Normal" value

# slot: 6 matrices, 6 sector sets, YCbCr matrix, curve (values in the format of the chip)
OFF_MAT, OFF_SEC, OFF_YCC, OFF_COURBE = 0x000, 0x06C, 0x36C, 0x380
TAILLE = OFF_COURBE + 2 * 4096    # 0x2380

# (name, value of the optimization mode, accepted file names, recycled Nikon entry)
PREGLAGES = [
    ('hasselblad', 1, ('hasselblad', 'hncs'), 'Softer (SO)'),
    ('chrome', 2, ('chrome', 'classic-chrome'), 'Vivid (VI)'),
    ('positive', 3, ('positive', 'positive-film'), 'More vivid (VI+)'),
    ('trix', 4, ('tri-x', 'trix'), 'Portrait (PO)'),
    ('hp5', 6, ('hp5', 'hp5-plus'), 'Black-and-white (BW)'),
]
YCC_BT601 = [76, 151, 29, -43, -85, 128, 128, -107, -21]   # Nikon's Y row, BT.601 chroma (saturation 1)
NEUTRE_SECTEURS = [256] * 16 + [0] * 16 + [0] * 16 + [256] * 16


def signe_grandeur(v, bit):
    """Format of the chip's registers: magnitude + sign bit (0x400 for the camera matrix,
    0x200 for YCbCr and the sectors), read in tonalite_choisirNumero (FUN_000becc2 = absolute value)."""
    v = int(round(v))
    assert abs(v) < bit, f'{v} does not fit in {bit.bit_length() - 1} bits + sign'
    return (bit | -v) if v < 0 else v


def decoder_signe_grandeur(r, bit):
    return -(r & (bit - 1)) if r & bit else r


# ---------------------------------------------------------------- recipes

def matrices_rom(b, i0):
    return [list(struct.unpack('>9h', b[MATRICES_ROM + 18 * i - BASE:][:18])) for i in range(i0, i0 + 6)]


def luminance(m):
    """The three rows = the BT.601 luminance of matrix m (B&W through the matrix), sum 512."""
    l = [0.299 * m[j] + 0.587 * m[3 + j] + 0.114 * m[6 + j] for j in range(3)]
    r = [int(round(x)) for x in l]
    r[1] += 512 - sum(r)
    return r * 3


def recette_test(nom, b):
    """Clearly visible test data, as long as the real recipe does not exist."""
    c = courbes.courbes(b)
    ia, iiia = matrices_rom(b, 0), matrices_rom(b, 12)
    if nom == 'hasselblad':
        return {'matrices': ia, 'courbe': [round(4095 * (v / 4095) ** 0.7) for v in c[17]],
                'secteurs': [NEUTRE_SECTEURS] * 6, 'test': 'Nikon\'s Ia matrices, curve 17 lightened (power 0.7)'}
    if nom == 'chrome':
        inv = [-256] * 16 + [0] * 32 + [-256] * 16
        return {'matrices': iiia, 'courbe': c[17], 'secteurs': [inv] * 6,
                'test': 'IIIa matrices, curve 17, inverted sectors (chroma × −1: complementary colors)'}
    if nom == 'positive':
        return {'matrices': [m[6:9] + m[3:6] + m[0:3] for m in iiia], 'courbe': c[17],
                'secteurs': [NEUTRE_SECTEURS] * 6, 'test': 'IIIa matrices, red and blue rows swapped'}
    if nom == 'trix':
        return {'matrices': [luminance(m) for m in iiia], 'courbe': c[20], 'secteurs': [NEUTRE_SECTEURS] * 6,
                'test': 'B&W through the matrix (3 rows = luminance), curve 20 (more contrast)'}
    if nom == 'hp5':
        return {'matrices': [luminance(m) for m in iiia], 'courbe': c[0x32], 'secteurs': [NEUTRE_SECTEURS] * 6,
                'test': 'B&W through the matrix, curve 0x32 (Normal of Nikon\'s B&W set)'}
    raise KeyError(nom)


def charger_recette(nom, fichiers, b, dossier=RECETTES):
    for f in fichiers:
        p = dossier / f'{f}.json'
        if p.exists():
            r = json.loads(p.read_text(encoding='utf-8'))
            r['source'] = str(p.relative_to(PROJET)) if p.is_relative_to(PROJET) else str(p)
            return r
    r = recette_test(nom, b)
    r['source'] = 'test'
    return r


def verifier_recette(nom, r):
    m, c, s = r['matrices'], r['courbe'], r['secteurs']
    assert len(m) == 6 and all(len(x) == 9 for x in m), f'{nom} : matrices = 6 × 9'
    assert len(c) == 4096, f'{nom}: courbe = 4,096 values'
    assert len(s) == 6 and all(len(x) == 64 for x in s), f'{nom}: secteurs = 6 × 64'
    y = r.get('ycc', YCC_BT601)
    assert len(y) == 9, f'{nom}: ycc = 9 values'
    avert = []
    for k, x in enumerate(m):
        for i in range(3):
            if abs(sum(x[3 * i:3 * i + 3]) - 512) > 8:
                avert.append(f'{nom}: matrix {k}, row {i} is {sum(x[3 * i:3 * i + 3])} (512 = white kept)')
    assert 0 <= r.get('nettete', NETTETE_DEFAUT) <= 6, f'{nom}: nettete from 0 to 6'
    assert 0 <= r.get('saturation', SATURATION_DEFAUT) <= 3, f'{nom}: saturation from 0 to 3'
    if any(not 0 <= v <= 4095 for v in c):
        avert.append(f'{nom}: curve outside 0..4095, clipped')
    return avert


def emplacement_octets(r):
    out = bytearray()
    for x in r['matrices']:
        out += struct.pack('>9H', *(signe_grandeur(v, 0x400) for v in x))
    assert len(out) == OFF_SEC
    for x in r['secteurs']:
        out += struct.pack('>64H', *(signe_grandeur(v, 0x200) for v in x))
    assert len(out) == OFF_YCC
    out += struct.pack('>9H', *(signe_grandeur(v, 0x200) for v in r.get('ycc', YCC_BT601)))
    out += b'\x00' * (OFF_COURBE - len(out))
    out += struct.pack('>4096H', *(max(0, min(4095, int(round(v)))) for v in r['courbe']))
    assert len(out) == TAILLE
    return bytes(out)


# ---------------------------------------------------------------- code

class AsmV1(Asm):
    def add2(self, i, ri):
        assert -16 <= i < 0
        self._w(0xA500 | (i & 0xF) << 4 | ri)

    def copie16(self, n, src, dst, cpt, tmp, etiquette):
        """n halfwords from @src to @dst (src and dst advance; loop without a delay slot)."""
        self.ldi8(n, cpt)
        self.label(etiquette)
        self.lduh(src, tmp)
        self.sth(tmp, dst)
        self.addi(2, src)
        self.addi(2, dst)
        self.add2(-1, cpt)
        self.b('ne', etiquette)


def code_crochet():
    """preglage_crochet(R4 = record): replaces the call to tonalite_construire in FUN_0004b41c.
    Registers: R0-R7, R12, R13 free (Fujitsu convention, already overwritten by tonalite_construire);
    R8 saved and restored; R4 = tone table returned (Nikon's or that of the preset)."""
    s = AsmV1(CODE)
    s.label('preglage_crochet')
    s.push_rp()
    s.push(8)
    s.mov(4, 8)                          # R8 = shooting record
    s.appel(TONALITE)                    # tonalite_construire(record): R4 = Nikon's table
    s.ldi8(0x5A, 13)                     # P, S, A, M only (high nibble of +0x5A < 4)
    s.ldub13(8, 0)
    s.lsr(4, 0)
    s.cmpi(4, 0)
    s.b('ge', 'fin')
    s.ldi32(CHEMIN_SPECIAL, 1)           # Nikon's hard-coded matrices: left alone
    s.ld(1, 1)
    s.cmpi(0, 1)
    s.b('ne', 'fin')
    s.ldi8(0x2D, 13)                     # optimization mode (bits 2-5 of +0x2D)
    s.ldub13(8, 0)
    s.lsr(2, 0)
    s.ldi8(0xF, 1)
    s.and_(1, 0)
    s.ldi32('tbl_emplacement', 1)
    s.add(0, 1)
    s.ldub(1, 0)                         # R0 = slot 0..4, 0xFF = Nikon rendering
    s.cmpi(5, 0)
    s.b('ge', 'fin')
    s.ldi20(FICHE_INDICE, 13)            # Nikon matrix of this photo (0..17), stored in its record
    s.ldub13(8, 1)
    s.ldi8(18, 2)
    s.cmp(2, 1)
    s.b('nc', 'fin')                     # ≥ 18 (unsigned): unexpected value, Nikon rendering
    s.ldi32('tbl_k', 2)
    s.add(1, 2)
    s.ldub(2, 1)                         # R1 = k (0..5)
    s.ldi32('tbl_base', 2)
    s.lsl(2, 0)
    s.add(0, 2)
    s.ld(2, 2)                           # R2 = start of the slot
    s.mov(1, 3)                          # camera matrix: R2 + 18 k
    s.lsl(4, 3)
    s.mov(1, 5)
    s.lsl(1, 5)
    s.add(5, 3)
    s.add(2, 3)
    s.ldi32(MATRICE_CAM, 5)
    s.copie16(9, 3, 5, 6, 0, 'copie_matrice')
    s.mov(1, 3)                          # sectors: R2 + 0x6C + 128 k, 64 values at once
    s.lsl(7, 3)
    s.add(2, 3)
    s.ldi8(OFF_SEC, 5)
    s.add(5, 3)
    s.ldi32(SECTEURS, 5)
    s.copie16(64, 3, 5, 6, 0, 'copie_secteurs')
    s.ldi32(OFF_YCC, 3)                  # YCbCr matrix of the slot
    s.add(2, 3)
    s.ldi32(MATRICE_YCC, 5)
    s.copie16(9, 3, 5, 6, 0, 'copie_ycc')
    s.ldi32(OFF_COURBE, 4)               # curve of the slot: Nikon copies it into the 3 tables
    s.add(2, 4)
    s.label('fin')
    s.pop(8)
    s.pop_rp()
    s.ret()

    # preglage_reglages: replaces the call to modesScene_reglages in FUN_0031b22e (which sets R4 = 1
    # after the return). R0-R2, R12, R13 used, nothing to save other than RP.
    s.label('preglage_reglages')
    s.push_rp()
    s.appel(MODES_SCENE)                 # settings of the Nikon preset, as in the original
    s.ldi32(FICHE, 1)
    s.ld(1, 1)                           # R1 = shooting record
    s.ldi8(0x5A, 13)                     # P, S, A, M only
    s.ldub13(1, 0)
    s.lsr(4, 0)
    s.cmpi(4, 0)
    s.b('ge', 'fin_reglages')
    s.ldi32(CHEMIN_SPECIAL, 2)           # same condition as preglage_crochet (set by modesScene_reglages)
    s.ld(2, 2)
    s.cmpi(0, 2)
    s.b('ne', 'fin_reglages')
    s.ldi8(0x2D, 13)                     # optimization mode → slot
    s.ldub13(1, 0)
    s.lsr(2, 0)
    s.ldi8(0xF, 2)
    s.and_(2, 0)
    s.ldi32('tbl_emplacement', 2)
    s.add(0, 2)
    s.ldub(2, 0)
    s.cmpi(5, 0)
    s.b('ge', 'fin_reglages')
    s.lsl(2, 0)                          # tbl_reglages: 4 bytes per slot (sharpness, saturation, tones, 0)
    s.ldi32('tbl_reglages', 2)
    s.add(0, 2)
    s.ldub(2, 0)
    s.ldi32(NETTETE, 1)
    s.st(0, 1)
    s.addi(1, 2)
    s.ldub(2, 0)
    s.ldi32(SATURATION, 1)
    s.st(0, 1)
    s.addi(1, 2)
    s.ldub(2, 0)
    s.ldi32(TONS, 1)
    s.st(0, 1)
    s.label('fin_reglages')
    s.pop_rp()
    s.ret()

    # preglage_reinit: "Réinitialiser" (Reset) (custom settings, Yes) also sets Programme back to Standard and Si trop
    # sombre (if too dark) to its starting value (0, lower the shutter speed), as at the first startup. Replaces the
    # second call to 0x138546 of FUN_00135570 (without a slot); R4-R7 go through as they are, R0 and R12 free.
    s.label('preglage_reinit')
    s.push_rp()
    s.appel(REINIT_ENVOI)
    s.ldi32(PROG_OCTET, 12)
    s.ldi8(0, 0)
    s.stb(0, 12)
    assert SOMBRE_OCTET == PROG_OCTET + 1
    s.addi(1, 12)
    s.stb(0, 12)
    s.pop_rp()
    s.ret()
    return s


def tables_octets(reglages=None):
    """reglages: [(sharpness, saturation)] per slot (default: Medium high, Normal); Normal tones
    for all (TONS_NORMAL), 4th byte zero."""
    reglages = reglages or [(NETTETE_DEFAUT, SATURATION_DEFAUT)] * len(PREGLAGES)
    emp = bytearray([0xFF] * 16)
    for k, (_, mode, _, _) in enumerate(PREGLAGES):
        emp[mode] = k
    t = b'PREGLAGES-V1\0\0\0\0' + bytes(emp)
    t += bytes(i % 6 for i in range(18)) + b'\0\0'
    t += b''.join(struct.pack('>I', EMPLACEMENTS + k * TAILLE) for k in range(len(PREGLAGES)))
    t += b''.join(bytes([n, sat, TONS_NORMAL, 0]) for n, sat in reglages)
    return t


def adresses_tables(code):
    """The tbl_* labels are placed in TABLES; the code refers to them with LDI:32."""
    return {'tbl_emplacement': TABLES + 16, 'tbl_k': TABLES + 32, 'tbl_base': TABLES + 52,
            'tbl_reglages': TABLES + 72}


def assembler():
    s = code_crochet()
    s.labels.update(adresses_tables(s))
    return s, s.octets()


# ---------------------------------------------------------------- patchs

def bloc(b, a, neuf, texte):
    off = a - BASE
    avant = b[off:off + len(neuf)]
    assert avant == b'\xff' * len(neuf), f'place {a:#x} occupied'
    return {'offset': hex(off), 'avant': {'hex': avant.hex()}, 'apres': {'hex': neuf.hex()}, 'texte': texte}


def construire_patchs(b, dossier=RECETTES):
    s, code = assembler()
    assert CODE + len(code) <= TABLES
    assert EMPLACEMENTS + len(PREGLAGES) * TAILLE <= FIN_LIBRE
    recettes = [charger_recette(nom, fichiers, b, dossier) for nom, _, fichiers, _ in PREGLAGES]
    reglages = [(r.get('nettete', NETTETE_DEFAUT), r.get('saturation', SATURATION_DEFAUT)) for r in recettes]
    tab = tables_octets(reglages)
    assert TABLES + len(tab) <= EMPLACEMENTS
    patchs = [
        remplace(b, APPEL_TONALITE, bytes.fromhex('9f8c00323c22'), bytes.fromhex('9f8c') + struct.pack('>I', CODE),
                 f'FUN_0004b41c: LDI:32 #0x323C22 (tonalite_construire) → #{CODE:#x} (preglage_crochet), '
                 'instruction and delay slot unchanged'),
        remplace(b, APPEL_MODES, bytes.fromhex('9f8c0031ed1a'),
                 bytes.fromhex('9f8c') + struct.pack('>I', s.labels['preglage_reglages']),
                 f'FUN_0031b22e: LDI:32 #0x31ED1A (modesScene_reglages) → #{s.labels["preglage_reglages"]:#x} '
                 '(preglage_reglages: sharpness, saturation and tones of the 5 renderings), CALL @R12 without a slot, unchanged'),
        remplace(b, APPEL_REINIT, bytes.fromhex('9f8c00138546'),
                 bytes.fromhex('9f8c') + struct.pack('>I', s.labels['preglage_reinit']),
                 f'FUN_00135570 (Réinitialiser = Reset): LDI:32 #0x138546 → #{s.labels["preglage_reinit"]:#x} (preglage_reinit: '
                 'Programme and Si trop sombre set back to 0), CALL @R12 without a slot, unchanged'),
        bloc(b, CODE, code, f'preglage_crochet, preglage_reglages and preglage_reinit ({len(code)} bytes): matrix, YCbCr, sectors '
                            'and curve of the active preset; its sharpness, its saturation, Normal tones'),
        bloc(b, TABLES, tab, 'tables of the hook: signature, optimization mode → slot, index → balance, '
                             'addresses of the 5 slots, sharpness, saturation and tones of each'),
    ]
    sources, avert = {}, []
    for k, ((nom, mode, fichiers, nikon), r) in enumerate(zip(PREGLAGES, recettes)):
        avert += verifier_recette(nom, r)
        sources[nom] = r['source'] if r['source'] != 'test' else 'test: ' + r['test']
        patchs.append(bloc(b, EMPLACEMENTS + k * TAILLE, emplacement_octets(r),
                           f'slot {k} " {nom}" (mode {mode}, formerly {nikon}): 6 matrices, 6 sector sets, '
                           f'YCbCr, curve; sharpness {reglages[k][0]}, saturation {reglages[k][1]} ; '
                           f'source {sources[nom]}'))
    return patchs, sources, avert


def construire(ecrire=True, dossier=RECETTES, sortie=None):
    """sortie: folder in which to write the JSON files (default patchs/)."""
    cible = pathlib.Path(sortie) if sortie else PATCHS
    orig = bytes(patchpy.charger_original())
    patchs, sources, avert = construire_patchs(orig, dossier)
    pip = json.loads((PATCHS / 'menu-pipboy.json').read_text(encoding='utf-8'))['patchs']
    tout = pip + patchs
    patchpy.appliquer(bytearray(orig), tout)       # neither an overlap nor a wrong original byte
    doc_v1 = {'description': 'V1 presets (outils/preglages_v1.py): hook in FUN_0004b41c, 5 renderings '
                             '(matrices per balance, curve, sectors, YCbCr). Sources: '
                             + ' ; '.join(f'{n} = {s}' for n, s in sources.items()), 'patchs': patchs}
    doc_tout = {'description': 'V1: Pip-Boy menu (menu-pipboy.json) + V1 presets (preglages-v1.json).',
                'patchs': tout}
    for a in avert:
        print('warning:', a)
    if ecrire:
        for nom, doc in (('preglages-v1', doc_v1), ('v1', doc_tout)):
            cible.mkdir(parents=True, exist_ok=True)
            (cible / f'{nom}.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
            print(f'{cible / nom}.json: {len(doc["patchs"])} patches')
        for n, s in sources.items():
            print(f'  {n:<11} {s}')
    return doc_v1, doc_tout


def build(sortie=None, dossier=RECETTES):
    """sortie: single folder for the JSON files and the firmware (default: patchs/ and build/v1/)."""
    construire(dossier=dossier, sortie=sortie)
    json_v1 = (pathlib.Path(sortie) if sortie else PATCHS) / 'v1.json'
    sortie = pathlib.Path(sortie) if sortie else PROJET / 'build' / 'v1'
    r = subprocess.run([sys.executable, str(PROJET / 'patch.py'), str(json_v1), '--sortie', str(sortie)],
                       capture_output=True, text=True)
    print(r.stdout + r.stderr, end='')
    if r.returncode:
        return r.returncode
    f = sortie / 'BD400111.BIN'
    d = f.read_bytes()
    assert len(d) == 0x3D0000 and patchpy.crc16_xmodem(d) == 0, 'wrong size or CRC'
    print(f'check: size 0x3D0000, CRC of the whole file = 0 (as maj_executer verifies it)')
    if json_v1 == PATCHS / 'v1.json':
        return repli() or programmes()
    return 0


V5 = PROJET / 'build' / 'V5'
V5_A = V5 / '1-en-premier-processeur-A'     # Thomas's A 1.12 (CONFIG (Setup) › Firmware version: A 1.12, B 1.11)
V5_B = V5 / '2-ensuite-processeur-B'
LISEZMOI_V5 = """V5: real Programmes (on screen: Sujet rapide = fast subject, Portrait, Street, Profondeur = depth of field,
Piqué max = maximum sharpness), in P only.
Two flashes, in order, each with a card that contains only this file, at the root:
  1. 1-en-premier-processeur-A/AD400112.BIN: update of the A (the camera must work as before afterwards:
     take a photo in P before going on);
  2. 2-ensuite-processeur-B/BD400111.BIN: update of the B (V4 menus + Programme sent to the A).
Battery full. Do not switch off during an update.
Back to Nikon: choose Programme › Standard, then flash firmware/AD400112.bin and firmware/BD400111.bin.
"""


def programmes():
    """build/V5/: the pair to flash for Programme to act, in order: the patched A 1.12
    (patchs/a-programmes-112.json, outils/programmes_a.py), then the B of V4 + step 9
    (patchs/pipboy-9-programme-a.json)."""
    v1 = json.loads((PATCHS / 'v1.json').read_text(encoding='utf-8'))
    e9 = json.loads((PATCHS / 'pipboy-9-programme-a.json').read_text(encoding='utf-8'))
    doc = {'description': 'V5: V4 + step 9 (Programme sent to the A, in P); to be flashed after the A of the V5 (V5/1-en-premier-processeur-A/)',
           'patchs': v1['patchs'] + e9['patchs']}
    (PATCHS / 'v5-programmes.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    code = 0
    for j, dest in (('a-programmes-112.json', V5_A), ('v5-programmes.json', V5_B)):
        r = subprocess.run([sys.executable, str(PROJET / 'patch.py'), str(PATCHS / j), '--sortie', str(dest)],
                           capture_output=True, text=True)
        print(r.stdout + r.stderr, end='')
        code |= r.returncode
    (V5 / 'LISEZMOI.txt').write_text(LISEZMOI_V5, encoding='utf-8')
    return code


def repli():
    """patchs/v1-sans-bandeau.json and build/v1-sans-bandeau/: the V1 without the banner of tabs (step 5) and
    the navigation that assumes it (step 7), without an overlap."""
    v1 = json.loads((PATCHS / 'v1.json').read_text(encoding='utf-8'))
    cle = lambda p: (p['offset'], p['apres']['hex'])
    retires = {cle(p) for nom in ('pipboy-5-onglets', 'pipboy-7-navigation')
               for p in json.loads((PATCHS / f'{nom}.json').read_text(encoding='utf-8'))['patchs']}
    doc = {'description': "V1 without the banner of tabs (patchs/v1.json minus patchs/pipboy-5-onglets.json and "
                          "pipboy-7-navigation.json): fallback firmware",
           'patchs': [p for p in v1['patchs'] if cle(p) not in retires]}
    (PATCHS / 'v1-sans-bandeau.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    r = subprocess.run([sys.executable, str(PROJET / 'patch.py'), str(PATCHS / 'v1-sans-bandeau.json'), '--sortie',
                        str(PROJET / 'build' / 'v1-sans-bandeau')], capture_output=True, text=True)
    print(r.stdout + r.stderr, end='')
    return r.returncode


# ---------------------------------------------------------------- self-test

def self_test():
    assert signe_grandeur(-446, 0x400) == 0x5BE and signe_grandeur(928, 0x400) == 0x3A0   # seen in the emulator
    assert signe_grandeur(-54, 0x200) == 0x236 and decoder_signe_grandeur(0x236, 0x200) == -54
    for bit in (0x200, 0x400):
        assert all(decoder_signe_grandeur(signe_grandeur(v, bit), bit) == v for v in range(-bit + 1, bit))
    orig = bytes(patchpy.charger_original())
    s, code = assembler()
    # the original LDI:32 and its slot: CALL:D @R12 then MOV R10,R4
    assert mot(orig, APPEL_TONALITE, 10).hex() == '9f8c00323c229f1c8ba4'
    # the call to modesScene_reglages: CALL @R12 without a slot, then LD @R15+,RP and LDI:8 #1,R4
    assert mot(orig, APPEL_MODES, 12).hex() == '9f8c0031ed1a971c0781c014'
    # the second sending to the A of the reset of the custom settings: CALL @R12 without a slot
    assert mot(orig, APPEL_REINIT, 8).hex() == '9f8c00138546971c'
    # no jump instruction in the added code uses a delay slot (:D forms absent)
    mots = [struct.unpack('>H', code[i:i + 2])[0] for i in range(0, len(code), 2)]
    assert not any(m in (0x9F0C, 0x9F1C, 0x9F20) or (m & 0xF000) == 0xF000 or (m & 0xF800) == 0xD800 for m in mots)
    vide = pathlib.Path('/nonexistent-recettes')
    patchs, sources, _ = construire_patchs(orig, vide)
    assert all(v.startswith('test') for v in sources.values())
    b = bytes(patchpy.appliquer(bytearray(orig), patchs))
    assert struct.unpack('>I', b[APPEL_TONALITE + 2 - BASE:][:4])[0] == CODE
    assert struct.unpack('>I', b[APPEL_MODES + 2 - BASE:][:4])[0] == s.labels['preglage_reglages']
    assert struct.unpack('>I', b[APPEL_REINIT + 2 - BASE:][:4])[0] == s.labels['preglage_reinit']
    assert b[TABLES + 72 - BASE:TABLES + 92 - BASE] == bytes([NETTETE_DEFAUT, SATURATION_DEFAUT, TONS_NORMAL, 0] * 5)
    t = b[TABLES + 16 - BASE:TABLES + 32 - BASE]
    assert [t[m] for _, m, _, _ in PREGLAGES] == [0, 1, 2, 3, 4] and t[0] == t[5] == 0xFF
    # test Tri-X: three identical rows, sum 512 → gray
    e = EMPLACEMENTS + 3 * TAILLE
    m = [decoder_signe_grandeur(v, 0x400) for v in struct.unpack('>9H', b[e - BASE:][:18])]
    assert m[0:3] == m[3:6] == m[6:9] and sum(m[0:3]) == 512
    c = courbes.courbes(orig)
    assert list(struct.unpack('>4096H', b[e + OFF_COURBE - BASE:][:8192])) == c[20]
    assert EMPLACEMENTS + len(PREGLAGES) * TAILLE <= FIN_LIBRE
    print(f'self-test OK: hook {len(code)} bytes at {CODE:#x}, 5 slots of {TAILLE:#x} bytes '
          f'({EMPLACEMENTS:#x}–{EMPLACEMENTS + 5 * TAILLE:#x})')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', nargs='?', choices=['construire', 'build', 'asm'])
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--sortie', help='build: folder of the JSON files and the firmware (outside patchs/ and build/)')
    ap.add_argument('--recettes', type=pathlib.Path, default=RECETTES,
                    help='recipe folder (default recettes/v1; empty folder = test data)')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.action == 'construire':
        construire(dossier=a.recettes, sortie=a.sortie)
    elif a.action == 'build':
        return build(a.sortie, a.recettes)
    elif a.action == 'asm':
        s, code = assembler()
        for k, v in sorted(s.labels.items(), key=lambda t: t[1]):
            print(f'{v:#08x} {k}')
        print(code.hex())
    else:
        ap.print_help()


if __name__ == '__main__':
    sys.exit(main())
