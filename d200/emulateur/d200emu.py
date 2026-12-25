#!/usr/bin/env python3
"""Emulator of the Nikon D200's processor B (firmware B 2.01): function calls, launcher.

Same FR core as the D40's emulator (d40/emulateur/d40emu.py, nikon-firmware-tools), classes specific to the D200
in d200/emulateur/java. Nothing starts up: a scenario prepares the memory, calls the firmware's functions
and verifies what they write (variables, shooting record, registers of the image chip 0x5001xxxx).

    python3 d200/emulateur/d200emu.py verifier                 # B&W, color, presets: code 0 if it conforms
    python3 d200/emulateur/d200emu.py scenario nb-origine      # scenario d200/emulateur/scenarios/nb-origine.txt
    python3 d200/emulateur/d200emu.py scenario nb-origine --firmware <B2000201.BIN>
    python3 d200/emulateur/d200emu.py patch d200/patchs/d200-nb-trix.json nb-trix   # d40/patch.py in the cache, then the scenario
    python3 d200/emulateur/d200emu.py combine preglages        # Tri-X + names + presets (COMBINE), then the scenario
    python3 d200/emulateur/d200emu.py desassembler 0xD7830 50 [--firmware ...]

Everything that is compiled or built goes into --travail (default ~/Library/Caches/d40-emulateur/d200, outside the repository).
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
PROJET = ICI.parent.parent
sys.path.insert(0, str(PROJET / 'd40' / 'emulateur'))
sys.dont_write_bytecode = True  # no __pycache__ in the synchronized folder
import d40emu  # noqa: E402  (jdk() and the nikon-firmware-tools repository, nothing else)

ORIGINAL = Path.home() / "Library/Caches/retro-ingenierie-boitiers/firmware/d200-201/B2000201.bin"
# combined firmware of "verifier": Tri-X B&W, menu names, presets (d200/outils/d200_preglages.py)
COMBINE = ["d200-nb-trix.json", "d200-noms.json", "d200-preglages.json"]
SHA_ORIGINAL = "b7cee24dd2034645337cca500109d2ce987bee4ba8bfb521c3285c623f3407d1"


def compiler(travail, nft, cloner):
    emu = nft / "Java" / "Emulator"
    if not (emu / "src" / "main").exists():
        if not cloner:
            sys.exit(f"FR core not found in {nft}\n  git clone {d40emu.DEPOT_NFT} {nft}\n  (or run again with --cloner)")
        subprocess.run(["git", "clone", "--depth", "1", d40emu.DEPOT_NFT, str(nft)], check=True)
    classes = travail / "classes"
    sources = sorted((ICI / "java").glob("*.java"))
    tampon = classes / ".compile"
    if tampon.exists() and all(s.stat().st_mtime < tampon.stat().st_mtime for s in sources):
        return classes
    gen = travail / "gen" / "com" / "nikonhacker"
    gen.mkdir(parents=True, exist_ok=True)
    modele = (emu / "src" / "template" / "com" / "nikonhacker" / "ApplicationInfo.java").read_text()
    (gen / "ApplicationInfo.java").write_text(
        modele.replace("@APPNAME@", "NikonEmulator").replace("@APPVERSION@", "d200").replace("@BUILDTIME@", "d200"))
    if classes.exists():
        shutil.rmtree(classes)  # folder created by this script, outside the repository
    classes.mkdir(parents=True)
    cp = os.pathsep.join(str(j) for j in sorted((emu / "lib").glob("*.jar")))
    print("compiling the D200 emulator…", file=sys.stderr)
    r = subprocess.run([str(d40emu.jdk() / "javac"), "-nowarn", "-encoding", "UTF-8",
                        "-sourcepath", f"{emu / 'src' / 'main'}{os.pathsep}{travail / 'gen'}",
                        "-cp", cp, "-d", str(classes)] + [str(s) for s in sources],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(r.stdout + r.stderr)
    tampon.touch()
    return classes


def lancer(args, firmware, extra):
    travail = Path(args.travail).expanduser()
    nft = Path(args.nft).expanduser() if args.nft else Path("~/Library/Caches/d40-emulateur/nft").expanduser()
    classes = compiler(travail, nft, args.cloner)
    cp = os.pathsep.join([str(classes)] + [str(j) for j in sorted((nft / "Java" / "Emulator" / "lib").glob("*.jar"))])
    cmd = [str(d40emu.jdk() / "java"), "-cp", cp, "com.nikonhacker.emu.D200Boot", str(firmware)] + extra
    return subprocess.run(cmd).returncode  # waits for the JVM to end: no process is left behind


def scenario_path(nom):
    p = Path(nom)
    if p.exists():
        return p
    p = ICI / "scenarios" / f"{nom}.txt"
    if not p.exists():
        sys.exit(f"scenario not found: {nom}")
    return p


def fabriquer(patch_json, travail):
    """Applies a patch with d40/patch.py (original bytes and sha256 verified, CRC recomputed), in the cache."""
    dest = Path(travail).expanduser() / "firmwares" / Path(patch_json).stem
    subprocess.run([sys.executable, str(PROJET / "d40/patch.py"), str(patch_json), "--sortie", str(dest)], check=True)
    return dest / "B2000201.BIN"


def combiner(noms, travail):
    """A JSON that brings together the patches of several files of d200/patchs/ (same firmware), written to the cache, then
    built by d40/patch.py (which refuses an overlap: original bytes verified patch by patch)."""
    doc = {"firmware": "D200B", "description": "combined: " + ", ".join(noms), "patchs": []}
    for n in noms:
        d = json.loads((PROJET / "d200" / "patchs" / n).read_text(encoding="utf-8"))
        if d.get("firmware") != "D200B":
            sys.exit(f"{n}: not a D200 B patch")
        doc["patchs"] += d["patchs"]
    j = Path(travail).expanduser() / "d200-combine.json"
    j.parent.mkdir(parents=True, exist_ok=True)
    j.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return fabriquer(j, travail)


def controler_original():
    if not ORIGINAL.exists():
        sys.exit(f"original firmware not found: {ORIGINAL}")
    if hashlib.sha256(ORIGINAL.read_bytes()).hexdigest() != SHA_ORIGINAL:
        sys.exit(f"{ORIGINAL} is not the original B 2.01 (different sha256)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--travail", default="~/Library/Caches/d40-emulateur/d200")
    ap.add_argument("--nft", help="clone of nikon-firmware-tools (default: the one of the D40's emulator)")
    ap.add_argument("--cloner", action="store_true")
    ap.add_argument("--firmware", default=str(ORIGINAL))
    ap.add_argument("commande", choices=["verifier", "scenario", "patch", "combine", "desassembler", "compiler"])
    ap.add_argument("arguments", nargs="*")
    args = ap.parse_args()
    travail = Path(args.travail).expanduser()

    if args.commande == "compiler":
        compiler(travail, Path(args.nft or "~/Library/Caches/d40-emulateur/nft").expanduser(), args.cloner)
        return 0
    if args.commande == "desassembler":
        return lancer(args, args.firmware, ["--disasm"] + args.arguments[:2])
    if args.commande == "scenario":
        if args.firmware == str(ORIGINAL):
            controler_original()
        return lancer(args, args.firmware, ["--script", str(scenario_path(args.arguments[0]))])
    if args.commande == "patch":
        fw = fabriquer(args.arguments[0], travail)
        return lancer(args, fw, ["--script", str(scenario_path(args.arguments[1]))])
    if args.commande == "combine":
        fw = combiner(COMBINE, travail)
        return lancer(args, fw, ["--script", str(scenario_path(args.arguments[0]))])
    if args.commande == "verifier":
        controler_original()
        trix = fabriquer(PROJET / "d200" / "patchs" / "d200-nb-trix.json", travail)
        comb = combiner(COMBINE, travail)
        tests = [
            ("a. B&W, original firmware", ORIGINAL, "nb-origine", 0),
            ("b. B&W, Tri-X patched firmware (d200/patchs/d200-nb-trix.json)", trix, "nb-trix", 0),
            ("b'. counter-test: the Tri-X checks on the original firmware (must fail)", ORIGINAL, "nb-trix", 1),
            ("b''. B&W, combined firmware: still Tri-X", comb, "nb-trix", 0),
            ("c. color, original firmware", ORIGINAL, "couleur-origine", 0),
            ("c'. color, Tri-X patched firmware (the patch does not touch color)", trix, "couleur-origine", 0),
            ("d. presets, combined firmware Tri-X + names + presets", comb, "preglages", 0),
            ("d'. counter-test: the preset checks on the original firmware (must fail)", ORIGINAL, "preglages", 1),
            ("d''. counter-test: on the Tri-X-only firmware, without the hooks (must fail)", trix, "preglages", 1),
            ("guard: LDI:32 placed in a delay slot (must be stopped)", ORIGINAL, "garde-delai", 2),
            ("guard: call to the kernel, not emulated (must be stopped)", ORIGINAL, "garde-noyau", 2),
        ]
        bilan = []
        for titre, fw, sc, attendu in tests:
            print(f"\n===== {titre}", flush=True)
            bilan.append((titre, lancer(args, fw, ["--script", str(scenario_path(sc))]), attendu))
        print("\n===== D200 summary")
        for titre, code, attendu in bilan:
            print(f"{'OK   ' if code == attendu else 'FAILED'} {titre} (code {code}, expected {attendu})")
        return 0 if all(c == a for _, c, a in bilan) else 1


if __name__ == "__main__":
    sys.exit(main())
