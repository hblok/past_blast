// Create functions at the offsets listed (one hex offset per line) in a text file; segment given as 2nd arg (hex). For raw images without entry points.
// Usage: analyzeHeadless <proj> <name> -process <prog> -noanalysis -scriptPath <dir> -postScript SeedFunctions.java <offsets.txt> 0822
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import java.io.*;

public class SeedFunctions extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs(); int ok = 0, bad = 0;
        try (BufferedReader r = new BufferedReader(new FileReader(a[0]))) {
            String l;
            while ((l = r.readLine()) != null) {
                l = l.trim(); if (l.isEmpty()) continue;
                Address ad = currentProgram.getAddressFactory().getAddress(String.format("%s:%04x", a[1], Long.parseLong(l, 16)));
                if (ad == null) { bad++; continue; }
                new DisassembleCommand(ad, null, true).applyTo(currentProgram, monitor);
                if (new CreateFunctionCmd(ad).applyTo(currentProgram, monitor)) ok++; else bad++;
            }
        }
        println("seeded " + ok + " functions, failed " + bad);
    }
}
