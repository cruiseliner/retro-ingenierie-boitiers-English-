#!/bin/zsh
# deco.sh <output.c> <address> ...  : decompiles in the existing Ghidra project (without analysis)
C="${P645_CHANTIER:?working folder outside the repository: work/dec.bin and ghidra-proj/ (see README)}"
G=$(brew --prefix ghidra)/libexec
export JAVA_HOME=/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home
OUT=$1; shift
nice "$G/support/analyzeHeadless" "$C/ghidra-proj" P645 -process dec.bin -noanalysis -scriptPath "$(cd "$(dirname "$0")" && pwd)" -postScript P645Decomp.java "$OUT" "$@" > "$C/work/ghidra-last.log" 2>&1
grep -E "ERROR|Exception" "$C/work/ghidra-last.log" | head -5
cat "$OUT"
