// Create functions at LINEAR addresses (one hex number per line) in a segmented (real-mode MZ) program: each address is placed in the memory block that holds it,
// as segment:offset of that block. Generic, blind-safe. For call targets another tool found (e.g. far calls from overlay code that Ghidra's analysis never reached).
// Usage: analyzeHeadless <proj> <name> -process <prog> -noanalysis -scriptPath <dir> -postScript SeedLinear.java <linear.txt>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import java.io.*;

public class SeedLinear extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs(); int ok = 0, had = 0, bad = 0;
        try (BufferedReader r = new BufferedReader(new FileReader(a[0]))) {
            for (String l; (l = r.readLine()) != null; ) {
                l = l.trim(); if (l.isEmpty()) continue;
                long lin = Long.parseLong(l.replace("0x", ""), 16); Address ad = null;
                for (MemoryBlock b : currentProgram.getMemory().getBlocks()) {
                    if (!(b.getStart() instanceof SegmentedAddress)) continue;
                    SegmentedAddress s = (SegmentedAddress) b.getStart(); long flat = s.getOffset();
                    if (lin >= flat && lin < flat + b.getSize()) { ad = ((SegmentedAddressSpace) s.getAddressSpace()).getAddress(s.getSegment(), (int) (lin - s.getSegment() * 16L)); break; }
                }
                if (ad == null) { bad++; println("no block for " + l); continue; }
                if (currentProgram.getFunctionManager().getFunctionAt(ad) != null) { had++; continue; }
                new DisassembleCommand(ad, null, true).applyTo(currentProgram, monitor);
                if (new CreateFunctionCmd(ad).applyTo(currentProgram, monitor)) { ok++; println("seeded " + ad); } else { bad++; println("failed " + ad); }
            }
        }
        println("seeded " + ok + ", already functions " + had + ", failed " + bad);
    }
}
