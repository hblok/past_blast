// Add an initialised memory block from a file region at SEG:0000 (raw real-mode imports: give the data segment a block so DS-relative references resolve to DAT_<seg>_<off>).
// Usage: analyzeHeadless <proj> <name> -process <prog> -noanalysis -scriptPath <dir> -preScript AddBlock.java <file> <file offset hex> <length hex> <segment hex> [name]
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import java.io.*;
import java.nio.file.*;

public class AddBlock extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs(); byte[] all = Files.readAllBytes(Paths.get(a[0]));
        int off = Integer.parseInt(a[1], 16), len = Math.min(Integer.parseInt(a[2], 16), all.length - off);
        Address at = currentProgram.getAddressFactory().getAddress(a[3] + ":0000");
        if (currentProgram.getMemory().getBlock(at) != null) { println("block exists at " + at); return; }
        byte[] b = java.util.Arrays.copyOfRange(all, off, off + len);
        currentProgram.getMemory().createInitializedBlock(a.length > 4 ? a[4] : "DATA", at, new ByteArrayInputStream(b), len, monitor, false);
        println("block " + at + " +" + Integer.toHexString(len));
    }
}
