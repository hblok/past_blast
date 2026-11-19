/* toy register-ABI routine: AX +- 1 by BX, one recorded callee, then DS:0010 += AX */
void fn(R *r, uint8_t *m) {
    if (r->BX > 3) r->AX = r->AX + 1; else r->AX = r->AX - 1;
    CALLEE(0x20);
    DW(0x10) = DW(0x10) + r->AX;
}
