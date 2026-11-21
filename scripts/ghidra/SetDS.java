// Set the DS register context over the whole program (raw real-mode imports do not know the data segment, so DS-relative references stay unnamed). Generic.
// Usage: analyzeHeadless <proj> <name> -process <prog> -scriptPath <dir> -preScript SetDS.java 432f   (then re-analyse / decompile)
import ghidra.app.script.GhidraScript;
import ghidra.program.model.lang.Register;
import java.math.BigInteger;

public class SetDS extends GhidraScript {
    @Override
    public void run() throws Exception {
        Register ds = currentProgram.getRegister("DS"); BigInteger v = new BigInteger(getScriptArgs()[0], 16);
        currentProgram.getProgramContext().setValue(ds, currentProgram.getMinAddress(), currentProgram.getMaxAddress(), v);
        println("DS = " + v.toString(16) + " over " + currentProgram.getMinAddress() + ".." + currentProgram.getMaxAddress());
    }
}
