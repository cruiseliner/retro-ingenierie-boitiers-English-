#!/bin/bash
# Runs 645d_scsi as root through the macOS authorization window (password typed in the window, nothing in the terminal).
# Waits for the 645D to be in MSC (vendor 0x25FB, product 0xF0), reads (read only), gives the files created back to the user.
#   645d_scsi.sh [lire|lire-reglages]        (default: lire-reglages)
set -u
ICI="$(cd "$(dirname "$0")" && pwd)"
BIN="${TMPDIR:-/tmp}/645d_scsi"   # compiled outside the repository
SONDES="$(cd "$ICI/../sondes/usb" && pwd)"
ACTION="${1:-lire-reglages}"
[ -x "$BIN" ] || swiftc -O "$ICI/645d_scsi.swift" -o "$BIN" || exit 1
en_msc() { ioreg -r -c IOUSBHostDevice -d 1 -l -w0 | awk '/^\+-o/{v=0;p=0} /"idVendor" = 9723/{v=1} /"idProduct" = 240/{p=1} v&&p{f=1} END{exit !f}'; }
echo "$(date '+%H:%M:%S') waiting for the 645D in MSC (USB menu = MSC, camera on and connected)"
until en_msc; do sleep 2; done
rm -f /private/tmp/645d_scsi-journal.txt 2>/dev/null
echo "$(date '+%H:%M:%S') 645D in MSC: macOS password window"
sleep 3
osascript - "$BIN" "$ACTION" "$SONDES" "$(id -u):$(id -g)" <<'APPLESCRIPT'
on run argv
	set b to item 1 of argv
	set a to item 2 of argv
	set s to item 3 of argv
	set u to item 4 of argv
	do shell script (quoted form of b) & " " & a & "; c=$?; chown -R " & u & " " & (quoted form of s) & "/scsi-*; exit $c" with administrator privileges with prompt "Reading the 645D over USB (read only, no setting changed): macOS asks for your password."
end run
APPLESCRIPT
code=$?
echo "$(date '+%H:%M:%S') end, code $code; log: $(ls -td "$SONDES"/scsi-* 2>/dev/null | head -1)/journal.txt"
echo "--- copy of the log (/private/tmp/645d_scsi-journal.txt) ---"; cat /private/tmp/645d_scsi-journal.txt 2>/dev/null
exit $code
