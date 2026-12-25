package com.nikonhacker.emu;

import com.nikonhacker.disassembly.fr.FrCPUState;
import com.nikonhacker.emu.memory.DebuggableMemory;
import com.nikonhacker.emu.memory.listener.MemoryActivityListener;

import java.io.*;
import java.util.*;

/**
 * Launcher of the emulator of the D200's processor B (function calls, no startup).
 *
 *   D200Boot <B2000201.bin> --script f.txt
 *   D200Boot <B2000201.bin> --disasm <address> <n>
 *
 * Exit codes: 0 everything conforms, 1 a check (expect…) does not hold, 2 guard (undefined
 * instruction, delay slot, execution outside code, write to ROM, call to the kernel, stack not returned),
 * 3 other exception.
 *
 * Numbers: 0x… in hexadecimal, otherwise decimal, "-" sign accepted (-223, -0xDF). Addresses are written as 0x….
 *
 * Scenario language (one command per line, "#" starts a comment):
 *   titre <text>                      display a subheading
 *   peek|peek16|peek32 <adr> [n]      display n bytes, halfwords, words (with their signed value)
 *   poke8|poke16|poke32 <adr> <v>…    write one or more consecutive values
 *   remplir <adr> <n> <byte>          write the byte n times
 *   copier <src> <dst> <n>            copy n bytes
 *   charger <file> <adr>              copy a file into memory (relative path: from the scenario's folder)
 *   expect8|expect16|expect32 <adr> <v>…   verify one or more consecutive values (code 1 otherwise)
 *   expectegal <a> <b> <n>            n identical bytes at a and b
 *   expectdemi <half> <bytes> <n>     n halfwords at <half> equal to the n bytes at <bytes> (8-bit curve copied
 *                                     as halfwords into the chip's registers)
 *   expectcourbe <half> <thresholds>  the 4096 halfwords at <half> are the expanded curve of the 256 16-bit thresholds
 *                                     at <thresholds> (output k for the inputs up to threshold k, like FUN_0005df82,
 *                                     rewritten here independently)
 *   expectconv <reg> <src> <n> <size> <bit>   the n halfwords at <reg> are the n signed values of <size>
 *                                     bytes (2 or 4) at <src>, converted to sign and magnitude: v if v >= 0,
 *                                     <bit> | -v otherwise; also fails if |v| >= <bit> (the format cannot carry it)
 *   appel <adr> [r4 r5 r6 r7]         run a function until it returns, like a CALL: interrupts
 *                                     masked, separate stack (0x9FFF0000), registers, PS and PC restored; guard if the
 *                                     stack is not returned
 *   retour <adr> <value>              the function at adr immediately returns value in R4
 *   noyau ok|garde                    INT #0x40: immediate logged E_OK return, or guard (default)
 *   watch <adr>…                      log each pass of the PC
 *   watchw <adr> <n> [max]            log the code's writes in a range
 *   lectures <name> <adr> <n>         note what the code reads in the range before having written it
 *   bilanlectures                     display, for each range followed, the bytes read before being written
 *   dis <adr> <n> | regs              disassemble, registers
 *   macro <name> … fin                store a sequence of commands; jouer <name> replays it
 *   balayage <macro> <ldi8> <from> <to> <reg> <bit> brut|signe
 *                                     for each v from <from> to <to>: place LDI:8 #v at <ldi8> (same destination
 *                                     register), play the macro without displaying anything, then compare the halfword at
 *                                     <reg> with the sign and magnitude conversion of v read as is (brut, 0 to 255) or
 *                                     sign-extended (signe, −128 to 127, as with EXTSB); the original instruction
 *                                     is put back at the end
 */
public class D200Boot {
    static long val(String s) {
        boolean neg = s.startsWith("-");
        if (neg || s.startsWith("+")) s = s.substring(1);
        long v = s.toLowerCase().startsWith("0x") ? Long.parseLong(s.substring(2), 16) : Long.parseLong(s);
        return neg ? -v : v;
    }
    static int adr(String s) { return (int) val(s); }

    static PrintStream out = System.out;
    static boolean muet = false;
    static void dire(String f, Object... a) { if (!muet) out.printf(f + "%n", a); }

    static int controles = 0, echecs = 0;
    static void controle(boolean ok, String f, Object... a) {
        controles++;
        if (!ok) echecs++;
        if (!muet || !ok) out.printf("  " + (ok ? "OK" : "FAILED") + " : " + f + "%n", a);
    }

    static final Map<String, List<String>> macros = new LinkedHashMap<>();
    static File dossierScenario = new File(".");

    public static void main(String[] args) throws Exception {
        File fw = new File(args[0]);
        String scriptFile = null;
        D200Emu e = new D200Emu(fw, System.out);
        for (int i = 1; i < args.length; i++) {
            if (args[i].equals("--disasm")) { System.out.print(e.disasm(adr(args[i + 1]), Integer.parseInt(args[i + 2]))); return; }
            if (args[i].equals("--script")) scriptFile = args[++i];
        }
        if (scriptFile == null) { System.out.println("--script missing"); System.exit(3); }
        dossierScenario = new File(scriptFile).getAbsoluteFile().getParentFile();
        List<String> script = new ArrayList<>();
        for (String l : java.nio.file.Files.readAllLines(new File(scriptFile).toPath())) {
            l = l.replaceAll("#.*", "").trim();
            if (!l.isEmpty()) script.add(l);
        }
        System.out.printf("firmware : %s%n", fw.getAbsolutePath());
        int code = 0;
        long t0 = System.currentTimeMillis();
        try {
            executer(e, script);
            if (echecs > 0) code = 1;
        } catch (D200Emu.Garde g) {
            System.out.println("STOP, GUARD: " + g.getMessage());
            System.out.println(e.regs());
            System.out.println("64 derniers PC :" + e.derniersPc());
            code = 2;
        } catch (Throwable t) {
            System.out.println("STOP on exception: " + t);
            t.printStackTrace(System.out);
            System.out.println(e.regs());
            code = 3;
        }
        long dt = System.currentTimeMillis() - t0;
        System.out.printf("== summary: %d checks, %d failure(s); %.3f M instructions in %.1f s%n", controles, echecs, e.steps / 1e6, dt / 1000.0);
        if (!e.appelsNoyau.isEmpty()) System.out.println("calls to the kernel replaced with E_OK: " + e.appelsNoyau);
        System.out.println(code == 0 ? "RESULT: OK" : "RESULT: FAILED (code " + code + ")");
        System.exit(code);
    }

    static void executer(D200Emu e, List<String> script) throws Exception {
        for (int i = 0; i < script.size(); i++) {
            String cmd = script.get(i);
            String[] w = cmd.split("\\s+");
            if (w[0].equals("macro")) {
                List<String> corps = new ArrayList<>();
                while (!script.get(++i).equals("fin")) corps.add(script.get(i));
                macros.put(w[1], corps);
                continue;
            }
            if (w[0].equals("titre")) { dire("%n===== %s", cmd.substring(6)); continue; }
            dire("> %s", cmd);
            commande(e, w, cmd);
        }
    }

    static void commande(D200Emu e, String[] w, String cmd) throws Exception {
        switch (w[0]) {
            case "peek": case "peek16": case "peek32": {
                int a = adr(w[1]), n = w.length > 2 ? adr(w[2]) : 1;
                int t = w[0].equals("peek") ? 1 : w[0].equals("peek16") ? 2 : 4;
                StringBuilder sb = new StringBuilder(String.format("  %08X :", a));
                for (int k = 0; k < n; k++) {
                    int b = a + k * t;
                    if (t == 1) sb.append(String.format(" %02X", e.rd8(b)));
                    else if (t == 2) sb.append(String.format(" %04X(%d)", e.rd16(b), (short) e.rd16(b)));
                    else sb.append(String.format(" %08X(%d)", e.rd32(b), e.rd32(b)));
                }
                dire("%s", sb);
                break;
            }
            case "poke8": case "poke16": case "poke32": {
                int a = adr(w[1]), t = w[0].equals("poke8") ? 1 : w[0].equals("poke16") ? 2 : 4;
                for (int k = 2; k < w.length; k++, a += t) {
                    int v = (int) val(w[k]);
                    if (t == 1) e.wr8(a, v); else if (t == 2) e.wr16(a, v); else e.wr32(a, v);
                }
                break;
            }
            case "remplir": { int a = adr(w[1]), n = adr(w[2]), v = adr(w[3]); for (int k = 0; k < n; k++) e.wr8(a + k, v); break; }
            case "copier": { int a = adr(w[1]), d = adr(w[2]), n = adr(w[3]); for (int k = 0; k < n; k++) e.wr8(d + k, e.rd8(a + k)); break; }
            case "charger": {
                String chemin = w[1].startsWith("~/") ? System.getProperty("user.home") + w[1].substring(1) : w[1];
                File f = new File(chemin).isAbsolute() ? new File(chemin) : new File(dossierScenario, chemin);
                byte[] b = java.nio.file.Files.readAllBytes(f.toPath());
                int a = adr(w[2]);
                for (int k = 0; k < b.length; k++) e.wr8(a + k, b[k] & 0xFF);
                dire("  %d bytes loaded at %08X", b.length, a);
                break;
            }
            case "expect8": case "expect16": case "expect32": {
                int a = adr(w[1]), t = w[0].equals("expect8") ? 1 : w[0].equals("expect16") ? 2 : 4;
                long masque = t == 1 ? 0xFF : t == 2 ? 0xFFFF : 0xFFFFFFFFL;
                for (int k = 2; k < w.length; k++, a += t) {
                    long att = val(w[k]) & masque;
                    long v = (t == 1 ? e.rd8(a) : t == 2 ? e.rd16(a) : e.rd32(a)) & masque;
                    long sv = t == 1 ? (byte) v : t == 2 ? (short) v : (int) v;
                    controle(v == att, "%s %08X = 0x%0" + (2 * t) + "X (%d), expected %s", t == 1 ? "octet" : t == 2 ? "demi-mot" : "mot", a, v, sv, w[k]);
                }
                break;
            }
            case "expectegal": {
                int a = adr(w[1]), b = adr(w[2]), n = adr(w[3]), diff = -1;
                for (int k = 0; k < n && diff < 0; k++) if (e.rd8(a + k) != e.rd8(b + k)) diff = k;
                if (diff < 0) controle(true, "%d identical bytes at %s and %s", n, w[1], w[2]);
                else controle(false, "%s and %s differ at +%d (%02X instead of %02X)", w[1], w[2], diff, e.rd8(a + diff), e.rd8(b + diff));
                break;
            }
            case "expectdemi": {
                int a = adr(w[1]), b = adr(w[2]), n = adr(w[3]), diff = -1;
                for (int k = 0; k < n && diff < 0; k++) if (e.rd16(a + 2 * k) != e.rd8(b + k)) diff = k;
                if (diff < 0) controle(true, "%d halfwords at %s = the %d bytes at %s (first %04X, last %04X)", n, w[1], n, w[2],
                        e.rd16(a), e.rd16(a + 2 * (n - 1)));
                else controle(false, "halfword %d at %s = %04X, byte at %s = %02X", diff, w[1], e.rd16(a + 2 * diff), w[2], e.rd8(b + diff));
                break;
            }
            case "expectcourbe": { // expectcourbe <half> <thresholds>: 256 16-bit thresholds expanded like FUN_0005df82
                int a = adr(w[1]), s = adr(w[2]), i = 0, diff = -1;
                int[] lut = new int[4096];
                for (int k = 0; k < 256; k++) {
                    int seuil = Math.min(e.rd16(s + 2 * k), 0xFFF);
                    for (; i <= seuil; i++) lut[i] = k;
                }
                for (int k = 0; k < 4096 && diff < 0; k++) if (e.rd16(a + 2 * k) != lut[k]) diff = k;
                if (diff < 0) controle(true, "4096 halfwords at %s = expanded curve of the thresholds at %s (input 2048 -> %d, 4095 -> %d)",
                        w[1], w[2], lut[2048], lut[4095]);
                else controle(false, "halfword %d at %s = %04X, expanded curve of the thresholds at %s: %d", diff, w[1], e.rd16(a + 2 * diff), w[2], lut[diff]);
                break;
            }
            case "expectconv": {
                int reg = adr(w[1]), src = adr(w[2]), n = adr(w[3]), t = adr(w[4]), bit = adr(w[5]);
                for (int k = 0; k < n; k++) {
                    int v = t == 2 ? (short) e.rd16(src + 2 * k) : e.rd32(src + 4 * k);
                    int att = v >= 0 ? v : (bit | -v), lu = e.rd16(reg + 2 * k);
                    boolean porte = Math.abs(v) < bit;
                    controle(porte && lu == att, "%08X = 0x%04X ; source %08X = %d -> 0x%04X%s", reg + 2 * k, lu, src + t * k, v, att & 0xFFFF,
                            porte ? "" : String.format(" (hors format : |v| >= 0x%X)", bit));
                }
                break;
            }
            case "appel": appel(e, w); break;
            case "retour": {
                final int a = adr(w[1]), v = adr(w[2]);
                e.hooks.put(a, em -> { em.setR(4, v); em.cpu.pc = em.r(FrCPUState.RP); return true; });
                break;
            }
            case "noyau": e.noyauOk = w[1].equals("ok"); break;
            case "watch":
                for (int k = 1; k < w.length; k++) {
                    final int a = adr(w[k]);
                    e.hooks.put(a, em -> {
                        dire("  passage %08X RP=%08X R4=%08X R5=%08X R6=%08X (%d)", a, em.r(FrCPUState.RP), em.r(4), em.r(5), em.r(6), em.steps);
                        return false;
                    });
                }
                break;
            case "watchw": e.memory.addActivityListener(new Surveillance200(e, adr(w[1]), adr(w[2]), w.length > 3 ? Integer.parseInt(w[3]) : 50)); break;
            case "lectures": e.tracer(w[1], adr(w[2]), adr(w[3])); break;
            case "bilanlectures":
                for (D200Emu.Lectures l : e.traceurs) dire("  %s (%08X, %d bytes), read before being written: %s", l.nom, l.a0, l.a1 - l.a0, l.plages());
                break;
            case "dis": dire("%s", e.disasm(adr(w[1]), Integer.parseInt(w[2]))); break;
            case "regs": dire("  %s", e.regs()); break;
            case "jouer": {
                List<String> corps = macros.get(w[1]);
                if (corps == null) throw new IllegalArgumentException("macro inconnue : " + w[1]);
                executer(e, corps);
                break;
            }
            case "balayage": balayage(e, w); break;
            default: throw new IllegalArgumentException("commande inconnue : " + cmd);
        }
    }

    /** balayage <macro> <ldi8> <from> <to> <reg> <bit> brut|signe */
    static void balayage(D200Emu e, String[] w) throws Exception {
        int ldi = adr(w[2]), de = adr(w[3]), a = adr(w[4]), reg = adr(w[5]), bit = adr(w[6]);
        boolean signe = w[7].equals("signe");
        int orig = e.rd16(ldi);
        if ((orig & 0xF000) != 0xC000) throw new IllegalArgumentException(String.format("%08X is not an LDI:8 (%04X)", ldi, orig));
        int c0 = controles, f0 = echecs, premierEchec = -1;
        StringBuilder exemples = new StringBuilder();
        for (int v = de; v <= a; v++) {
            e.wr16(ldi, (orig & 0xF00F) | (v << 4));
            int f = echecs;
            boolean m = muet;
            muet = true;
            try { executer(e, macros.get(w[1])); } finally { muet = m; }
            int charge = signe ? (byte) v : v;
            int att = charge >= 0 ? charge : (bit | -charge), lu = e.rd16(reg);
            controles++;
            if (lu != att) { echecs++; if (premierEchec < 0) premierEchec = v; }
            if (echecs != f && premierEchec < 0) premierEchec = v;
            if (v == de || v == a || v == 127 || v == 128 || v == 255 || lu != att)
                if (exemples.length() < 400) exemples.append(String.format(" %d->%04X", v, lu));
        }
        e.wr16(ldi, orig);
        boolean ok = echecs == f0;
        out.printf("  %s: sweep of LDI:8 at %08X, v = %d to %d (%s), halfword %08X = %s: %d checks%s%n",
                ok ? "OK" : "FAILED", ldi, de, a, signe ? "sign-extended" : "brut", reg,
                signe ? "sign and magnitude of v sign-extended" : "v", controles - c0,
                ok ? "" : String.format(", %d failure(s), first at v = %d", echecs - f0, premierEchec));
        out.printf("    values read:%s%n", exemples);
    }

    /** Dummy return address (never executed) and private stack of the call: outside the D200's real RAM
     *  (0x90000000-0x97FFFFFF, hypothesis), which the emulator accepts like any data address. */
    static final int RETOUR_APPEL = 0x9FFFFFF0, PILE_APPEL = 0x9FFF0000;

    static void appel(D200Emu e, String[] w) throws EmulationException {
        while (e.inDelaySlot()) e.step();
        FrCPUState c = e.cpu;
        int ps = c.getPS(), pc = c.pc;
        int[] regs = new int[FrCPUState.NUM_STD_REGISTERS];
        for (int k = 0; k < regs.length; k++) regs[k] = c.getReg(k);
        int sp = c.getReg(15);
        c.I = 0;
        for (int k = 2; k < w.length && k < 6; k++) e.setR(4 + k - 2, adr(w[k]));
        e.setR(15, PILE_APPEL);
        e.setR(FrCPUState.RP, RETOUR_APPEL);
        c.pc = adr(w[1]);
        long n = 0;
        int spMin = PILE_APPEL;
        while (c.pc != RETOUR_APPEL || e.inDelaySlot()) {
            e.step();
            if (e.r(15) < spMin) spMin = e.r(15);
            if (++n > 50_000_000L) throw new D200Emu.Garde("call " + w[1] + ": no return after 50 M instructions");
        }
        int r4 = e.r(4), spFin = e.r(15);
        c.setPS(ps, false);
        for (int k = 0; k < regs.length; k++) if (k != 15) c.setReg(k, regs[k]);
        c.setReg(15, sp);
        c.pc = pc;
        dire("  return from %s after %d instructions: R4=%08X, stack %s, max depth %d bytes", w[1], n, r4,
                spFin == PILE_APPEL ? "rendue" : String.format("SHIFTED (%08X)", spFin), PILE_APPEL - spMin);
        if (spFin != PILE_APPEL) throw new D200Emu.Garde("call " + w[1] + ": the stack is not returned");
    }

    /** watchw: log of the code's writes in a range (PC, RP, value). */
    static class Surveillance200 implements MemoryActivityListener {
        final D200Emu e; final int a0, a1; int reste;
        Surveillance200(D200Emu e, int a, int n, int max) { this.e = e; a0 = a; a1 = a + n; reste = max; }
        public boolean matches(int a) { return a + 3 >= a0 && a < a1; }
        public boolean isReadOnly() { return false; }
        void note(int a, int v, int size) {
            if (a + size <= a0 || a >= a1 || reste <= 0) return;
            reste--;
            dire("  write %08X <- %0" + (size * 2) + "X PC=%08X RP=%08X (%d)", a, v, e.cpu.pc, e.r(FrCPUState.RP), e.steps);
        }
        public Byte onLoadData8(byte[] p, int a, byte v, DebuggableMemory.AccessSource s) { return null; }
        public Integer onLoadData16(byte[] p, int a, int v, DebuggableMemory.AccessSource s) { return null; }
        public Integer onLoadData32(byte[] p, int a, int v, DebuggableMemory.AccessSource s) { return null; }
        public void onLoadInstruction8(byte[] p, int a, byte v, DebuggableMemory.AccessSource s) {}
        public void onLoadInstruction16(byte[] p, int a, int v, DebuggableMemory.AccessSource s) {}
        public void onLoadInstruction32(byte[] p, int a, int v, DebuggableMemory.AccessSource s) {}
        public void onStore8(byte[] p, int a, byte v, DebuggableMemory.AccessSource s) { note(a, v & 0xFF, 1); }
        public void onStore16(byte[] p, int a, int v, DebuggableMemory.AccessSource s) { note(a, v & 0xFFFF, 2); }
        public void onStore32(byte[] p, int a, int v, DebuggableMemory.AccessSource s) { note(a, v, 4); }
    }
}
