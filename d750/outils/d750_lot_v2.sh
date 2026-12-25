#!/bin/sh
# D750 control batch no. 2 (in daylight). In order:
#   1. read back C-1 to C-9 (read-only) and compare them with recettes/d750/HISTORIQUE.md: any difference stops everything;
#   2. load Tri-X v2 into C-7 (recettes/d750-v2/usb/tri-x.bin; old block saved, history rebuilt) if it is not there;
#   3. the passes of d750_seance.swift, one per color temperature, set over USB (--kelvin) then put back.
# Scene: the library, 28 mm at f/5.6, framing of session 4 (known vignetting; the v2 batch also contains all the shots
# of the blog page). v2 batch: 19 shots, six passes. --bibliotheque: short series only (biblio batch, 10 shots, three passes). Content of the batches: d750_seance.py, plan_v2 and plan_biblio.
# The passes write only C-9, put back as before at the end of each one.
#   sh outils/d750_lot_v2.sh <working folder outside the repository> [--bibliotheque] [--simulation]
# To do by hand: tripod, still scene in daylight, framing, mode dial preferably on M, not in U1/U2, Photos and Image
# Capture closed. The rest is set over USB at the start (d750_preparer.swift: WB in K mode, ISO 200, D-Lighting off,
# NEF + JPEG fine, f/5.6; shutter speed: VITESSE=1/15 sh …) and put back as before at the end.
# Resuming after an interruption: run again, the passes already sorted (rangees/ complete) are skipped.
set -e
ICI="$(cd "$(dirname "$0")" && pwd)"
D="$1"; shift || true
[ -n "$D" ] || { sed -n '2,13p' "$0"; exit 2; }
LOT=v2; KS="5600 6250 10000 4000 5000 8000"; SIM=""
for a in "$@"; do
  case "$a" in
    --bibliotheque) LOT=biblio; KS="5600 6250 10000"; D="$D/bibliotheque" ;;
    --simulation) SIM=--simulation ;;
  esac
done
# 0. session settings over USB (initial state saved in $D/preparation/avant-reglages.json)
swift "$ICI/d750_preparer.swift" "$D/preparation" ${VITESSE:+--vitesse "$VITESSE"} $SIM
# 1. read-back, always redone (the camera may have changed since last time)
R="$D/boitier-$(date +%Y%m%d-%H%M%S)"
swift "$ICI/d750_ptp.swift" "$R"
python3 "$ICI/d750_historique.py" --comparer "$R" "$D" || { echo "Camera different from recettes/d750/HISTORIQUE.md: stopping."; exit 1; }
# 2. Tri-X v2 in C-7
TRIX="$ICI/../recettes/d750-v2/usb/tri-x.bin"
if cmp -s "$R/pictctrl_207_0.bin" "$TRIX"; then
  echo "== C-7: Tri-X v2 already loaded"
elif [ -n "$SIM" ]; then
  swift "$ICI/d750_ecrire.swift" ecrire "$TRIX" C-7
else
  swift "$ICI/d750_ecrire.swift" ecrire "$TRIX" C-7 --ecrire --remplacer
  python3 "$ICI/d750_historique.py"
fi
# 3. the passes
for K in $KS; do
  P="$D/$K"
  python3 "$ICI/d750_seance.py" plan "$P" --lot "$LOT-$K"
  if [ -d "$P/rangees" ] && python3 "$ICI/d750_seance.py" ranger "$P" >/dev/null 2>&1; then
    echo "== $K K: already done"; continue
  fi
  echo "== $K K"
  swift "$ICI/d750_seance.swift" "$P" --kelvin "$K" --remplacer $SIM   # C-9 holds FP4+: saved, put back at the end of each pass
  [ -n "$SIM" ] || python3 "$ICI/d750_seance.py" ranger "$P"
done
# 4. Thomas's settings put back
[ -n "$SIM" ] || swift "$ICI/d750_preparer.swift" "$D/preparation" --remettre
