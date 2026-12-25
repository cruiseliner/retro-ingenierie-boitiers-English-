#!/usr/bin/env python3
"""Emulator of the Nikon D40's B processor: launcher.

Compiles the emulator (Java sources of emulateur/java + FR core of nikon-firmware-tools) in a
working folder outside the repository, then runs it on a firmware and a scenario.

    python3 emulateur/d40emu.py verifier                      # the 4 tests, exit code 0 if all is well
    python3 emulateur/d40emu.py scenario menu                 # scenario emulateur/scenarios/menu.txt
    python3 emulateur/d40emu.py scenario menu --firmware build/BD400111.BIN
    python3 emulateur/d40emu.py patch patchs/pipboy-palette.json menu-fr   # builds the firmware (patch.py) then tests it
    python3 emulateur/d40emu.py desassembler 0x143B46 20 [--firmware ...]

Common options: --travail DIR (default ~/Library/Caches/d40-emulateur), --nft DIR (clone of
nikon-firmware-tools, default <workdir>/nft), --cloner (clone it if it is missing), --sortie DIR.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
PROJET = ICI.parent
ORIGINAL_A = PROJET / "firmware" / "AD400111.bin"
ORIGINAL = PROJET / "firmware" / "BD400111.bin"
DEPOT_NFT = "https://github.com/simeonpilgrim/nikon-firmware-tools"


def jdk():
    for p in ("/opt/homebrew/opt/openjdk@17/bin", "/opt/homebrew/opt/openjdk/bin"):
        if Path(p, "javac").exists():
            return Path(p)
    j = shutil.which("javac")
    if not j:
        sys.exit("javac not found: a JDK 17 or later is needed")
    return Path(j).parent


def compiler(travail, nft, cloner):
    emu = nft / "Java" / "Emulator"
    if not (emu / "src" / "main").exists():
        if not cloner:
            sys.exit(f"FR core not found in {nft}\n  git clone {DEPOT_NFT} {nft}\n  (or run again with --cloner)")
        subprocess.run(["git", "clone", "--depth", "1", DEPOT_NFT, str(nft)], check=True)
    classes = travail / "classes"
    sources = sorted((ICI / "java").glob("*.java"))
    tampon = classes / ".compile"
    if tampon.exists() and all(s.stat().st_mtime < tampon.stat().st_mtime for s in sources):
        return classes
    gen = travail / "gen" / "com" / "nikonhacker"
    gen.mkdir(parents=True, exist_ok=True)
    modele = (emu / "src" / "template" / "com" / "nikonhacker" / "ApplicationInfo.java").read_text()
    (gen / "ApplicationInfo.java").write_text(
        modele.replace("@APPNAME@", "NikonEmulator").replace("@APPVERSION@", "d40").replace("@BUILDTIME@", "d40"))
    if classes.exists():
        shutil.rmtree(classes)  # folder created by this script, outside the repository
    classes.mkdir(parents=True)
    cp = os.pathsep.join(str(j) for j in sorted((emu / "lib").glob("*.jar")))
    print("compiling the emulator…", file=sys.stderr)
    r = subprocess.run([str(jdk() / "javac"), "-nowarn", "-encoding", "UTF-8",
                        "-sourcepath", f"{emu / 'src' / 'main'}{os.pathsep}{travail / 'gen'}",
                        "-cp", cp, "-d", str(classes)] + [str(s) for s in sources],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(r.stdout + r.stderr)
    tampon.touch()
    return classes


def lancer(args, firmware, extra, classe="Boot"):
    travail = Path(args.travail).expanduser()
    nft = Path(args.nft).expanduser() if args.nft else travail / "nft"
    classes = compiler(travail, nft, args.cloner)
    cp = os.pathsep.join([str(classes)] + [str(j) for j in sorted((nft / "Java" / "Emulator" / "lib").glob("*.jar"))])
    cmd = [str(jdk() / "java"), "-cp", cp, "com.nikonhacker.emu." + classe, str(firmware)] + extra
    return subprocess.run(cmd).returncode  # waits for the end of the JVM: no process is left behind


def scenario_path(nom):
    p = Path(nom)
    if p.exists():
        return p
    p = ICI / "scenarios" / f"{nom}.txt"
    if not p.exists():
        sys.exit(f"scenario not found: {nom}")
    return p


def fabriquer(patch_json, travail):
    """Applies a patch with patch.py (verifies the original bytes, recomputes the CRC)."""
    dest = Path(travail).expanduser() / "firmwares" / Path(patch_json).stem
    subprocess.run([sys.executable, str(PROJET / "patch.py"), str(patch_json), "--sortie", str(dest)], check=True)
    return dest / "BD400111.BIN"


# Byte 0x83CED0FF: the two Info display format settings (bits 6-7 and 4-5; 0 Classic, 1 Graphic,
# 2 Wallpaper), bit 0 kept at its starting value. Research: recherche/ecran-reel-composition.md.
STYLES = {"classique": 0x01, "graphique": 0x51, "fond": 0xA1}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--travail", default="~/Library/Caches/d40-emulateur")
    ap.add_argument("--nft")
    ap.add_argument("--cloner", action="store_true")
    ap.add_argument("--firmware", default=str(ORIGINAL))
    ap.add_argument("--sortie")
    ap.add_argument("--verbeux", action="store_true", help="log of the fake A and of the 2D engine")
    ap.add_argument("--style", choices=list(STYLES) + ["tous"], default="classique",
                    help="CONFIG (Setup) › simulated Info display format (default: classique = Classic, the setting of Thomas's camera); "
                         "\"tous\" plays the scenario in Classic then in Graphic")
    ap.add_argument("--firmware-a", help="firmware of the A processor (default: firmware/AD400111.bin)")
    ap.add_argument("commande", choices=["scenario", "patch", "crochet", "verifier", "desassembler", "compiler",
                                         "a-scenario", "a-desassembler", "a-demarrer", "a-verifier"])
    ap.add_argument("arguments", nargs="*")
    args = ap.parse_args()
    travail = Path(args.travail).expanduser()

    def sortie(nom):
        return args.sortie or str(travail / "sorties" / nom)

    opts = ["--verbeux"] if args.verbeux else []
    styles = ["classique", "graphique"] if args.style == "tous" else [args.style]

    def jouer(fw, sc, nom):
        """Plays the scenario in each requested style; captures in <output>/<style>/ if there are several."""
        codes = []
        for st in styles:
            dossier = sortie(nom) if len(styles) == 1 else str(Path(sortie(nom)) / st)
            print(f"\n===== {Path(sc).stem}, style {st}", flush=True)
            codes.append(lancer(args, fw, ["--script", str(sc), "--sortie", dossier,
                                           "--style", hex(STYLES[st])] + opts))
        if len(styles) > 1:
            print("\n===== summary of the styles")
            for st, c in zip(styles, codes):
                print(f"{'OK   ' if c == 0 else 'FAILED'} {st} (code {c})")
        return max(codes)
    if args.commande == "compiler":
        compiler(travail, Path(args.nft).expanduser() if args.nft else travail / "nft", args.cloner)
        return 0
    # A processor (study of October 2026, recherche/etude-a/emulation.md): AEmu, AIo, ABoot, FakeB
    fw_a = args.firmware_a or str(ORIGINAL_A)
    if args.commande == "a-desassembler":
        return lancer(args, fw_a, ["--disasm"] + args.arguments[:2], "ABoot")
    if args.commande == "a-demarrer":   # a-demarrer [N]: the A alone from its reset (--verbeux: I/O)
        return lancer(args, fw_a, ["--max", args.arguments[0] if args.arguments else "20M"]
                      + (["--io"] if args.verbeux else []), "ABoot")
    if args.commande == "a-scenario":
        return lancer(args, fw_a, ["--script", str(scenario_path(args.arguments[0]))], "ABoot")
    if args.commande == "a-verifier":   # the tests of the A, with the expected exit code
        tests = [("program line of P called directly (7 cases, 14 checks)", "a-ligne-p", 0),
                 ("complete chain expo_programme, Auto ISO", "a-expo-programme", 0),
                 ("patch route 1 (constant) and route 2 (custom line at 0xF3910)", "a-patch-ligne", 0),
                 ("faulty patch, LDI:32 in a delay slot (must be refused)", "a-garde-delai", 2),
                 ("startup, simulated EEPROM", "a-boot-valide", 0),
                 ("link B→A, command 0x05", "a-liaison-05", 0),
                 ("link A→B, command 0x14", "a-liaison-14", 0)]
        bilan = []
        for titre, sc, attendu in tests:
            print(f"\n===== {titre}", flush=True)
            bilan.append((titre, lancer(args, fw_a, ["--script", str(scenario_path(sc))], "ABoot"), attendu))
        # A firmware built by patch.py (original bytes verified, CRC recomputed), then played as is
        dest = fabriquer(ICI / "tests" / "a-sujet-rapide.json", travail)
        titre = "A firmware patched by patch.py (tests/a-sujet-rapide.json)"
        print(f"\n===== {titre}", flush=True)
        bilan.append((titre, lancer(args, str(dest.parent / "AD400111.BIN"),
                                    ["--script", str(scenario_path("a-firmware-patche"))], "ABoot"), 0))
        # program lines (outils/programmes_a.py), A 1.11 and A 1.12: the project's patch, then the counter-test
        # on Nikon's A
        for version, suffixe, nom, nikon in (("1.11", "", "AD400111.BIN", ORIGINAL_A),
                                             ("1.12", "-112", "AD400112.BIN", PROJET / "firmware" / "AD400112.bin")):
            dest = fabriquer(PROJET / "patchs" / f"a-programmes{suffixe}.json", travail)
            sc = str(scenario_path(f"a-programmes{suffixe}"))
            for titre, fw, attendu in ((f"program lines, A {version}, patchs/a-programmes{suffixe}.json (120 cases)",
                                        dest.parent / nom, 0),
                                       (f"the same cases on Nikon's A {version} (must fail)", nikon, 1)):
                print(f"\n===== {titre}", flush=True)
                bilan.append((titre, lancer(args, str(fw), ["--script", sc], "ABoot"), attendu))
        print("\n===== summary of the A")
        for titre, code, attendu in bilan:
            print(f"{'OK   ' if code == attendu else 'FAILED'} {titre} (code {code}, expected {attendu})")
        return 0 if all(c == a for _, c, a in bilan) else 1
    if args.commande == "desassembler":
        return lancer(args, args.firmware, ["--disasm"] + args.arguments[:2])
    if args.commande == "scenario":
        sc = scenario_path(args.arguments[0] if args.arguments else "demarrage")
        return jouer(args.firmware, sc, sc.stem)
    if args.commande in ("patch", "crochet"):
        fw = fabriquer(args.arguments[0], travail)
        sc = scenario_path(args.arguments[1] if len(args.arguments) > 1 else "menu")
        return jouer(fw, sc, Path(args.arguments[0]).stem)
    if args.commande == "verifier":
        tests = [
            ("startup, original firmware", ORIGINAL, "demarrage", 0),
            ("menus and buttons, original firmware", ORIGINAL, "menu", 0),
            ("valid hook (tests/crochet-menu.json)", ICI / "tests" / "crochet-menu.json", "crochet", 0),
            ("faulty hook, ldi:32 in a delay slot (must be refused)",
             ICI / "tests" / "crochet-delai-interdit.json", "crochet", 2),
        ]
        bilan = []
        for titre, src, sc, attendu in tests:
            fw = fabriquer(src, travail) if str(src).endswith(".json") else src
            print(f"\n===== {titre}", flush=True)
            code = lancer(args, fw, ["--script", str(scenario_path(sc)), "--sortie", sortie(Path(src).stem + "-" + sc),
                                     "--style", hex(STYLES[styles[0]])] + opts)
            bilan.append((titre, code, attendu))
        print("\n===== bilan")
        ok = True
        for titre, code, attendu in bilan:
            bon = code == attendu
            ok &= bon
            print(f"{'OK   ' if bon else 'FAILED'} {titre} (code {code}, expected {attendu})")
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
