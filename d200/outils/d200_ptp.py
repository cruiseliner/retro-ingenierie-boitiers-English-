"""Decoding of a USB probe of the D200 (d200/outils/d200_ptp.swift): settings, ranges, custom curve.

Usage:
  python3 d200/outils/d200_ptp.py <probe folder> [path to libgphoto2's ptp.h]
Writes <folder>/releve.tsv (one setting per line) and displays the decoded custom curve.
The names come from libgphoto2 (camlibs/ptp2/ptp.h), by default in the cache of d40/outils/references.sh.
Talks to no camera. Results: d200/recherche/d200-ptp-usb.md.
"""
import os
import re
import struct
import sys

CACHE_PTP_H = os.path.expanduser("~/Library/Caches/retro-ingenierie-boitiers/libgphoto2/camlibs/ptp2/ptp.h")
# size and struct format of the simple PTP types
TYPES = {1: ("INT8", "<b"), 2: ("UINT8", "<B"), 3: ("INT16", "<h"), 4: ("UINT16", "<H"),
         5: ("INT32", "<i"), 6: ("UINT32", "<I"), 7: ("INT64", "<q"), 8: ("UINT64", "<Q")}


def noms_ptp(chemin):
    """Names of the settings according to ptp.h: standard (PTP_DPC_) and Nikon (PTP_DPC_NIKON_), the first name wins."""
    noms = {}
    if not chemin or not os.path.exists(chemin):
        return noms
    for m in re.finditer(r"#define\s+PTP_DPC_(NIKON_)?(\w+)\s+0x([0-9A-Fa-f]{4})\b", open(chemin, encoding="latin-1").read()):
        code = int(m.group(3), 16)
        nikon = bool(m.group(1))
        if (code >= 0xD000) == nikon:
            noms.setdefault(code, m.group(2))
    return noms


def valeur(d, i, t):
    """Reads a value of type t at index i; returns (value, next index)."""
    if t in TYPES:
        f = TYPES[t][1]
        return struct.unpack_from(f, d, i)[0], i + struct.calcsize(f)
    if t == 0xFFFF:  # PTP string: length in characters (u8) then UTF-16LE
        n = d[i]
        s = d[i + 1:i + 1 + 2 * n].decode("utf-16-le", "replace").rstrip("\x00")
        return s, i + 1 + 2 * n
    if t & 0x4000:  # array: u32 count then elements
        n = struct.unpack_from("<I", d, i)[0]
        i += 4
        el = []
        for _ in range(n):
            v, i = valeur(d, i, t & 0x3FFF)
            el.append(v)
        return el, i
    raise ValueError(f"type 0x{t:04x} unknown")


def lire_desc(d):
    """PTP DevicePropDesc: code, type, access, default, current, form (0 none, 1 range, 2 enumeration)."""
    code, t, acces = struct.unpack_from("<HHB", d, 0)
    defaut, i = valeur(d, 5, t)
    courant, i = valeur(d, i, t)
    forme = d[i] if i < len(d) else 0
    i += 1
    detail = None
    if forme == 1:
        mini, i = valeur(d, i, t)
        maxi, i = valeur(d, i, t)
        pas, i = valeur(d, i, t)
        detail = (mini, maxi, pas)
    elif forme == 2:
        n = struct.unpack_from("<H", d, i)[0]
        i += 2
        detail = []
        for _ in range(n):
            v, i = valeur(d, i, t)
            detail.append(v)
    nom_type = TYPES.get(t, ("STR",))[0] if t in TYPES or t == 0xFFFF else f"A{TYPES.get(t & 0x3FFF, ('?',))[0]}"
    return {"code": code, "type": nom_type, "acces": "write" if acces == 1 else "read",
            "defaut": defaut, "courant": courant, "forme": ["none", "range", "enum"][forme] if forme < 3 else str(forme),
            "detail": detail}


def texte(v):
    if isinstance(v, list):
        return "[" + " ".join(str(x) for x in v[:40]) + (" …" if len(v) > 40 else "") + "]"
    if isinstance(v, str):
        return '"' + v + '"'
    return str(v)


def courbe(d):
    """Block of 0x90C5 / 0x90C6 (0x844 bytes, firmware 2.01): 68 header bytes then 2,048 values on 8 bits.
    Header: 6 preamble bytes, then libgphoto2's structure PTPNIKONCurveData (axes, gamma, number of points,
    points). The camera uses the table only if bytes 0 and 1 are both non-zero; otherwise it takes its factory
    curve (B2000201.bin at 0x17329C). Proofs: d200/recherche/d200-ptp-usb.md."""
    ent, table = d[:68], d[68:]
    return {"taille": len(d), "entete": ent, "valide": ent[0] != 0 and ent[1] != 0, "table": table,
            "axes": tuple(ent[6:10]), "gamma": ent[10] + ent[11] / 100, "points": [tuple(ent[13 + 2 * k:15 + 2 * k]) for k in range(min(ent[12], 19))]}


def main():
    dossier = sys.argv[1]
    noms = noms_ptp(sys.argv[2] if len(sys.argv) > 2 else CACHE_PTP_H)
    lignes = ["code\tlibgphoto2 name\ttype\taccess\tcurrent\tdefault\tform\trange or values"]
    for f in sorted(os.listdir(dossier)):
        if not (f.startswith("prop_") and f.endswith(".bin")):
            continue
        p = lire_desc(open(os.path.join(dossier, f), "rb").read())
        detail = texte(list(p["detail"])) if p["forme"] == "range" else texte(p["detail"]) if p["detail"] is not None else ""
        lignes.append(f"0x{p['code']:04X}\t{noms.get(p['code'], '?')}\t{p['type']}\t{p['acces']}\t"
                      f"{texte(p['courant'])}\t{texte(p['defaut'])}\t{p['forme']}\t{detail}")
    open(os.path.join(dossier, "releve.tsv"), "w").write("\n".join(lignes) + "\n")
    print("\n".join(lignes))
    for f in sorted(os.listdir(dossier)):
        if f.startswith("courbe_") and f.endswith(".bin"):
            c = courbe(open(os.path.join(dossier, f), "rb").read())
            print(f"\n{f} : {c['taille']} bytes; header {c['entete'].hex(' ')}")
            print(f"  custom curve {'VALID (used)' if c['valide'] else 'absent: the camera takes its factory curve'}"
                  f" ; axes {c['axes']}, gamma {c['gamma']}, points {c['points']}")
            t = c["table"]
            print(f"  table: {len(t)} 8-bit values; samples every 128: {[t[i] for i in range(0, len(t), 128)]}")


if __name__ == "__main__":
    main()
