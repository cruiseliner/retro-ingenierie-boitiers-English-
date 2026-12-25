// Creates and names the functions of the menu screens: tblEcrans (0x156644, 170 records of
// 12 bytes {u16 attributes, u16, entry function, action function}) is indexed by the screen
// number (+0x12 of a menu header). Ghidra does not find these functions by itself (pointed to
// only from the table). The titles come from desassemblage/ecrans.tsv (outils/menus.py ecrans).
// Name: ecranNNN_entree / ecranNNN_action for a single screen, menu_entree_XXXXXX / menu_action_XXXXXX
// for a shared function; the comment lists the screens. Does not rename a symbol set by hand.
// @category D40
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.SourceType;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class D40Menus extends GhidraScript {

    private static final long TBL_ECRANS = 0x156644L;
    private static final int NB_ECRANS = 170;

    @Override
    protected void run() throws Exception {
        Map<Integer, String> titres = new HashMap<>();
        File tsv = new File(getSourceFile().getParentFile().getParentFile().getFile(false), "ecrans.tsv");
        if (tsv.exists()) {
            for (String l : Files.readAllLines(tsv.toPath(), StandardCharsets.UTF_8)) {
                String[] c = l.split("\t");
                if (c.length >= 5) {
                    titres.put(Integer.parseInt(c[0]), c[4]);
                }
            }
        }
        // function -> list of the screens, for the entry (0) and the action (1)
        List<Map<Long, List<Integer>>> usages = List.of(new TreeMap<>(), new TreeMap<>());
        createLabel(toAddr(TBL_ECRANS), "tblEcrans", true, SourceType.USER_DEFINED);
        for (int n = 0; n < NB_ECRANS; n++) {
            Address e = toAddr(TBL_ECRANS + 12L * n);
            for (int k = 0; k < 2; k++) {
                long f = getInt(e.add(4 + 4L * k)) & 0xFFFFFFFFL;
                if (f != 0) {
                    usages.get(k).computeIfAbsent(f, x -> new ArrayList<>()).add(n);
                }
            }
        }
        int nb = 0;
        String[] role = {"entree", "action"};
        for (int k = 0; k < 2; k++) {
            for (Map.Entry<Long, List<Integer>> u : usages.get(k).entrySet()) {
                Address a = toAddr(u.getKey());
                List<Integer> ecrans = u.getValue();
                disassemble(a);
                addEntryPoint(a);
                Function fn = getFunctionAt(a);
                String nom = ecrans.size() == 1 ? String.format("ecran%03d_%s", ecrans.get(0), role[k])
                        : String.format("menu_%s_%06x", role[k], u.getKey());
                if (fn == null) {
                    fn = createFunction(a, nom);
                } else if (fn.getName().startsWith("FUN_")) {
                    fn.setName(nom, SourceType.USER_DEFINED);
                }
                StringBuilder c = new StringBuilder("[verified] function of type " + role[k] + " of the menu screens (tblEcrans):");
                for (int n : ecrans) {
                    c.append(String.format(" %d %s ;", n, titres.getOrDefault(n, "")));
                }
                setPlateComment(a, c.toString());
                nb++;
            }
        }
        println("D40Menus : " + nb + " screen functions named");
    }
}
