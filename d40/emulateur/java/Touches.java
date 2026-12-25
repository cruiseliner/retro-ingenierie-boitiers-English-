package com.nikonhacker.emu;

import java.util.*;

/**
 * Buttons of the camera, as task 15 (0x4D896) reads them in FUN_0004e2b6:
 *  - port 0x5000010C of the B (active at 0), bits 0-5 -> bits 24-29 of the button word;
 *  - command 0x11 sent by the A (9 bytes, copied to 0x83CE98EC..) -> bits 4-15.
 * The names marked "?" are hypotheses to be confirmed by looking at the screen.
 */
public class Touches {
    /** name -> {source (0 = port of the B, 1..3 = byte 0..2 of command 0x11), mask} */
    public static final Map<String, int[]> K = new LinkedHashMap<>();
    static {
        K.put("menu", new int[]{0, 0x04});     // word 0x04000000 -> FUN_0004c570 (opens the menu): verified by the code
        K.put("play", new int[]{0, 0x02});     // 0x02000000 -> FUN_0004c4dc (playback): verified by the code
        K.put("b08", new int[]{0, 0x08});      // 0x08000000 -> FUN_0004c5b0 / c456
        K.put("info", new int[]{0, 0x10});     // 0x10000000 -> FUN_0004c456(0) (info screen)?
        K.put("b01", new int[]{0, 0x01});
        K.put("ok", new int[]{0, 0x20});       // 0x20000000: verified (confirms the choice in a submenu, 0x83CE957F changes)
        K.put("left", new int[]{1, 0x40});     // 0x4000: verified on the screen (menu)
        K.put("right", new int[]{1, 0x80});    // 0x8000: verified on the screen (menu)
        K.put("up", new int[]{1, 0x20});       // 0x2000: verified on the screen (menu)
        K.put("down", new int[]{1, 0x10});     // 0x1000: verified on the screen (menu)
        K.put("a0_02", new int[]{1, 0x02});    // 0x0800
        K.put("a0_01", new int[]{1, 0x01});    // 0x0020: leaves the menu for the info screen (shutter button half-pressed?)
        K.put("a0_04", new int[]{1, 0x04});    // 0x0040
        K.put("a1_02", new int[]{2, 0x02});    // 0x0200
        K.put("a1_01", new int[]{2, 0x01});    // 0x0100
        K.put("a1_10", new int[]{2, 0x10});    // 0x0010
        K.put("a2_80", new int[]{3, 0x80});    // 0x0080
    }

    public static void set(D40Emu e, String name, boolean down) {
        int[] k = K.get(name);
        if (k == null) throw new IllegalArgumentException("unknown button: " + name + " (known: " + K.keySet() + ")");
        if (k[0] == 0) {
            if (down) e.io.portCKeys |= k[1]; else e.io.portCKeys &= ~k[1];
        } else {
            byte[] d = e.io.fakeA.data.computeIfAbsent(0x11, c -> new byte[9]);
            d[1] |= 0x08; // bit expected by task 21
            int i = k[0] - 1;
            if (down) d[i] |= k[1]; else d[i] &= ~k[1];
            e.io.fakeA.requests.add(0x11);
        }
    }
}
