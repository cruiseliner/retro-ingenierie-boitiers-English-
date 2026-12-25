// Lists the µITRON system calls resolved by ResolveUTronSyscallsScript: for each call
// (cre_tsk, sta_tsk, wai_flg…), the number of call sites and the calling functions.
// Argument: <TSV output file> (call, site, calling function)
// @category D40
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.AddressSpace;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;

import java.io.PrintWriter;

public class D40Syscalls extends GhidraScript {

    @Override
    protected void run() throws Exception {
        AddressSpace sys = currentProgram.getAddressFactory().getAddressSpace("syscall");
        if (sys == null) {
            println("D40Syscalls: no syscall space, run ResolveUTronSyscallsScript first");
            return;
        }
        int n = 0;
        try (PrintWriter out = new PrintWriter(getScriptArgs()[0], "UTF-8")) {
            out.println("call\tsite\tfunction");
            for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
                if (f.getEntryPoint().getAddressSpace() != sys) {
                    continue;
                }
                for (Reference r : getReferencesTo(f.getEntryPoint())) {
                    Function a = getFunctionContaining(r.getFromAddress());
                    out.printf("%s\t%s\t%s%n", f.getName(), r.getFromAddress(), a == null ? "?" : a.getName());
                    n++;
                }
            }
        }
        println("D40Syscalls : " + n + " call sites");
    }
}
