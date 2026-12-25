package com.nikonhacker.emu;

import java.util.*;

/**
 * Fake B processor, connected to the link of the emulated real A (study, stage 2).
 *
 * A side (read in the code, October 2026): serial link 0 of the A (0x60 SSR0, 0x61 SIDR0/SODR0, 0x62 SCR0,
 * 0x63 SMR0 = 0xB2: synchronous, internal clock output, so the A is the clock master; 0xDA868),
 * U-timer 0x64 = 0x0F. Task 8 of the A (0xD9F90): one exchange per byte; the A writes SODR0 (0xDA8A8) when the
 * B has signaled that it is ready (edge on the A's external interrupt 4, IRQ 0x14, handler 0xD9F34 at
 * rest, 0xDA4C8 during the exchange, provided that PDR0 bit 4 = 0); on reception (IRQ 0x1B,
 * handler 0xDA544) it takes 0xFF − byte. Table of the 48 commands on the A side: 0xFB528 (12 bytes:
 * length A→B, length B→A, ?, ?, variable, buffer).
 *
 * The fake B follows the format seen on the B side (FakeA): [command][length][data…][check], then zeros as long
 * as the A runs the clock. Inversion on the wire: adjustable (inverser = true: the B emits ~byte).
 */
public class FakeB {
    final AEmu e;
    public boolean log = true;
    public boolean inverser = true;
    /** Check: 0 = 0xFF − (cmd + n + Σ data), 1 = 0xFF − (n + Σ data), 2 = 0xFF − Σ data. */
    public int modeControle = 0;
    public final Deque<int[]> file = new ArrayDeque<>();
    public final List<String> journal = new ArrayList<>();
    int[] cur = null; int pos = 0, totalAB = 0;
    /** Bytes emitted by the A during the exchange in progress (the last complete A→B block is in dernierBloc). */
    public final List<Integer> recuA = new ArrayList<>();
    public final Map<Integer, int[]> blocsRecus = new TreeMap<>();
    long pret = -1;               // due time of the next "B ready" edge
    public int delaiPret = 300;   // instructions between the reception of a byte and the next edge (hypothesis)
    public long octets = 0;
    final StringBuilder recuDuA = new StringBuilder(), envoyeAuA = new StringBuilder();

    /** Line from the B to the A, read at PDR0 bit 4 and connected to the A's external interrupt 4 (falling edge,
     *  ELVR = 11): 1 at rest, 0 during an exchange; each falling edge = "the B is ready". */
    public int ligne = 1;
    long dernierOctet = -1;
    public int finSilence = 20000;   // instructions without a byte: exchange finished, the line goes back up
    public boolean repondreAuA = true; // answer the A's request line (PDR E bit 3) with a command 0

    FakeB(AEmu e) {
        this.e = e; e.io.fakeB = this;
        e.io.overrides.put(0x00, v -> (v & ~0x10) | (ligne << 4));
    }

    void pretB() { ligne = 1; ligne = 0; e.io.frontExterne(4); }

    public void envoyer(int cmd, byte[] d) {
        int n = d.length;
        int[] t = new int[n + 3];
        t[0] = cmd; t[1] = n;
        int s = modeControle == 0 ? cmd + n : modeControle == 1 ? n : 0;
        for (int k = 0; k < n; k++) { t[2 + k] = d[k] & 0xFF; s += d[k] & 0xFF; }
        t[n + 2] = (0xFF - s) & 0xFF;
        file.add(t);
    }

    /** The A has run the clock for one byte: it emits a, the B's byte is returned (as on the wire). */
    int octet(int a) {
        octets++;
        int b = 0;
        if (cur != null && pos < cur.length) b = cur[pos];
        // Direction A→B (the B has sent nothing: command 0): the A emits request, n, n bytes, check; the B returns
        // zeros then, at the last byte (position n + 4), its check (sum of its bytes = 0xFF), as
        // the A does in the other direction (seen on command 0x05).
        if (cur != null && cur.length == 1 && pos == 1) totalAB = a + 5;
        if (cur != null && cur.length == 1 && totalAB > 0 && pos == totalAB - 1) b = 0xFF;
        if (pos == 0) recuA.clear();
        recuA.add(a);
        pos++;
        dernierOctet = e.steps;
        recuDuA.append(String.format(" %02X", a));
        envoyeAuA.append(String.format(" %02X", b));
        if (log) e.log.printf("  link: byte %d, A emits %02X, B emits %02X (instruction %d)%n", pos - 1, a, b, e.steps);
        pret = e.steps + delaiPret;
        return inverser ? (~b) & 0xFF : b;
    }

    void tick() {
        if (cur == null && (e.rd8(0x41) & 0x10) != 0) {
            boolean requeteA = repondreAuA && (e.rd8(0x0E) & 0x08) != 0;
            if (!file.isEmpty() || requeteA) {
                cur = file.isEmpty() ? new int[]{0} : file.poll(); pos = 0; totalAB = 0;
                recuDuA.setLength(0); envoyeAuA.setLength(0);
                if (log) e.log.printf("  link: the B opens an exchange, command %02X%s (instruction %d)%n", cur[0],
                        requeteA ? " (request line of the A raised)" : "", e.steps);
                dernierOctet = e.steps;
                pretB();
            }
        }
        if (pret >= 0 && e.steps >= pret) {
            pret = -1;
            pretB();   // remembered in EIRR even if the A has not allowed it yet (ENIR)
        }
        if (cur != null && pret < 0 && e.steps - dernierOctet > finSilence) {
            ligne = 1;
            fin();
        }
    }

    public void fin() {
        if (cur != null && cur.length == 1 && recuA.size() >= 2 && recuA.get(0) != 0) {
            int n = recuA.get(1), s = 0;
            int[] d = new int[n];
            for (int k = 0; k < n && k + 2 < recuA.size(); k++) d[k] = recuA.get(k + 2);
            for (int k = 0; k < Math.min(recuA.size(), n + 3); k++) s += recuA.get(k);
            blocsRecus.put(recuA.get(0), d);
            if (log) e.log.printf("  link: block A→B %02X of %d bytes, checksum %s%n", recuA.get(0), n, (s & 0xFF) == 0xFF ? "bonne" : "FAUSSE");
        }
        totalAB = 0;
        if (cur != null) {
            String j = String.format("exchange %02X: B ->%s | A ->%s", cur[0], envoyeAuA, recuDuA);
            journal.add(j);
            if (log) e.log.println("  link: end, " + j + String.format(" (instruction %d)", e.steps));
        }
        cur = null;
    }
}
