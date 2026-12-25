#!/bin/zsh
# Regenerates the Ghidra analysis of the D200's firmware B (2.01) from the binary and the scripts, like
# d40/desassemblage/regenerer.sh for the D40.
#   d200/desassemblage/regenerer.sh <working folder outside the repository> [--sans-analyse]
# The binary is taken from the cache: ~/Library/Caches/retro-ingenierie-boitiers/firmware/d200-201/B2000201.bin
# (official package F-D200-V201W.exe opened with unar; sha256 in d40/recherche/perspectives-d200-xt4-d750.md §1.1).
# Produces in the working folder: Ghidra project (ghidra-proj/), d200-tout.c (pseudo-C of all
# the functions, each preceded by "//@@ address name appelants:"), appels-systeme.tsv, regenerer.log.
# Prerequisites: Ghidra (brew), JDK 25+, ghidra-fr60 extension (NOTES-TECHNIQUES.md, "Disassembly").
set -e
ICI=${0:A:h}
TRAVAIL=${1:?dossier de travail}
BIN=${D200_B:-$HOME/Library/Caches/retro-ingenierie-boitiers/firmware/d200-201/B2000201.bin}
mkdir -p "$TRAVAIL/ghidra-proj"
G=$(brew --prefix ghidra)/libexec
export JAVA_HOME=${JAVA_HOME:-/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home}
# D200 scripts here, shared scripts (kernel, pseudo-C export) in the D40's; Ghidra reads both folders
SCRIPTS="$ICI/ghidra_scripts;$ICI/../../d40/desassemblage/ghidra_scripts"
if [[ "$2" == "--sans-analyse" ]]; then
  ENTREE=(-process B2000201.bin -noanalysis)
else
  ENTREE=(-import "$BIN" -overwrite -processor "fr60:BE:16:default"
          -loader BinaryLoader -loader-baseAddr 0x50000 -preScript D200Setup.java)
fi
nice "$G/support/analyzeHeadless" "$TRAVAIL/ghidra-proj" D200 "${ENTREE[@]}" -scriptPath "$SCRIPTS" \
  -postScript ResolveUTronSyscallsScript.java \
  -postScript D200Setup.java \
  -postScript D40Syscalls.java "$TRAVAIL/appels-systeme.tsv" \
  -postScript D40ExportC.java "$TRAVAIL/d200-tout.c" > "$TRAVAIL/regenerer.log" 2>&1
grep -E 'D200Setup :|D40ExportC :|ERROR' "$TRAVAIL/regenerer.log" | grep -v 'Pcode error' || true
