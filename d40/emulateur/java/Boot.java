package com.nikonhacker.emu;

import java.io.*;
import java.util.*;

/**
 * Command-line launcher of the emulator of the D40's B processor.
 *
 *   Boot <firmware.bin> [--script f.txt] [--sortie folder] [--max N] [--style byte] [--verbeux] [--sys] [--io]
 *   Boot <firmware.bin> --disasm <address> <n>
 *
 * Exit codes: 0 all is well, 1 an expectation (expect) is not met,
 * 2 guard triggered (undefined instruction, forbidden delay slot, execution outside the code),
 * 3 other exception of the emulator.
 *
 * --style: byte written at 0x83CED0FF (Info display format settings) from 1 M instructions, before any
 * drawing. 0x01 Classic, 0x51 Graphic (starting value of the emulator), 0xA1 Wallpaper. The
 * menus take color set 0 in Classic, 1 otherwise (recherche/ecran-reel-composition.md).
 *
 * Language of the scenarios (one command per line, "#" starts a comment):
 *   run <n>                  execute n instructions (suffixes K and M accepted)
 *   press <button> [t] [p]   press for t instructions (4M by default) then release and wait for p (4M)
 *   down|up <button>         press / release without waiting
 *   png <file>               capture of the interface buffer (relative to the --sortie folder)
 *   ybrut <file>             raw Y plane of the interface buffer (640 × 480 bytes): with a probe
 *                            palette (entry i in gray of known luminance), tells which entry paints each point
 *   a <cmd> [hexa bytes]     the fake A sends command cmd (data optional)
 *   peek <adr> [n]           display n bytes
 *   poke8 <adr> <val>        write a byte
 *   expect8 <adr> <val>      verify a byte (code 1 otherwise)
 *   expect32min <adr> <val>  verify that a 32-bit word is at least val
 *   watch <adr>...           log each pass of the PC through these addresses
 *   sys on|off               trace the kernel calls
 *   pages <start> <end>      64 KB pages of RAM touched within a range
 *   poke32 <adr> <val>       write a 32-bit word
 *   remplir <adr> <n> <byte> write the byte (hexa) n times from adr onward
 *   expect16 <adr> <val>     verify a halfword (code 1 otherwise)
 *   expectegal <a> <b> <n>   verify that n bytes (decimal, or 0x…) at a and at b are identical (registers of the
 *                            chip against a table of the ROM, for example; code 1 otherwise)
 *   copier <src> <dst> <n>   copy n bytes (decimal, or 0x…): keep a reference for an
 *                            expectegal further on (what the chip received in a comparison case)
 *   expecta <cmd> <i> <byte> byte i of the last frame of the command received from the B by the fake A
 *   raza / expectcomptea <cmd> <min> <max>   count the times the B sends a command
 *   etata <cmd> <bytes…>     block of the command that the fake A has already received (kept from before power-off): it
 *                            sends it back as an echo (0x06 for 0x05) as long as the B has sent nothing else
 *   entree <adr> <or> [<and>] input pins of a port: value read = (memory & and) | or; "entree 0x50000105
 *                            0x02" makes startup take the branch where the B reads back its custom settings in flash
 *                            and sends them back to the A (FUN_0004044c, hypothesis: that of the camera)
 *   onglet <n>               go to tab n (byte 0x83CE3FE8) from the row of tabs: ▶ if the
 *                            navigation of the banner is present (entry 0x131F8A diverted), ▼ otherwise
 *   appel <adr> [r4..r7]     call a function of the firmware as the code would (R4 to R7 =
 *                            arguments), interrupts masked, on a separate stack; the state of the
 *                            processor is restored as it was on return, the memory keeps its effects
 */
public class Boot {
    static long parseN(String s) {
        s = s.toUpperCase();
        if (s.endsWith("M")) return (long) (Double.parseDouble(s.substring(0, s.length() - 1)) * 1e6);
        if (s.endsWith("K")) return (long) (Double.parseDouble(s.substring(0, s.length() - 1)) * 1e3);
        return Long.parseLong(s);
    }

    /** Decimal, or hexadecimal with 0x. */
    static int nombre(String s) { return s.toLowerCase().startsWith("0x") ? adr(s) : Integer.parseInt(s); }

    static int adr(String s) { return (int) Long.parseLong(s.toLowerCase().replace("0x", ""), 16); }

    static final Map<Integer, Integer> hist = new HashMap<>();

    /** Info display format to be set at 1 M instructions (null: leave the starting value). */
    static Integer style = null;

    static void runFor(D40Emu e, long n) throws EmulationException {
        long end = e.steps + n;
        while (e.steps < end) {
            if (style != null && e.steps >= 1_000_000) {
                e.wr8(0x83CED0FF, style);
                System.out.printf("  info display format: 0x83CED0FF = 0x%02X%n", style);
                style = null;
            }
            if ((e.steps & 63) == 0) hist.merge(e.cpu.pc, 1, Integer::sum);
            e.step();
        }
    }

    public static void main(String[] args) throws Exception {
        File fw = new File(args[0]);
        long max = 80_000_000L;
        boolean io = false, sys = false, verbeux = false;
        File sortie = new File(".");
        String scriptFile = null;
        for (int i = 1; i < args.length; i++) {
            switch (args[i]) {
                case "--max": max = parseN(args[++i]); break;
                case "--io": io = true; break;
                case "--sys": sys = true; break;
                case "--verbeux": verbeux = true; break;
                case "--sortie": sortie = new File(args[++i]); break;
                case "--script": scriptFile = args[++i]; break;
                case "--style": style = nombre(args[++i]); break;
            }
        }
        D40Emu e = new D40Emu(fw, System.out);
        for (int i = 1; i < args.length; i++) {
            if (args[i].equals("--disasm")) {
                System.out.print(e.disasm(adr(args[i + 1]), Integer.parseInt(args[i + 2])));
                return;
            }
        }
        sortie.mkdirs();
        e.io.logAccess = io;
        e.io.logG2d = verbeux;
        e.io.fakeA.log = verbeux;
        e.traceSyscalls = sys;
        e.io.fakeA.bootSequence();

        List<String> script = new ArrayList<>();
        if (scriptFile != null) {
            for (String l : java.nio.file.Files.readAllLines(new File(scriptFile).toPath())) {
                l = l.replaceAll("#.*", "").trim();
                if (!l.isEmpty()) script.add(l);
            }
        } else {
            script.add("run " + max);
            script.add("png ecran.png");
        }

        int code = 0;
        long t0 = System.currentTimeMillis();
        try {
            for (String cmd : script) {
                String[] w = cmd.split("\\s+");
                System.out.printf("> %-40s (at %.1f M instructions)%n", cmd, e.steps / 1e6);
                if (w[0].equals("onglet")) {
                    // onglet <n>: go to tab n (0x83CE3FE8) from the row of tabs, with the button of the
                    // firmware being played: ▶ if the navigation of the banner (step 7) diverts 0x131F8A, ▼ otherwise (Nikon)
                    boolean bandeau = e.rd8(0x131F8A) == 0x9F && e.rd8(0x131F8B) == 0x8C;
                    w = new String[]{"jusqua8", "0x83CE3FE8", w[1], bandeau ? "right" : "down", "6"};
                }
                switch (w[0]) {
                    case "run": runFor(e, parseN(w[1])); break;
                    case "png": {
                        int fb = Ecran.base(e);
                        File f = new File(w[1]).isAbsolute() ? new File(w[1]) : new File(sortie, w[1]);
                        if (fb == 0) System.out.println("  no screen buffer yet");
                        else { Ecran.png(e, fb, f); System.out.println("  capture: " + f.getAbsolutePath()); }
                        break;
                    }
                    case "ybrut": {
                        int fb = Ecran.base(e);
                        File f = new File(w[1]).isAbsolute() ? new File(w[1]) : new File(sortie, w[1]);
                        byte[] y = new byte[640 * 480];
                        for (int k = 0; k < y.length; k++) y[k] = (byte) e.rd8(fb + k);
                        java.nio.file.Files.write(f.toPath(), y);
                        System.out.println("  Y plane: " + f.getAbsolutePath());
                        break;
                    }
                    case "down": Touches.set(e, w[1], true); break;
                    case "up": Touches.set(e, w[1], false); break;
                    case "press":
                        Touches.set(e, w[1], true); runFor(e, parseN(w.length > 2 ? w[2] : "4M"));
                        Touches.set(e, w[1], false); runFor(e, parseN(w.length > 3 ? w[3] : "4M"));
                        break;
                    case "a": {
                        int c = Integer.parseInt(w[1].replace("0x", ""), 16);
                        if (w.length > 2) {
                            byte[] d = new byte[w.length - 2];
                            for (int k = 2; k < w.length; k++) d[k - 2] = (byte) Integer.parseInt(w[k], 16);
                            e.io.fakeA.data.put(c, d);
                        }
                        e.io.fakeA.requests.add(c);
                        break;
                    }
                    case "peek": {
                        int a = adr(w[1]), n = w.length > 2 ? Integer.parseInt(w[2]) : 1;
                        StringBuilder sb = new StringBuilder(String.format("  %08X :", a));
                        for (int k = 0; k < n; k++) sb.append(String.format(" %02X", e.rd8(a + k)));
                        System.out.println(sb);
                        break;
                    }
                    case "poke8": e.wr8(adr(w[1]), adr(w[2])); break;
                    case "expect8": {
                        int v = e.rd8(adr(w[1])), att = adr(w[2]);
                        boolean ok = v == att;
                        System.out.printf("  %s: byte %s = %02X, expected %02X%n", ok ? "OK" : "FAILED", w[1], v, att);
                        if (!ok) code = 1;
                        break;
                    }
                    case "expect32min": {
                        long v = e.rd32(adr(w[1])) & 0xFFFFFFFFL, att = Long.parseLong(w[2]);
                        boolean ok = v >= att;
                        System.out.printf("  %s: word %s = %d, expected at least %d%n", ok ? "OK" : "FAILED", w[1], v, att);
                        if (!ok) code = 1;
                        break;
                    }
                    case "sys": e.traceSyscalls = w[1].equals("on"); break;
                    case "watch":
                        for (int k = 1; k < w.length; k++) {
                            final int a = adr(w[k]);
                            e.hooks.put(a, em -> {
                                em.log.printf("  passage %08X RP=%08X R4=%08X (%d)%n", a, em.r(com.nikonhacker.disassembly.fr.FrCPUState.RP), em.r(4), em.steps);
                                return false;
                            });
                        }
                        break;
                    case "watchw": // watchw <address> <length> [max]: log of the writes in the range
                        e.memory.addActivityListener(new Surveillance(e, adr(w[1]), adr(w[2]), w.length > 3 ? Integer.parseInt(w[3]) : 50));
                        break;
                    case "pages": {
                        long a0 = adr(w[1]) & 0xFFFFFFFFL, a1 = adr(w[2]) & 0xFFFFFFFFL;
                        StringBuilder sb = new StringBuilder("  pages touched:");
                        for (long a = a0; a < a1; a += 0x10000) if (e.memory.isMapped((int) a)) sb.append(String.format(" %08X", a));
                        System.out.println(sb);
                        break;
                    }
                    case "poke32": e.wr32(adr(w[1]), adr(w[2])); break;
                    case "remplir": { // remplir <adr> <n> <byte>
                        int a = adr(w[1]), n = nombre(w[2]), v = adr(w[3]);
                        for (int k = 0; k < n; k++) e.wr8(a + k, v);
                        break;
                    }
                    case "expect16": {
                        int v = e.rd16(adr(w[1])), att = adr(w[2]) & 0xFFFF;
                        boolean ok = v == att;
                        System.out.printf("  %s: halfword %s = %04X, expected %04X%n", ok ? "OK" : "FAILED", w[1], v, att);
                        if (!ok) code = 1;
                        break;
                    }
                    case "expectegal": {
                        int a = adr(w[1]), b = adr(w[2]), n = nombre(w[3]), diff = -1;
                        for (int k = 0; k < n && diff < 0; k++) if (e.rd8(a + k) != e.rd8(b + k)) diff = k;
                        if (diff < 0) System.out.printf("  OK: %d identical bytes at %s and %s%n", n, w[1], w[2]);
                        else {
                            System.out.printf("  FAILED: %s and %s differ at +%d (%02X instead of %02X)%n", w[1], w[2], diff,
                                    e.rd8(a + diff), e.rd8(b + diff));
                            code = 1;
                        }
                        break;
                    }
                    case "copier": { // copier <src> <dst> <n>
                        int a = adr(w[1]), d = adr(w[2]), n = nombre(w[3]);
                        for (int k = 0; k < n; k++) e.wr8(d + k, e.rd8(a + k));
                        break;
                    }
                    case "jusqua8": { // jusqua8 <adr> <byte> <button> <max>: press (4M + 16M) as long as the byte does not have the value
                        int a = adr(w[1]), att = adr(w[2]), maxi = nombre(w[4]), n = 0;
                        while (e.rd8(a) != att && n < maxi) {
                            Touches.set(e, w[3], true); runFor(e, parseN("4M"));
                            Touches.set(e, w[3], false); runFor(e, parseN("16M"));
                            n++;
                        }
                        boolean ok = e.rd8(a) == att;
                        System.out.printf("  %s: byte %s = %02X after %d press(es) on %s, expected %02X%n",
                                ok ? "OK" : "FAILED", w[1], e.rd8(a), n, w[3], att);
                        if (!ok) code = 1;
                        break;
                    }
                    case "expecta": { // expecta <cmd> <index> <byte>: data received from the B by the fake A (last frame)
                        byte[] d = e.io.fakeA.recu.get(adr(w[1]));
                        int i = nombre(w[2]), att = adr(w[3]), v = d == null || i >= d.length ? -1 : d[i] & 0xFF;
                        boolean ok = v == att;
                        System.out.printf("  %s: command %s received by the fake A, byte %d = %s, expected %02X%n",
                                ok ? "OK" : "FAILED", w[1], i, v < 0 ? "nothing" : String.format("%02X", v), att);
                        if (!ok) code = 1;
                        break;
                    }
                    case "raza": e.io.fakeA.done.clear(); break; // resets the count of the commands sent by the B
                    case "expectcomptea": { // expectcomptea <cmd> <min> <max>: number of times the B has sent the command since raza
                        int c = e.io.fakeA.done.getOrDefault(adr(w[1]), 0), mn = nombre(w[2]), mx = nombre(w[3]);
                        boolean ok = c >= mn && c <= mx;
                        System.out.printf("  %s: command %s sent %d times by the B, expected %d to %d%n", ok ? "OK" : "FAILED", w[1], c, mn, mx);
                        if (!ok) code = 1;
                        break;
                    }
                    case "charger": { // charger <file> <adr>: copies a file into memory (e.g. an AD40….BIN at 0x81000000)
                        File cf = new File(w[1]).isAbsolute() ? new File(w[1]) : new File(scriptFile).getParentFile().toPath().resolve("../..").resolve(w[1]).normalize().toFile();
                        byte[] f = java.nio.file.Files.readAllBytes(cf.toPath());
                        int a = adr(w[2]);
                        for (int k = 0; k < f.length; k++) e.wr8(a + k, f[k] & 0xFF);
                        System.out.printf("  %d bytes loaded at %08X%n", f.length, a);
                        break;
                    }
                    case "retour": { // retour <adr> <value>: the function at <adr> returns <value> in R4 at once, at each call
                        final int a = adr(w[1]), v = adr(w[2]);
                        final int RP = com.nikonhacker.disassembly.fr.FrCPUState.RP;
                        e.hooks.put(a, em -> {
                            em.log.printf("  forced return of %08X: R4=%08X, to %08X%n", a, v, em.r(RP));
                            em.setR(4, v);
                            em.cpu.pc = em.r(RP);
                            return true;
                        });
                        break;
                    }
                    case "etata": { // etata <cmd> <bytes…>: block that the fake A has already received (kept from before power-off), sent back as an echo
                        byte[] d = new byte[w.length - 2];
                        for (int k = 0; k < d.length; k++) d[k] = (byte) Integer.parseInt(w[k + 2], 16);
                        e.io.fakeA.recu.put(adr(w[1]), d);
                        break;
                    }
                    case "entree": { // entree <adr> <or> [<and>]: value read = (memory & and) | or (input pins of a port)
                        final int a = adr(w[1]), ou = adr(w[2]), et = w.length > 3 ? adr(w[3]) : 0xFF;
                        e.io.overrides.put(a, v -> (v & et) | ou);
                        break;
                    }
                    case "appel": appel(e, w); break;
                    default: System.out.println("  unknown command: " + cmd); code = 1;
                }
            }
        } catch (D40Emu.Garde g) {
            System.out.println("STOP, GUARD: " + g.getMessage());
            System.out.println(e.regs());
            code = 2;
        } catch (Throwable t) {
            System.out.println("STOP on exception: " + t);
            System.out.println(e.regs());
            code = 3;
        }
        long dt = System.currentTimeMillis() - t0;
        System.out.printf("== summary: %.1f M instructions in %.1f s (%.1f M/s)%n", e.steps / 1e6, dt / 1000.0, e.steps / 1000.0 / Math.max(1, dt));
        System.out.println("final PC: " + e.regs());
        System.out.println("kernel calls: " + e.syscallCounts);
        System.out.println("commands exchanged with the fake A (0x1nn = sent by the A): " + hexKeys(e.io.fakeA.done));
        System.out.printf("bytes on the link: %d, frame syncs: %d, commands of the 2D engine: %s, resizes: %d%n",
                e.io.sioBytes, e.io.vsyncs, hexKeys(e.io.g2dCmds), e.io.rszCount);
        System.out.println("most frequent PCs (1/64):");
        hist.entrySet().stream().sorted((a, b) -> b.getValue() - a.getValue()).limit(8)
                .forEach(en -> System.out.printf("  %08X %d%n", en.getKey(), en.getValue()));
        if (io) e.io.dumpCounts(System.out);
        System.out.println(code == 0 ? "RESULT: OK" : "RESULT: FAILED (code " + code + ")");
        System.exit(code);
    }

    /** Fictitious return address: the PC arrives there when the called function returns (never executed). */
    static final int RETOUR_APPEL = 0x83FFFFF0;
    /** Top of the private stack of the calls (page never touched by the firmware in the emulator, seen with "pages"). */
    static final int PILE_APPEL = 0x83FF0000;

    /**
     * appel <adr> [r4] [r5] [r6] [r7]: executes a function of the firmware until its return, like a
     * CALL of the code, but from the scenario. Interrupts masked during the call (the kernel does not
     * switch tasks in the middle); all the registers, PS and PC are restored identically.
     */
    static void appel(D40Emu e, String[] w) throws EmulationException {
        while (e.inDelaySlot()) e.step();          // never in the middle of a delay slot
        com.nikonhacker.disassembly.fr.FrCPUState c = e.cpu;
        int ps = c.getPS(), pc = c.pc;
        int[] regs = new int[com.nikonhacker.disassembly.fr.FrCPUState.NUM_STD_REGISTERS];
        for (int k = 0; k < regs.length; k++) regs[k] = c.getReg(k);
        int sp = c.getReg(15);
        c.I = 0;
        for (int k = 2; k < w.length && k < 6; k++) e.setR(4 + k - 2, adr(w[k]));
        e.setR(15, PILE_APPEL);
        e.setR(com.nikonhacker.disassembly.fr.FrCPUState.RP, RETOUR_APPEL);
        c.pc = adr(w[1]);
        long n = 0;
        while (c.pc != RETOUR_APPEL || e.inDelaySlot()) {
            e.step();
            if (++n > 200_000_000L) throw new D40Emu.Garde("call " + w[1] + ": no return after 200 M instructions");
        }
        int r4 = e.r(4), spFin = e.r(15);
        c.setPS(ps, false);
        for (int k = 0; k < regs.length; k++) if (k != 15) c.setReg(k, regs[k]);
        c.setReg(15, sp);
        c.pc = pc;
        System.out.printf("  return from %s after %d instructions: R4=%08X, stack %s%n", w[1], n, r4,
                spFin == PILE_APPEL ? "rendue" : String.format("SHIFTED (%08X instead of %08X)", spFin, PILE_APPEL));
        if (spFin != PILE_APPEL) throw new D40Emu.Garde("call " + w[1] + ": the stack is not restored");
    }

    static String hexKeys(Map<Integer, Integer> m) {
        StringBuilder sb = new StringBuilder("{");
        m.forEach((k, v) -> sb.append(String.format("%s%X=%d", sb.length() > 1 ? ", " : "", k, v)));
        return sb.append("}").toString();
    }
}
