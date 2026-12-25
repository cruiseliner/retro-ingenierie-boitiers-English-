package com.nikonhacker.emu;

import com.nikonhacker.disassembly.OutputOption;
import com.nikonhacker.disassembly.fr.FrCPUState;
import com.nikonhacker.emu.memory.DebuggableMemory;
import com.nikonhacker.emu.peripherials.interruptController.fr.FrInterruptController;

import java.io.*;
import java.util.*;

/**
 * Emulator of the Nikon D40's A processor (AD400111 firmware, exposure), without an interface.
 * Same FR core as D40Emu (nikon-firmware-tools); memory map of the A:
 *  - 0x00000-0x00FFF: internal registers of the microcontroller (AIo);
 *  - 0x3C000-0x3FFFF: internal RAM (16 KB, variables, stacks);
 *  - 0xC0000-0xFFFFF: internal flash (the AD400111.bin file, vectors at 0xFFC00, reset 0xC0042).
 * Feasibility study (October 2026), working copy: nothing here is in the repository.
 */
public class AEmu {
    public static final int BASE = 0xC0000, FIN_ROM = 0x100000;
    public static final int RAM0 = 0x3C000, RAM1 = 0x40000;

    public final DebuggableMemory memory = new DebuggableMemory(false);
    public final FrCPUState cpu;
    public final Platform platform;
    public final FrInterruptController intc;
    public final FrEmulator emu;
    public final AIo io;
    public long steps = 0;
    public interface HookA { /** @return true to skip the instruction (the hook has moved the PC) */ boolean run(AEmu e); }
    public final Map<Integer, HookA> hooks = new HashMap<>();
    public final PrintStream log;
    public boolean traceSyscalls = false;
    public final Map<String, Integer> syscallCounts = new TreeMap<>();
    /** sta_tsk seen: {task number, start code, instruction, PC}. */
    public final List<long[]> staTsk = new ArrayList<>();
    /** First pass through each blocking call (wai_flg, slp_tsk…): name -> instruction. */
    public final Map<String, Long> premiersBloquants = new LinkedHashMap<>();
    public java.util.function.Consumer<AEmu> onSyscall = null;
    public boolean gardes = true;
    public final Set<Integer> horsRomSignale = new HashSet<>();

    public AEmu(File firmware, PrintStream log) throws IOException {
        this.log = log;
        memory.loadFile(firmware, BASE, false);
        int reset = memory.load32(0xFFFFC, null);   // vector 0 (default TBR 0xFFC00)
        cpu = new FrCPUState(reset);
        MasterClock clock = new MasterClock();
        platform = new Platform(clock);
        platform.setCpuState(cpu);
        platform.setMemory(memory);
        intc = new FrInterruptController(platform);
        platform.setInterruptController(intc);
        emu = new FrEmulator(platform);
        emu.setContext(memory, cpu, intc);
        emu.setOutputOptions(EnumSet.noneOf(OutputOption.class));
        io = new AIo(this);
        memory.addActivityListener(io);
        memory.addActivityListener(new GardeFlash());
        // Stacks of the 12 tasks: word 5 of table 0xFEB0C = location of the initial context (0x50 bytes popped
        // at the first launch), hence real top = word 5 + 0x50 (seen: R15 = word 5 + 0x50 at the entry of each
        // task; task 12 ends at 0x3FFFC, end of the RAM). Hypothesis: contiguous stacks, task n
        // goes down to the top of task n − 1, task 1 down to that of the idle task (0x3F2CC).
        for (int n = 1; n <= 12; n++) {
            pileHaut[n] = rd32(0xFEB10 + 28 * (n - 1) + 20) + 0x50;
            pileBas[n] = n == 1 ? 0x3F2CC : pileHaut[n - 1];
            pileMin[n] = pileHaut[n];
        }
    }

    // ---- Guards specific to the A (in addition to the three of D40Emu) ----
    /** Guard 4: stack of each task (16 KB of RAM, stacks of 176 to 368 bytes). */
    public final int[] pileHaut = new int[13], pileBas = new int[13], pileMin = new int[13], pileMax = new int[13], pileMaxPc = new int[13];
    public boolean gardePile = true;
    int tacheDeTcb(int t) { for (int n = 1; n <= 12; n++) if (tcb(n) == t) return n; return 0; }
    void verifierPile() {
        if (cpu.getS() != 1) return;                     // system stack (interrupts): not followed
        if (cpu.pc >= 0xFEB00 && cpu.pc < 0xFFC00) return; // kernel (task switch in progress)
        int n = tacheDeTcb(rd32(0x3EB60));
        if (n == 0) return;
        int sp = r(15);
        if (sp < pileMin[n] && sp >= pileBas[n] - 0x400) pileMin[n] = sp;
        if (sp > pileMax[n] && sp < RAM1) { pileMax[n] = sp; pileMaxPc[n] = cpu.pc; }
        if (gardePile && sp < pileBas[n] && sp >= RAM0)
            throw new D40Emu.Garde(String.format("stack overflow, task %d: R15 = %05X below the bottom %05X (top %05X) at %05X",
                    n, sp, pileBas[n], pileHaut[n], cpu.pc));
    }
    public String marges() {
        StringBuilder sb = new StringBuilder("  stack of the tasks (used / size, bytes):");
        for (int n = 1; n <= 12; n++)
            if (pileMax[n] != 0) sb.append(String.format(" t%d %d/%d%s", n, pileHaut[n] - pileMin[n], pileHaut[n] - pileBas[n],
                    pileMax[n] > pileHaut[n] ? String.format(" (R15 up to %05X, above the top, at %05X)", pileMax[n], pileMaxPc[n]) : ""));
        return sb.toString();
    }

    /** Guard 5: the code never writes into its flash (0xC0000-0xFFFFF); the "poke" commands of the scenarios do. */
    class GardeFlash implements com.nikonhacker.emu.memory.listener.MemoryActivityListener {
        public boolean matches(int a) { return a >= BASE && a < FIN_ROM; }
        public boolean isReadOnly() { return false; }
        public Byte onLoadData8(byte[] p, int a, byte v, DebuggableMemory.AccessSource s) { return null; }
        public Integer onLoadData16(byte[] p, int a, int v, DebuggableMemory.AccessSource s) { return null; }
        public Integer onLoadData32(byte[] p, int a, int v, DebuggableMemory.AccessSource s) { return null; }
        public void onLoadInstruction8(byte[] p, int a, byte v, DebuggableMemory.AccessSource s) {}
        public void onLoadInstruction16(byte[] p, int a, int v, DebuggableMemory.AccessSource s) {}
        public void onLoadInstruction32(byte[] p, int a, int v, DebuggableMemory.AccessSource s) {}
        void w(int a) { if (gardes) throw new D40Emu.Garde(String.format("write into the A's flash at %05X from %05X", a, cpu.pc)); }
        public void onStore8(byte[] p, int a, byte v, DebuggableMemory.AccessSource s) { w(a); }
        public void onStore16(byte[] p, int a, int v, DebuggableMemory.AccessSource s) { w(a); }
        public void onStore32(byte[] p, int a, int v, DebuggableMemory.AccessSource s) { w(a); }
    }

    // ---- Serial EEPROM of the A, simulated at the level of the functions of task 5 (HLE) ----
    // Task 5 (0xD452C) receives through rcv_msg {EEPROM address (bit 15 = read), RAM address, length} at
    // 0x3D4F8/FA/FC, then reads (0xD4894) or writes (0xD461E) over the synchronous link 0xB8-0xBF and the DMA, not
    // emulated: these two functions are replaced with a copy from/to this image (32 KB, 15-bit addresses).
    public final byte[] eeprom = new byte[0x8000];
    public long eepromLectures = 0, eepromEcritures = 0;
    public void eepromHle() {
        hooks.put(0xD4894, em -> { eepromCopie(true); cpu.pc = r(FrCPUState.RP); return true; });
        hooks.put(0xD461E, em -> { eepromCopie(false); cpu.pc = r(FrCPUState.RP); return true; });
    }
    void eepromCopie(boolean lecture) {
        int ad = rd16(0x3D4F8) & 0x7FFF, ram = 0x30000 | rd16(0x3D4FA), n = rd16(0x3D4FC);
        for (int k = 0; k < n; k++) {
            if (lecture) wr8(ram + k, eeprom[(ad + k) & 0x7FFF]); else eeprom[(ad + k) & 0x7FFF] = (byte) rd8(ram + k);
        }
        if (lecture) eepromLectures++; else eepromEcritures++;
        log.printf("  EEPROM %s: %d bytes, EEPROM %04X %s RAM %05X (instruction %d)%n", lecture ? "read" : "write", n, ad,
                lecture ? "->" : "<-", ram, steps);
    }

    public boolean inDelaySlot() { return emu.context.nextPc != null; }

    final com.nikonhacker.disassembly.fr.FrStatement probe = new com.nikonhacker.disassembly.fr.FrStatement();

    /** The three guards of D40Emu.verifier(), with the memory map of the A. */
    void verifier() {
        int pc = cpu.pc;
        int op = memory.loadUnsigned16(pc, null);
        com.nikonhacker.disassembly.fr.FrInstruction ins = com.nikonhacker.disassembly.fr.FrInstructionSet.instructionMap[op];
        if (ins == null || ins == com.nikonhacker.disassembly.fr.FrInstructionSet.defaultInstruction || op == 0xFFFF)
            throw new D40Emu.Garde(String.format("undefined instruction %04X at %08X", op, pc));
        if (inDelaySlot()) {
            probe.reset();
            probe.getNextStatement(memory, pc);
            probe.setInstruction(ins);
            probe.decodeOperands(pc, memory);
            boolean multi = probe.getNumBytes() > 2;
            boolean flux = ins.getFlowType() != com.nikonhacker.disassembly.Instruction.FlowType.NONE
                    || ins.getDelaySlotType() != com.nikonhacker.disassembly.Instruction.DelaySlotType.NONE;
            if (multi || flux)
                throw new D40Emu.Garde(String.format("forbidden instruction in a delay slot at %08X: %04X (%s)", pc, op, ins.getName()));
        }
        boolean rom = pc >= BASE && pc < 0xFFC00;           // the vector table is not code
        boolean ram = pc >= RAM0 && pc < RAM1;
        if (!rom && !ram) throw new D40Emu.Garde(String.format("execution outside the A's flash and RAM at %08X", pc));
        if (ram && horsRomSignale.add(pc & ~0xFF)) log.printf("note: execution in RAM at %08X%n", pc);
    }

    /** The last 64 PCs executed (to understand a stop). */
    public final int[] derniers = new int[64];
    public String derniersPc() {
        StringBuilder sb = new StringBuilder();
        for (int k = 0; k < 64; k++) { int i = (int) ((steps + k) & 63); sb.append(String.format(" %05X", derniers[i])); }
        return sb.toString();
    }

    public void step() throws EmulationException {
        derniers[(int) (steps & 63)] = cpu.pc;
        if (gardes) { verifier(); verifierPile(); }
        if (!inDelaySlot()) {
            HookA h = hooks.get(cpu.pc);
            if (h != null && h.run(this)) { steps++; return; }
            if (memory.loadUnsigned16(cpu.pc, null) == 0x1F40) syscall();
        }
        emu.context.cycleIncrement = 1;
        emu.onClockTick();
        steps++;
        io.tick();
    }

    public String syscallName() {
        String n = D40Emu.SYSCALL.get(r(12));
        return n == null ? "sys" + r(12) : n;
    }

    static final Set<String> BLOQUANTS = new HashSet<>(Arrays.asList("wai_flg", "twai_flg", "slp_tsk", "tslp_tsk",
            "wai_sem", "twai_sem", "rcv_msg", "trcv_msg", "dly_Tsk", "get_blf", "tget_blf"));

    /** Last kernel call of each task (current control block at 0x3EB60). */
    public final Map<Integer, String> dernierAppel = new TreeMap<>();
    /** Task n -> control block (static table 0xFEB0C: 12 tasks of 28 bytes). */
    public int tcb(int n) { return rd32(0xFEB10 + 28 * (n - 1)); }
    public String taches() {
        StringBuilder sb = new StringBuilder();
        int cur = rd32(0x3EB60);
        for (int n = 1; n <= 12; n++) {
            int t = tcb(n), entree = rd32(0xFEB10 + 28 * (n - 1) + 16), prio = rd16(0xFEB10 + 28 * (n - 1) + 6);
            String d = dernierAppel.get(t);
            sb.append(String.format("  task %2d entry %05X prio %d TCB %05X state+8=%08X %s%s%n", n, entree, prio, t, rd32(t + 8),
                    d == null ? "(no kernel call)" : "last call " + d, t == cur ? "  <- current" : ""));
        }
        return sb.toString();
    }

    void syscall() {
        String n = syscallName();
        dernierAppel.put(rd32(0x3EB60), String.format("%s@%05X (R4=%X R5=%X) n=%d", n, cpu.pc, r(4), r(5), steps));
        syscallCounts.merge(n, 1, Integer::sum);
        if (n.equals("sta_tsk")) staTsk.add(new long[]{r(4), r(5), steps, cpu.pc});
        if (BLOQUANTS.contains(n)) premiersBloquants.putIfAbsent(String.format("%s@%05X", n, cpu.pc), steps);
        if (traceSyscalls)
            log.printf("SYS %-9s R4=%08X R5=%08X R6=%08X R7=%08X @%08X n=%d%n", n, r(4), r(5), r(6), r(7), cpu.pc, steps);
        if (onSyscall != null) onSyscall.accept(this);
    }

    public int r(int n) { return cpu.getReg(n); }
    public void setR(int n, int v) { cpu.setReg(n, v); }
    public int rd32(int a) { return memory.load32(a, null); }
    public int rd16(int a) { return memory.loadUnsigned16(a, null); }
    public int rd8(int a) { return memory.loadUnsigned8(a, null); }
    public int rds16(int a) { return (short) memory.loadUnsigned16(a, null); }
    public void wr32(int a, int v) { memory.store32(a, v, null); }
    public void wr16(int a, int v) { memory.store16(a, v, null); }
    public void wr8(int a, int v) { memory.store8(a, v, null); }

    public String disasm(int addr, int n) {
        StringBuilder sb = new StringBuilder();
        com.nikonhacker.disassembly.StatementContext ctx = new com.nikonhacker.disassembly.StatementContext();
        ctx.cpuState = cpu.createCopy();
        ctx.memory = memory;
        boolean l = io.logAccess; io.logAccess = false;
        for (int i = 0; i < n; i++) {
            ctx.cpuState.pc = addr;
            com.nikonhacker.disassembly.fr.FrStatement st = new com.nikonhacker.disassembly.fr.FrStatement();
            try {
                st.getNextStatement(memory, addr);
                st.setInstruction(com.nikonhacker.disassembly.fr.FrInstructionSet.instructionMap[st.data[0]]);
                st.decodeOperands(addr, memory);
                st.formatOperandsAndComment(ctx, false, EnumSet.noneOf(OutputOption.class));
                sb.append(String.format("%08X  %-16s %s%n", addr, st.getFormattedBinaryStatement(), st.toString(EnumSet.noneOf(OutputOption.class)).trim()));
                addr += st.getNumBytes();
            } catch (Exception ex) {
                sb.append(String.format("%08X  ?? %s%n", addr, ex));
                addr += 2;
            }
        }
        io.logAccess = l;
        return sb.toString();
    }

    public String regs() {
        StringBuilder sb = new StringBuilder();
        sb.append(String.format("PC=%08X", cpu.pc));
        for (int i = 0; i < 16; i++) sb.append(String.format(" R%d=%08X", i, r(i)));
        sb.append(String.format(" RP=%08X SSP=%08X USP=%08X TBR=%08X PS=%08X ILM=%d S=%d I=%d",
                r(FrCPUState.RP), r(FrCPUState.SSP), r(FrCPUState.USP), r(FrCPUState.TBR), cpu.getPS(), cpu.getILM(), cpu.getS(), cpu.I));
        return sb.toString();
    }
}
