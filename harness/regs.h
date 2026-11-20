/* Host shim for hand-written (or decompiled) C versions of register-ABI routines: assembler-style or small-model code, DS == SS, arguments in registers, results in
   registers/flags. Used by regs_replay.py (the stack-argument cdecl case is replay.py + shim.h).
   A routine is `int fn(R *r, uint8_t *m)` or `void fn(R *r, uint8_t *m)`: r = registers (in: captured entry values, out: compared with the captured exit values),
   m = the 640 KB conventional memory image. Physical address = seg*16+off (wraps at 1 MB; the image is 0xA0000 long: callers must stay below).
   The routine does NOT execute its own `ret`: regs_replay.py applies the return's SP effect (near +2, far +4, block 0). */
#include <stdint.h>
typedef struct { uint16_t AX, BX, CX, DX, SI, DI, BP, SP, ES, DS, SS, FLAGS, CS, IP; } R;   /* order must equal ORDER + [CS, IP] in regs_replay.py; CS and IP are INPUT only (the model addresses code-segment data with them; they are not compared) */
#define PHYS(seg, off) ((((uint32_t)(seg) << 4) + (uint16_t)(off)) & 0xFFFFF)
#define B(seg, off) (*(uint8_t *)(m + PHYS(seg, off)))
#define W(seg, off) (*(uint16_t *)(m + PHYS(seg, off)))
#define DB(off) B(r->DS, off)          /* DS:off byte */
#define DW(off) W(r->DS, off)          /* DS:off word */
#define ESB(off) B(r->ES, off)
#define ESW(off) W(r->ES, off)
/* Recorded-effect callee: `CALLEE(0xSITE)` stands for the call instruction at image offset SITE (capture_block.py --callsite SITE:AFTER). The driver checks that the registers the model
   passes equal the original's at that call, applies the original's register and memory effect, and FAILS if the original did not call (or the model skips a call the original made). */
int (*cb_callee)(R *, uint8_t *, uint32_t) = 0;
#define CALLEE(site) cb_callee(r, m, (site))
/* Optional: a block that ends by jumping to one of several addresses sets `exit_ip` (offset in the code segment) to where it jumped; the driver compares it with the IP of the original's
   exit registers (the arrival address recorded by capture_block.py). 0xFFFF = not modelled. */
uint16_t exit_ip = 0xFFFF;
