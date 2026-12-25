#!/usr/bin/env python3
"""Program lines in the D40's A processor (Programme of the Pip-Boy menu; names on screen: Sujet rapide = fast
subject, Portrait, Street, Profondeur = depth of field, Piqué max = maximum sharpness). Patch of the A firmware 1.11
(`firmware/AD400111.bin`, and 1.12), developed in the emulator of the A before any flash. Study: recherche/etude-a/,
recherche/programmes-expo-iso-auto.md.

Transport (no new exchange between the processors): the Auto ISO byte of block 0x05 (B 0x83CE974F,
A 0x3D25B: bit 7 on, bits 4-6 maximum ISO, bits 0-3 minimum shutter speed 0-7). When a Programme p (1 to 5) is
chosen, the B sends to the A, in its copy of the block only, bit 7 at 1 and the low nibble at 8 + p (9 to 13):
Auto ISO is then active in the A (the A recomputes 0x3D0BC bit 1 from bit 7 before each metering,
FUN_000c802c), with the maximum ISO set by the user. On the B side: outils/pipboy.py, step 9.

Two detours in the A, nothing at startup, nothing in the link, the update or the kernel:
  - function of P (0xC60E2): the constant of the call to the factory line (0xC60F4, LDI:20 #0xC41C2,R12)
    points to `ligne_perso`. Low nibble < 9: jump to the factory line, nothing changes. Otherwise the shutter speed
    aimed for is Ev − target Av; the rest of the function of P (shutter speed bounds, limits of the lens) and
    Auto ISO (FUN_000c471c) do the rest. An aperture floor (0x3CCB9, ×8 in 1/48 EV, set by
    expo_programme just before) keeps the target aperture: the ISO rises instead of the aperture opening;
  - minimum shutter speed of Auto ISO (expo_limiterVitesse, reading of table 0xFA876 at 0xC452A): jump to
    `vitesse_mini`, which returns Nikon's table for 0 to 7, and the shutter speed of the Programme for 9 to 13.

Code in the free space rewritten by the update (0xF2400-0xF2FFF, free in 1.11 and in 1.12; never
0xF3000-0xF3AFF, the flasher, or 0xF4000-0xF7FFF, never written). Two versions of the A: 1.11 (Thomas's
camera) and 1.12 (Nikon's last); in 1.12 the code is shifted by 0xF6 bytes, the table of minimum
shutter speeds and the variables used here are at the same addresses (only the variables 0x3E1xx move, by 0x10;
verified byte by byte at the three hook points). Units: 1/48 EV, Tv 0 = 1 s, Av 0 = f/1, Ev = Tv + Av.

  programmes_a.py construire     patchs/a-programmes.json (A 1.11) and patchs/a-programmes-112.json (A 1.12)
  programmes_a.py scenario       emulateur/scenarios/a-programmes.txt and a-programmes-112.txt (Standard compared with Nikon)
  programmes_a.py --self-test
"""
import argparse
import json
import pathlib
import struct
import sys

ICI = pathlib.Path(__file__).resolve().parent
PROJET = ICI.parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(PROJET))

import patch as patchpy  # noqa: E402
from pipboy import Asm  # noqa: E402

BASE_A = 0xC0000
CODE = 0xF2400                   # free space (0xFF) in 1.11 and in 1.12, rewritten by the update of the A
FIN_LIBRE = 0xF3000              # the flasher starts here: never run over
APPEL_LIGNE = 0xC60F4            # LDI:20 #0xC41C2,R12 ; CALL @R12 in the function of P
LIGNE_USINE = 0xC41C2            # expo_ligneProgramme
LECTURE_VMINI = 0xC452A          # 8 bytes: LDI:20 #0x3D25B,R12 ; LDUB @R12,R0 ; LDI:8 #0xF,R1
SUITE_VMINI = 0xC4546            # R4 = minimum shutter speed, used from here on
TABLE_VMINI = 0xFA876            # isoAuto_vitessesMini: 8 shutter speeds (1/125 … 1 s)

ISO_A = 0x3D25B                  # A copy of the B's Auto ISO byte (0x83CE974F)
EV = 0x3CCC2                     # Ev measured at the base ISO (1/48 EV)
OUV_MAX = 0x3D100                # maximum aperture of the lens: Av = ×4
FOCALE = 0x3D0F0                 # coded focal length: f = 5·2^(x/24) mm
PLANCHER = 0x3CCB9               # aperture floor (×8), read by FUN_000c4680

# Programmes: value of the nibble = 8 + p (p = 0x83CED24E on the B side, 0 = Standard).
# (name, target Av, floor: keep the aperture (the ISO rises first), minimum shutter speed of Auto ISO)
# Av: f/5.6 = 240, f/8 = 288, f/11 ≈ 336 (f/11.3, multiple of 8 for the floor); Tv: 1/125 = 336,
# 1/250 = 384, 1/500 = 432. "focale": 1/(focal length × 1.5) = 2·x + 140 (recherche/programmes-expo-iso-auto.md).
PROGRAMMES = {
    9: ('Sujet rapide', 0, False, 0x1B0),      # wide open (limit of the lens), ISO to hold 1/500
    10: ('Portrait', 0, False, 0x150),         # wide open, ISO to hold 1/125
    11: ('Street', 240, True, 0x180),          # f/5.6, ISO to hold 1/250
    12: ('Profondeur', 336, True, 'focale'),   # f/11, ISO to hold 1/focal length
    13: ('Piqué max', 'pique', True, 'focale'),  # wide open + 2 EV, bounded f/5.6 to f/8, ISO at 1/focal length
}
PIQUE_ECART, PIQUE_MIN, PIQUE_MAX = 96, 240, 288


VERSIONS = {   # firmware (patch.py key), shift of the code relative to 1.11, suffix of the files produced
    '1.11': ('A', 0, ''),
    '1.12': ('A112', 0xF6, '-112'),
}
RAM_3E1 = {0: 0, 0xF6: 0x10}   # in 1.12 the variables 0x3E1xx are shifted by 0x10 (the rest of the RAM is in place)


def code(dec=0):
    s = Asm(CODE)
    # --- ligne_perso: called (CALL) by the function of P instead of the factory line; returns Tv in R4.
    # R8-R11 belong to the caller; R0-R7, R12, R13 free (Fujitsu convention).
    s.label('ligne_perso')
    s.ldi(ISO_A, 12)
    s.ldub(12, 0)
    s.ldi8(0x0F, 1)
    s.and_(1, 0)                         # R0 = low nibble
    s.cmpi(9, 0)
    s.b('lt', 'usine')
    s.cmpi(14, 0)
    s.b('ge', 'usine')
    s.ldi(EV, 12)
    s.lduh(12, 4)
    s.extsh(4)                           # R4 = Ev
    s.ldi(OUV_MAX, 12)
    s.ldub(12, 2)
    s.lsl(2, 2)                          # R2 = maximum Av of the lens (wide open)
    for v, (nom, av, plancher, _) in PROGRAMMES.items():
        s.cmpi(v, 0)
        s.b('eq', f'p{v}')
    s.b('ra', 'usine')
    for v, (nom, av, plancher, _) in PROGRAMMES.items():
        s.label(f'p{v}')
        if av == 'pique':
            s.mov(2, 3)
            s.ldi(PIQUE_ECART, 1)
            s.add(1, 3)                  # R3 = maximum Av + 2 EV
            s.ldi(PIQUE_MIN, 1)
            s.cmp(1, 3)
            s.b('ge', f'p{v}_min')
            s.mov(1, 3)
            s.label(f'p{v}_min')
            s.ldi(PIQUE_MAX, 1)
            s.cmp(1, 3)
            s.b('le', f'p{v}_max')
            s.mov(1, 3)
            s.label(f'p{v}_max')
        else:
            s.ldi(av, 3)
        s.b('ra', 'plancher' if plancher else 'fin')
    # floor = max(floor set by expo_programme, target Av / 8)
    s.label('plancher')
    s.mov(3, 1)
    s.lsr(3, 1)
    s.ldi(PLANCHER, 12)
    s.ldub(12, 5)
    s.cmp(5, 1)
    s.b('le', 'fin')
    s.stb(1, 12)
    s.label('fin')
    s.sub(3, 4)                          # R4 = Ev − target Av
    s.ret()
    s.label('usine')
    s.ldi(LIGNE_USINE + dec, 12)
    s.jmp_r(12)                          # jump: the factory line returns directly to the function of P

    # --- vitesse_mini: reached by JMP from 0xC452A (expo_limiterVitesse, Auto ISO active, neither S nor M);
    # returns R4 = minimum shutter speed, then jumps to 0xC4546. Touches only R0, R1, R4, R12, R13 (like the original).
    s.align()
    s.label('vitesse_mini')
    s.ldi(ISO_A, 12)
    s.ldub(12, 0)
    s.ldi8(0x0F, 1)
    s.and_(1, 0)
    s.cmpi(8, 0)
    s.b('lt', 'vm_table')
    for v, (nom, _, _, tv) in PROGRAMMES.items():
        s.cmpi(v, 0)
        s.b('eq', f'vm{v}')
    s.ldi(0x150, 4)                      # 8, 14, 15: no Programme, 1/125 (safe value)
    s.b('ra', 'vm_retour')
    for v, (nom, _, _, tv) in PROGRAMMES.items():
        s.label(f'vm{v}')
        if tv == 'focale':
            s.ldi(FOCALE, 12)
            s.ldub(12, 4)
            s.lsl(1, 4)
            s.ldi(140, 1)
            s.add(1, 4)                  # 1/(focal length × 1.5)
        else:
            s.ldi(tv, 4)
        s.b('ra', 'vm_retour')
    s.label('vm_table')                  # original reading (0xC4534-0xC453E)
    s.ldi(TABLE_VMINI, 13)
    s.lsl(1, 0)
    s.lduh13(0, 4)
    s.extsh(4)
    s.label('vm_retour')
    s.ldi(SUITE_VMINI + dec, 12)
    s.jmp_r(12)
    return s


def mot(b, adr, n):
    return b[adr - BASE_A:adr - BASE_A + n]


def remplace(b, adr, avant, apres, texte):
    assert mot(b, adr, len(avant)) == avant, (hex(adr), mot(b, adr, len(avant)).hex(), avant.hex())
    return {'offset': hex(adr - BASE_A), 'avant': {'hex': avant.hex()}, 'apres': {'hex': apres.hex()}, 'texte': texte}


def construire_patchs(orig, dec=0):
    s = code(dec)
    c = s.octets()
    assert CODE + len(c) <= FIN_LIBRE, hex(CODE + len(c))
    assert set(mot(orig, CODE, len(c))) == {0xFF}
    ligne, vmini = s.labels['ligne_perso'], s.labels['vitesse_mini']
    assert ligne < 0x100000 and vmini < 0x100000            # reachable with LDI:20
    return [
        remplace(orig, CODE, mot(orig, CODE, len(c)), c,
                 f'ligne_perso and vitesse_mini ({len(c)} bytes, free space {CODE:#x}-{FIN_LIBRE - 1:#x})'),
        remplace(orig, APPEL_LIGNE + dec, struct.pack('>HH', 0x9BCC, (LIGNE_USINE + dec) & 0xFFFF),
                 struct.pack('>HH', 0x9B0C | (ligne >> 16) << 4, ligne & 0xFFFF),
                 'function of P: LDI:20 #0xC41C2 (factory line) → #ligne_perso, CALL @R12 unchanged'),
        remplace(orig, LECTURE_VMINI + dec, bytes.fromhex('9b3cd25b06c0c0f1'),
                 struct.pack('>HHHH', 0x9B0C | (vmini >> 16) << 4, vmini & 0xFFFF, 0x970C, 0x9FA0),
                 'expo_limiterVitesse: reading of the minimum shutter speed of Auto ISO → JMP vitesse_mini (8 bytes, '
                 'outside a delay slot; LDI:20 #vitesse_mini,R12 ; JMP @R12 ; NOP)'),
    ]


def construire(ecrire=True, version='1.11'):
    cle, dec, suffixe = VERSIONS[version]
    orig = bytes(patchpy.charger_original(cle))
    patchs = construire_patchs(orig, dec)
    doc = {'firmware': cle,
           'description': f'Program lines (Sujet rapide = fast subject, Portrait, Street, Profondeur = depth of field, Piqué max = maximum sharpness) in the A {version}, '
                          'activated by the low nibble 9 to 13 of the Auto ISO byte sent by the B (step 9 of the '
                          'Pip-Boy). Developed in the emulator of the A; flash to be decided (recherche/etude-a/).',
           'patchs': patchs}
    if ecrire:
        nom = f'a-programmes{suffixe}.json'
        (PROJET / 'patchs' / nom).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        print(f'patchs/{nom}: {len(patchs)} patches, code {len(patchs[0]["apres"]["hex"]) // 2} bytes')
    return doc


# ---------------------------------------------------------------- check scenario (emulator of the A)

OBJECTIFS = {'50 mm f/1.8': (0x50, 0x14, 0x4C), '18 mm f/3.5 (18-55 zoom)': (0x2C, 0x2B, 0x30)}
CAS_EV = (2, 6, 10, 14, 18)
CAS_VALEURS = (0xB0, 0xB9, 0xBA, 0xBB, 0xBC, 0xBD)   # Auto ISO, maximum ISO 1600; Standard then the 5 Programmes


def etat(focale, ouv, etendue, flash, valeur, ev, dec=0):
    """Pokes of a case: P, lens with a chip, ISO 200, Auto ISO active; Ev in EV → measurement cf68 (FUN_000c4064)."""
    corr = 0 if ouv >> 1 < 7 else 8 if ouv >> 1 > 12 else 4
    cf68 = ev * 48 - 8 * 0x24 + corr
    r = RAM_3E1[dec]
    return [f'poke8 0x3C3C0 0', f'poke8 0x3C3C1 {flash}', 'poke8 0x3C3C4 0', f'poke8 {0x3E1E0 + r:#x} 0', 'poke8 0x3D0E6 1',
            f'poke8 0x3D0F0 {focale:#x}', f'poke8 0x3D100 {ouv:#x}', f'poke8 0x3D0F3 {etendue:#x}', 'poke8 0x3D0B2 0',
            'poke8 0x3D105 0', f'poke8 {0x3E1EE + r:#x} 0x24', 'poke8 0x3D0BC 2', f'poke8 0x3D25B {valeur:#x}',
            f'poke16 0x3CF68 {cf68 & 0xFFFF:#x}', f'call {0xC3F84 + dec:#x}']


def cas():
    for nom, (f, o, e) in OBJECTIFS.items():
        for flash in (0, 3):
            for v in CAS_VALEURS:
                for ev in CAS_EV:
                    yield nom, f, o, e, flash, v, ev


def mesurer(firmware, dec=0):
    """Plays all the cases in the emulator of the A and returns [(ccb2, ccb4, ccbc)] (Tv/2, Av/2, ISO)."""
    import subprocess
    import tempfile
    lignes = ['run 2M']
    for _, f, o, e, flash, v, ev in cas():
        lignes += etat(f, o, e, flash, v, ev, dec) + ['peek 0x3CCB2 4', 'peek 0x3CCBC 1']
    with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False) as t:
        t.write('\n'.join(lignes) + '\n')
    r = subprocess.run([sys.executable, str(PROJET / 'emulateur' / 'd40emu.py'), 'a-scenario', t.name,
                        '--firmware-a', str(firmware)], capture_output=True, text=True)
    vals = [l.split(':')[1].split() for l in r.stdout.splitlines() if l.startswith('  3CCB2 :') or l.startswith('  3CCBC :')]
    out = []
    for i in range(0, len(vals), 2):
        b = [int(x, 16) for x in vals[i]]
        out.append((b[0] << 8 | b[1], b[2] << 8 | b[3], int(vals[i + 1][0], 16)))
    return out


def ecrire_scenario(firmware_patche, version='1.11'):
    """emulateur/scenarios/a-programmes.txt: Standard compared with Nikon's A, Programmes frozen (validated by hand
    in October 2026: target aperture, minimum shutter speed, ISO, correct exposure)."""
    cle, dec, suffixe = VERSIONS[version]
    nikon = mesurer(patchpy.ORIGINAUX[cle][0], dec)
    patche = mesurer(firmware_patche, dec)
    assert len(nikon) == len(patche) == len(list(cas()))
    l = ['# A processor: program lines (outils/programmes_a.py, patchs/a-programmes.json), complete chain',
         '# expo_programme (0xC3F84). Written by "programmes_a.py scenario": Standard (nibble 0) must return',
         '# exactly the values of Nikon\'s A; the Programmes (9 to 13) the values validated by hand.',
         '# To be played with --firmware-a on the patched A (a-verifier builds it).',
         'run 2M']
    for (nom, f, o, e, flash, v, ev), n, p in zip(cas(), nikon, patche):
        if v == 0xB0:
            assert n == p, (nom, flash, ev, n, p)        # Standard: identical to Nikon's A
        prog = PROGRAMMES.get(v & 0xF, ('Standard',))[0]
        l.append(f'# {prog}, {nom}, {"flash" if flash else "without flash"}, Ev {ev}')
        l += etat(f, o, e, flash, v, ev, dec)
        l += [f'expect16 0x3CCB2 {p[0]:#06x}', f'expect16 0x3CCB4 {p[1]:#06x}', f'expect8 0x3CCBC {p[2]:#04x}']
    nom = f'a-programmes{suffixe}.txt'
    l[3] = f'# To be played with --firmware-a on the A {version} patched (a-verifier builds it).'
    (PROJET / 'emulateur' / 'scenarios' / nom).write_text('\n'.join(l) + '\n', encoding='utf-8')
    print(f'emulateur/scenarios/{nom}: {len(nikon)} cases, of which '
          f'{sum(1 for c in cas() if c[5] == 0xB0)} Standard identical to Nikon\'s A')


def self_test():
    for version, (cle, dec, _) in VERSIONS.items():
        orig = bytes(patchpy.charger_original(cle))
        s = code(dec)
        c = s.octets()
        # no form with a delay slot in the added code (CALL:D, JMP:D, RET:D, Bcc:D)
        mots = [struct.unpack('>H', c[i:i + 2])[0] for i in range(0, len(c), 2)]
        assert not any(m in (0x9F0C, 0x9F1C, 0x9F20) or (m & 0xF000) == 0xF000 for m in mots)
        # the two hook points are those expected (and outside a delay slot)
        assert mot(orig, APPEL_LIGNE + dec, 6) == struct.pack('>HHH', 0x9BCC, (LIGNE_USINE + dec) & 0xFFFF, 0x971C)
        assert mot(orig, LECTURE_VMINI + dec - 2, 2).hex() == 'e20b'        # BEQ (without a slot) just before
        assert mot(orig, LECTURE_VMINI + dec, 16).hex() == '9b3cd25b06c0c0f182109bfda876b410'
        assert mot(orig, SUITE_VMINI + dec - 2, 2) == mot(patchpy.charger_original('A'), SUITE_VMINI - 2, 2)
        # the factory line, the function of P and expo_limiterVitesse of 1.12 are those of 1.11, shifted:
        # identical word for word, up to one address (code +0xF6, variables 0x3E1xx +0x10)
        a111 = bytes(patchpy.charger_original('A'))
        for adr, n in ((LIGNE_USINE, 0x80), (0xC60E2, 0x80), (0xC441E, 0x168)):
            x, y = mot(a111, adr, n), mot(orig, adr + dec, n)
            ecarts = {(y[i] << 8 | y[i + 1]) - (x[i] << 8 | x[i + 1]) for i in range(0, n, 2)}
            assert ecarts <= {0, dec, RAM_3E1[dec]}, (version, hex(adr), ecarts)
        b = bytes(patchpy.appliquer(bytearray(orig), construire_patchs(orig, dec)))
        assert struct.unpack('>H', b[APPEL_LIGNE + dec + 2 - BASE_A:][:2])[0] == s.labels['ligne_perso'] & 0xFFFF
        # nothing outside the three areas
        diff = [i for i in range(len(orig) - 2) if orig[i] != b[i]]
        zones = [(CODE, CODE + len(c)), (APPEL_LIGNE + dec, APPEL_LIGNE + dec + 4),
                 (LECTURE_VMINI + dec, LECTURE_VMINI + dec + 8)]
        assert all(any(lo <= i + BASE_A < hi for lo, hi in zones) for i in diff)
        print(f'self-test {version} OK: code {len(c)} bytes at {CODE:#x}, ligne_perso {s.labels["ligne_perso"]:#x}, '
              f'vitesse_mini {s.labels["vitesse_mini"]:#x}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', nargs='?', choices=['construire', 'scenario'])
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.action == 'construire':
        for v in VERSIONS:
            construire(version=v)
        return 0
    if a.action == 'scenario':
        import subprocess
        import tempfile
        for v, (cle, _, _) in VERSIONS.items():
            doc = construire(ecrire=False, version=v)
            d = pathlib.Path(tempfile.mkdtemp())
            (d / 'p.json').write_text(json.dumps(doc), encoding='utf-8')
            subprocess.run([sys.executable, str(PROJET / 'patch.py'), str(d / 'p.json'), '--sortie', str(d)], check=True,
                           capture_output=True)
            ecrire_scenario(d / patchpy.ORIGINAUX[cle][2], v)
        return 0
    ap.print_help()


if __name__ == '__main__':
    sys.exit(main())
