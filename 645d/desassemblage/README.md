# 645D: tools for reading firmware 1.33

Read only, outside the camera: nothing is ever sent back to the 645D. Results in [`../recherche/645d-firmware-usb.md`](../recherche/645d-firmware-usb.md).

Everything can be redone from the official file `fwdc207b.bin` (Ricoh Imaging, version 1.33), to be downloaded from Ricoh. The decoded firmware, the Ghidra project and the output of the tools go into a working folder designated by `P645_CHANTIER`: they are derivatives of Ricoh's code.

| File | Role |
|---|---|
| `pfw_deobf.py` | undoes the XOR scrambling of the update file: `python3 -I pfw_deobf.py fwdc207b.bin dec.bin be 0x100 0x1000080`. Python rewrite of the "deobfuscate" step of [pfwtool](https://github.com/twang2218/pentax-firmware-tool): **GPL-2.0** ([`COPYING`](COPYING)) |
| `base.py`, `str_range.py`, `find_ptp.py`, `xref.py`, `xref2.py`, `imm.py`, `callargs.py` | finding one's way around: memory base `0x10000000`, text ranges, table of the PTP operations, cross-references, immediate constants, call arguments |
| `frmini.py`, `proptable.py` | small Fujitsu FR interpreter (subset) and the table of the 52 PTP properties that it derives (type, access, range) |
| `scan_mono.py`, `scan_triplets.py` | search for Monochrome mixing matrices or weight triplets (none found: the weights were measured on the camera) |
| `P645Listing.java`, `P645Decomp.java`, `liste.sh`, `deco.sh` | Ghidra 12.2 on the command line, FR60 module, without automatic analysis: listing or decompilation of an address range (`P645_CHANTIER=… ./deco.sh sortie.c 0x10615238`) |

Known pitfall: Ghidra's FR60 module wrongly extends the sign of `ADDN2 #i4` (the bytes `a1 4c` are worth −12, not +12); check any negative stack offset by hand.
