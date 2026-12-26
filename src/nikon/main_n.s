
@ ---- Nikon only: tell the hot-shoe chip what is picked. At 0x0801C2DA, where stock writes 0 into bytes 7 and 8 of the settings packet (the hot-shoe chip's
@ parser 0x08006484 never looks at them). r0 is in use; r1, r2, r3 are free there; the packet's byte n is at sp + n - 1
.global pick
pick:
    ldr r3, =PICKED
    ldr r3, [r3]
    movs r1, #0
    ldr r2, =M6WORD
    cmp r3, r2
    it eq
    moveq r1, #1
    ldr r2, =CLEWORD
    cmp r3, r2
    it eq
    moveq r1, #2
    ldr r3, =0x2000053a         @ only in TTL
    ldrb r3, [r3]
    tst r3, #3
    it ne
    movne r1, #0
    ldr r3, =0x20000394         @ and without wireless
    ldrb r3, [r3]
    cmp r3, #0
    it ne
    movne r1, #0
    movs r3, #0
    cbz r1, 1f
    ldr r3, =0x20000561         @ compensation, signed sixths, stored backwards by stock: +1.0 on the screen = -6
    ldrb r3, [r3]
1:  strb.w r1, [sp, #6]
    strb.w r3, [sp, #7]
    bx lr
.ltorg
