#!/usr/bin/env python3
"""Builds a modified B (or A) firmware for the Nikon D40 (or the D200, "firmware": "D200B"), ready to flash.

Starts from Nikon's official firmware stored in d40/firmware/ (BD400111.bin, AD400111.bin or AD400112.bin, verified
by its sha256; `fabriquer_v5.py` stores it there), applies the patches (replacements of equal length, original
bytes verified), recomputes the CRC16 XMODEM of the last 2 bytes and writes BD400111.BIN (or AD4001xx.BIN).
The offsets are those of the file (address - 0x40000 for the B, address - 0xC0000 for the A).

    python3 d40/patch.py d40/patchs/pipboy-menus.json            # writes d40/build/BD400111.BIN
    python3 d40/patch.py d40/patchs/pipboy-menus.json --sortie "/Volumes/NIKON D40"
    python3 d40/patch.py d200/patchs/d200-v2.json --sortie <folder>   # D200: B2000201.BIN (default: d200/build/)
    python3 d40/patch.py --self-test

Format of a patch:
    {"offset": "0x2722d8", "avant": {"sha256": "…", "longueur": 18}, "apres": "PIP-BOY 3000"}
"avant" (before) describes the bytes of the official firmware at that place. In this repository, it is given by its
sha256 checksum and its length: the patch is verified on Nikon's firmware without containing a single byte of it. The
tools that build patches (outils/pipboy.py…), for their part, write the bytes in clear (ASCII text, or
{"hex": "..."}): both forms are accepted.
"apres" (after), if shorter, is padded with spaces: the strings of the firmware have no terminator, their
length is set elsewhere.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
FIRMWARE = Path(os.environ.get('D40_FIRMWARE', ICI / 'firmware'))
# D200 2.01: official Nikon package F-D200-V201W.exe, opened with `unar` (folder D200Update/), B2000201.bin and
# A2000201.bin stored here (where d200/outils/d200_simulateur.py also looks for them)
FIRMWARE_D200 = Path(os.environ.get('D200_FIRMWARE', Path.home() / 'Library/Caches/retro-ingenierie-boitiers/firmware/d200-201'))
# the camera looks for BD40????.BIN then AD40????.BIN at the root of the card (CARTE.md §3)
ORIGINAUX = {
    "B": (FIRMWARE / "BD400111.bin",
          "b9df48d461e875dce4ba84da88164af170dfc48ad9f7674859623bad0401032e", "BD400111.BIN"),
    "A": (FIRMWARE / "AD400111.bin",
          "ff96a874d3a22f9c18c610bd5bf55f4e6a53603c865fdb8e913a1d53591db5c9", "AD400111.BIN"),
    # A firmware 1.12 (Nikon's last update, A only): "firmware": "A112" in the JSON
    "A112": (FIRMWARE / "AD400112.bin",
             "0cc92921d6b2ad5d5cfa070abeebdd9aaca224d326e42a26339e3ac384270394", "AD400112.BIN"),
    # D200 2.01: "firmware": "D200B" or "D200A"; offsets = address - 0x50000 for the B; the camera looks for
    # B200????.BIN and A200????.BIN (d200/recherche/d200-firmware-image.md)
    "D200B": (FIRMWARE_D200 / "B2000201.bin",
              "b7cee24dd2034645337cca500109d2ce987bee4ba8bfb521c3285c623f3407d1", "B2000201.BIN"),
    "D200A": (FIRMWARE_D200 / "A2000201.bin",
              "7143a2a9c2cd62ac46585d1e1703fc4fddadb2487a4ac80f213b1fa769689f58", "A2000201.BIN"),
}

_TABLE = []
for _i in range(256):
    _c = _i << 8
    for _ in range(8):
        _c = ((_c << 1) ^ 0x1021) & 0xFFFF if _c & 0x8000 else (_c << 1) & 0xFFFF
    _TABLE.append(_c)


def crc16_xmodem(data):
    crc = 0
    for b in data:
        crc = ((crc << 8) & 0xFFFF) ^ _TABLE[((crc >> 8) ^ b) & 0xFF]
    return crc


def octets(champ, valeur):
    if isinstance(valeur, dict) and "hex" in valeur:
        return bytes.fromhex(valeur["hex"])
    if isinstance(valeur, str):
        return valeur.encode("ascii")
    sys.exit(f"{champ}: ASCII text or {{\"hex\": \"...\"}} expected, not {valeur!r}")


def longueur_avant(avant):
    return avant["longueur"] if isinstance(avant, dict) and "sha256" in avant else len(octets("avant", avant))


def avant_conforme(data, off, avant):
    """Are the bytes of the firmware at `off` those the patch expects?"""
    n = longueur_avant(avant)
    vus = bytes(data[off:off + n])
    if isinstance(avant, dict) and "sha256" in avant:
        return len(vus) == n and hashlib.sha256(vus).hexdigest() == avant["sha256"]
    return vus == octets("avant", avant)


def charger_original(firmware="B"):
    chemin, sha, _ = ORIGINAUX[firmware]
    if not chemin.is_file():
        if firmware.startswith("D200"):
            sys.exit(f"{chemin} missing: download F-D200-V201W.exe from Nikon, open it with unar and store "
                     f"{chemin.name} in {chemin.parent} (or D200_FIRMWARE)")
        sys.exit(f"{chemin} missing: download the official firmware from Nikon, then python3 d40/fabriquer_v5.py "
                 "(see d40/README.md)")
    data = chemin.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        sys.exit(f"{chemin} is not the firmware {firmware} expected as the original (different sha256)")
    if crc16_xmodem(data[:-2]) != int.from_bytes(data[-2:], "big"):
        sys.exit("CRC of the original inconsistent: the CRC computation is wrong")
    return bytearray(data)


def appliquer(data, patchs):
    for n, p in enumerate(patchs, 1):
        off = int(p["offset"], 16)
        lg = longueur_avant(p["avant"])
        apres = octets("apres", p["apres"])
        if len(apres) > lg:
            sys.exit(f"patch {n}: \"apres\" ({len(apres)} bytes) longer than \"avant\" ({lg})")
        apres = apres.ljust(lg, b" ")
        if off + lg > len(data) - 2:
            sys.exit(f"patch {n}: runs over into the final CRC")
        if not avant_conforme(data, off, p["avant"]):
            sys.exit(f"patch {n} : à {hex(off)}, the bytes are not those of the expected original firmware "
                     "(another version, or patch already applied?)")
        data[off:off + lg] = apres
    data[-2:] = crc16_xmodem(data[:-2]).to_bytes(2, "big")
    return data


# D200 B (d200/recherche/d200-firmware-image.md §6): ranges that the flasher rewrites, and areas never to touch (update
# chain, flasher and its tables, signature and version pointers). A patch anywhere other than in the rewritten
# ranges would not be flashed; a patch in a forbidden area can prevent any later update.
D200_ECRITS = [(0x050000, 0x0EFFFF), (0x120000, 0x1CFFFF), (0x200000, 0x40FFFF)]
D200_INTERDITS = [(0xEFBF0, 0xEFFFF, "signature and version pointers, vectors"),
                  (0x9A680, 0x9B14A, "update chain"), (0x54552, 0x54751, "CRC16 of the update"),
                  (0x15D284, 0x15D483, "CRC16 table"), (0x15C72C, 0x15CA63, "flasheur"),
                  (0x15387C, 0x15390B, "flasher tables"), (0x15E008, 0x15E107, "commands to the A processor"),
                  (0x16C760, 0x16C85F, "update chain (data)"), (0x16CB18, 0x16CC17, "update chain (data)")]


def secteur_d200(a):
    """Flash sector of the address: 8 KB in 0x3F0000-0x3FFFFF (boot sectors at the top), 64 KB elsewhere."""
    taille = 0x2000 if 0x3F0000 <= a < 0x400000 else 0x10000
    return a - a % taille, taille


def controler_d200(patchs, orig=None):
    for n, p in enumerate(patchs, 1):
        a = int(p["offset"], 16) + 0x50000
        b = a + longueur_avant(p["avant"]) - 1
        if not any(lo <= a and b <= hi for lo, hi in D200_ECRITS):
            sys.exit(f"patch {n} ({hex(a)}-{hex(b)}): outside the ranges rewritten by the D200 update")
        # A sector without a single Nikon byte has never been programmed by an official update: it may be
        # write-protected, and the flasher would fail after having erased the main code
        # (d200/recherche/d200-v2-relecture.md).
        s = a - a % 0x2000 if orig is not None else None
        while orig is not None and s <= b:
            s, taille = secteur_d200(s)
            if all(x == 0xFF for x in orig[s - 0x50000:s - 0x50000 + taille]):
                sys.exit(f"patch {n} ({hex(a)}-{hex(b)}): sector {hex(s)} without a single Nikon byte, never programmed")
            s += taille
        for lo, hi, quoi in D200_INTERDITS:
            if a <= hi and b >= lo:
                sys.exit(f"patch {n} ({hex(a)}-{hex(b)}): touches {quoi} ({hex(lo)}-{hex(hi)}), forbidden")


def differences(a, b):
    return sum(1 for x, y in zip(a, b) if x != y)


def self_test():
    orig = bytes(charger_original())
    nul = appliquer(bytearray(orig), [])
    assert bytes(nul) == orig, "without a patch, the file must come out identical"
    p = [{"offset": "0x2722d8", "avant": "MENU CONFIGURATION", "apres": "TEST"}]
    mod = appliquer(bytearray(orig), p)
    assert mod[0x2722d8:0x2722d8 + 18] == b"TEST" + b" " * 14
    assert crc16_xmodem(mod[:-2]) == int.from_bytes(mod[-2:], "big")
    assert differences(orig[:-2], mod[:-2]) <= 18
    # same patch, original bytes given by their checksum
    h = {"sha256": hashlib.sha256(b"MENU CONFIGURATION").hexdigest(), "longueur": 18}
    assert bytes(appliquer(bytearray(orig), [dict(p[0], avant=h)])) == bytes(mod)
    for mauvais in ([{"offset": "0x2722d8", "avant": "MENU CONFIGURATIOX", "apres": "A"}],
                    [{"offset": "0x2722d8", "avant": "MENU", "apres": "TROP LONG"}],
                    [{"offset": "0x2722d9", "avant": h, "apres": "A"}]):
        try:
            appliquer(bytearray(orig), mauvais)
        except SystemExit:
            pass
        else:
            raise AssertionError(f"invalid patch accepted: {mauvais}")
    for cle in ("A", "A112", "D200B", "D200A"):
        if ORIGINAUX[cle][0].is_file():
            a = bytes(charger_original(cle))
            assert bytes(appliquer(bytearray(a), [])) == a, f"firmware {cle}: without a patch, identical file"
    for mauvais in (0xEFC00, 0x9A700, 0x15C800, 0x100000, 0x1D8000):   # D200: forbidden (3) then never flashed (2)
        try:
            controler_d200([{"offset": hex(mauvais - 0x50000), "avant": {"hex": "00"}, "apres": {"hex": "01"}}])
        except SystemExit:
            pass
        else:
            raise AssertionError(f"D200 patch at {hex(mauvais)} accepted")
    controler_d200([{"offset": hex(0x177000 - 0x50000), "avant": {"hex": "ff"}, "apres": {"hex": "00"}}])
    print("self-test OK")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("patchs", nargs="?", help="JSON patch file")
    ap.add_argument("--sortie", help="output folder (the root of the SD card is possible); default: d40/build/ or d200/build/")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.patchs:
        ap.error("patch file missing")
    doc = json.loads(Path(args.patchs).read_text(encoding="utf-8"))
    firmware = doc.get("firmware", "B")
    orig = bytes(charger_original(firmware))
    patchs = doc["patchs"]
    if firmware == "D200B":
        controler_d200(patchs, orig)
    mod = appliquer(bytearray(orig), patchs)
    sortie = Path(args.sortie) if args.sortie else (ICI.parent / "d200" / "build" if firmware.startswith("D200") else ICI / "build")
    sortie.mkdir(parents=True, exist_ok=True)
    cible = sortie / ORIGINAUX[firmware][2]
    cible.write_bytes(mod)
    print(f"{len(patchs)} patch(s), {differences(orig, mod)} bytes changed (CRC included)")
    print(f"CRC {mod[-2:].hex()} -> {cible}")
    print(f"sha256 {hashlib.sha256(mod).hexdigest()}")


if __name__ == "__main__":
    main()
