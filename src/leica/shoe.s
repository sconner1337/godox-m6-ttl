@ Hot-shoe chip (STM32F0-class Cortex-M0, 16 MHz: the pulse counter's 72 cycles per count fit exactly). Active only with the flash in TTL and either a Leica M6 TTL (byte 4 = 0x24),
@ a Leica M7 (byte 4 = 0x25 Manual or 0x15 AUTO), or a camera that has sent no data since power-on (for the Minolta CLE: it can't say what it is, so the main chip acts on this only when CLE is picked).
.syntax unified
.cpu cortex-m0
.thumb
.equ CAMTYPE, 0x20000307        @ camera byte 4: 0x24 = M6 TTL, 0x25 = M7 Manual, 0x15 = M7 AUTO
.equ MODE,    0x20000106        @ flash mode, low 2 bits: 0 TTL, 1 M, 2 Multi
.equ READY,   0x20000113        @ 1 = charged (main PB12 -> PB6)
.equ REPLY,   0x2000026d        @ reply bytes 1-8
.equ LOOPS,   9000              @ 8 cycles each at 16 MHz = 4.5 ms (3.4 ms if it were a faster M0+): longer than the longest burst (0.07 + 3.0 ms), shorter than stock (5 ms)
.equ FILMFLAG, 0xA5            @ in status byte 0x17: tells the main chip "M6 TTL and TTL". The main chip keeps it at 0x20000E8B and has no other use for it
.equ M7FLAG,   0xA7            @ the same byte: "Leica M7 (Manual or AUTO) and TTL"
.equ CLEFLAG,  0xC1            @ the same byte: "no camera data since power-on, and TTL"

.global film_ttl, first, reply, path, stop, b0, mark, boot
.thumb_func
film_ttl:                       @ r0 = FILMFLAG/M7FLAG (nonzero) if M6 TTL or M7 and flash in TTL, else 0. Changes r0 only
    ldr r0, =MODE
    ldrb r0, [r0]
    lsls r0, r0, #30
    bne 3f
.thumb_func
cam_flag:                       @ r0 = FILMFLAG (0xA5) for M6 TTL (0x24), M7FLAG (0xA7) for M7 (0x15/0x25), else 0. Changes r0 only
    ldr r0, =CAMTYPE
    ldrb r0, [r0]
5:  cmp r0, #0x24
    beq 1f
    cmp r0, #0x25
    beq 2f
    cmp r0, #0x15
    beq 2f
3:  movs r0, #0
    bx lr
1:  movs r0, #FILMFLAG
    bx lr
2:  movs r0, #M7FLAG
    bx lr

.thumb_func
watch:                          @ r0 != 0 if green has to be watched during the burst: flash in TTL and M6 TTL, M7, or silent camera, else 0. Changes r0 only
    ldr r0, =MODE
    ldrb r0, [r0]
    lsls r0, r0, #30
    bne 3b
    ldr r0, =CAMTYPE
    ldrb r0, [r0]
    cmp r0, #0
    bne 5b
    movs r0, #1
    bx lr

.thumb_func
first:                          @ at 0x080027A2: first reply byte from the reply buffer (stock: always 5A). Replaces movs r1,#0x5A; strb r4,[r0]
    strb r4, [r0]
    ldr r1, =REPLY
    ldrb r1, [r1]
    cmp r1, #0
    bne 1f
    movs r1, #0x5a              @ reply not built yet (just switched on): stock value
1:  bx lr

.thumb_func
reply:                          @ at 0x08005FB8: writes the reply. r1 = REPLY, r2 = 0, r3 = 1, r4 = guide number byte. Free: r0, r5, r6
    mov r6, lr
    ldr r5, =0x2000021c
    strb r3, [r5]
    strb r2, [r1, #6]
    bl cam_flag
    cmp r0, #0
    bne 1f
    movs r0, #0x5a              @ any other camera: exactly the stock reply 5A E0 00 1E 40 81 00 20
    strb r0, [r1]
    movs r0, #0xe0
    b 3f
1:  ldr r5, =READY
    ldrb r5, [r5]
    bl film_ttl
    cmp r0, #0
    bne 4f
    movs r0, #0x1a              @ M6 TTL / M7, flash in M or Multi: manual, E0 ready / C0 charging
    strb r0, [r1]
    movs r0, #0xc0
    cmp r5, #0
    beq 3f
    movs r0, #0xe0
3:  strb r0, [r1, #1]
    strb r2, [r1, #2]
    strb r4, [r1, #3]
    movs r0, #0x40
    strb r0, [r1, #4]
    movs r0, #0x81
    strb r0, [r1, #5]
    movs r0, #0x20
    strb r0, [r1, #7]
    bx r6
4:  movs r0, #0x30              @ M6 TTL / M7, flash in TTL: 30 60/40 comp 14 00 00 00 00 (proven on M6 TTL)
    strb r0, [r1]
    movs r0, #0x40
    cmp r5, #0
    beq 5f
    movs r0, #0x60
5:  strb r0, [r1, #1]
    movs r0, #0x14
    strb r0, [r1, #3]
    strb r2, [r1, #4]
    strb r2, [r1, #5]
    strb r2, [r1, #7]
    ldr r0, =0x2000010f         @ compensation as set on the flash: signed sixths, but stock stores it BACKWARDS: +1.0 on the screen = -6 here. Kept by stock (0 with wireless groups)
    ldrb r0, [r0]
    sxtb r0, r0
    movs r5, #0x20              @ Leica's code: bit 0x20 = LESS light, low bits = sixths (proven on the M6 TTL, captures/m6ttl-compensation.npz). Positive here = minus on the screen = less light.
    cmp r0, #0
    bgt 7f
    movs r5, #0
    rsbs r0, r0, #0
7:  cmp r0, #18
    bhi 8f
    orrs r0, r5
    strb r0, [r1, #2]           @ one single write: the camera never sees a half-made value
    bx r6
8:  strb r2, [r1, #2]
    bx r6

.thumb_func
path:                           @ at 0x080029D6: M6 TTL / M7 always takes the plain "X fires the flash" path. Replaces ldrb r0,[r0]; lsls r4,r4,#27
    lsls r4, r4, #27
    ldrb r0, [r0]
    cmp r0, #0
    beq 1f
    ldr r1, =CAMTYPE
    ldrb r1, [r1]
    cmp r1, #0x24
    beq 2f
    cmp r1, #0x25
    beq 2f
    cmp r1, #0x15
    bne 1f
2:  movs r0, #0
1:  bx lr

.thumb_func
stop:                           @ at 0x08002A6C: PB7 is low (main chip fires). Stock waits 5000 us here. r4 = GPIOB, r5 = 0
    push {r5, lr}
    bl watch
    cmp r0, #0
    bne 1f
    ldr r0, =5000
    ldr r3, =0x08005f11
    blx r3
    pop {r5, pc}
1:  ldr r0, =CAMTYPE
    ldrb r0, [r0]
    cmp r0, #0
    bne 6f
    movs r0, #100               @ silent camera: hold the line for 100 us whatever green says. The main chip needs it low until the tube starts (84 us),
    ldr r3, =0x08005f11         @ or plain TTL on a camera whose contact there is high would not flash at all. The CLE's stop came after 160 us at the earliest
    blx r3
6:  movs r0, #9
    lsls r0, r0, #27            @ GPIOA
    movs r1, #2                 @ PA1 = green
    movs r2, #0x80              @ PB7 = "burn" line to the main chip, high = stop
    ldr r3, =LOOPS
2:  ldr r5, [r0, #0x10]
    tst r5, r1
    bne 3f
4:  subs r3, r3, #1
    bne 2b
    b 5f                        @ no stop came: let go
3:  .rept 10                    @ still high for 2.5 us? then it is no spike (the tube's ignition pulse is about 4 kV)
    ldr r5, [r0, #0x10]
    tst r5, r1
    beq 4b
    .endr
5:  str r2, [r4, #0x18]         @ STOP: PB7 high, the main chip cuts the tube
    lsrs r0, r3, #1             @ stock stays here for 5000 us, so that a bouncing contact cannot fire twice: wait for the rest of it
    ldr r3, =1700
    adds r0, r0, r3
    ldr r3, =0x08005f11
    blx r3
    movs r0, #2
    ldr r3, =0x08002d25         @ forget green's edges, they are no message from the camera
    blx r3
    pop {r5, pc}

.thumb_func
b0:                             @ at 0x08005E1C: status for the main chip. M6 TTL / M7: never "digital camera talking", and the film flag in TTL mode. Replaces ldr r3,=0x200002EC; movs r2,#0
    push {r0, lr}
    bl cam_flag
    movs r5, r0
    pop {r0}
    cmp r5, #0
    beq 1f
    ldrb r6, [r1, #8]
    movs r2, #0x40
    bics r6, r2
    strb r6, [r1, #8]
    ldr r6, =0x20000305         @ film speed set on the camera, for the distance table (24 = ISO 100, 4 per stop): status byte 0x16, unused by the main chip
    ldrb r6, [r6]
    strb r6, [r1, #0x16]
    ldr r6, =MODE
    ldrb r6, [r6]
    lsls r6, r6, #30
    bne 4f
    b 2f                        @ r5 already holds FILMFLAG (0xA5) or M7FLAG (0xA7)
1:  ldr r5, =CAMTYPE            @ no camera data since power-on, flash in TTL: the CLE's flag
    ldrb r5, [r5]
    cmp r5, #0
    bne 4f
    ldr r5, =MODE
    ldrb r5, [r5]
    lsls r5, r5, #30
    bne 4f
    movs r5, #CLEFLAG
    b 2f
4:  ldrb r5, [r1, #0x17]        @ not (any more): stock does not always rewrite this byte, so take an old flag out
    cmp r5, #CLEFLAG
    beq 5f
    cmp r5, #FILMFLAG
    beq 5f
    cmp r5, #M7FLAG
    bne 3f
5:  movs r5, #0
2:  strb r5, [r1, #0x17]
3:  ldr r3, =0x200002ec
    movs r2, #0
    pop {pc}

.thumb_func
mark:                           @ at 0x0800514E and 0x0800519E: stock notes the status as "sent" WITHOUT sending it when the main chip has just changed a
    push {r3, r4, r5, lr}       @ setting (for example M -> TTL). A change of the film flag or of the M6/M7's film speed must really be sent: leave that byte marked as not sent
    ldr r5, =0x20000302         @ last sent status, byte 0x16
    ldrb r5, [r5]
    ldr r4, =0x20000303         @ last sent status, byte 0x17
    ldrb r4, [r4]
    ldr r3, =0x080055f9
    blx r3
    ldr r0, =0x200002eb         @ present status, byte 0x17
    ldrb r0, [r0]
    cmp r0, r4
    beq 2f
    cmp r4, #0x5a               @ boot's mark: still to be sent
    beq 1f
    cmp r0, #FILMFLAG
    beq 1f
    cmp r0, #M7FLAG
    beq 1f
    cmp r0, #CLEFLAG
    beq 1f
    cmp r4, #CLEFLAG
    beq 1f
    cmp r4, #M7FLAG
    beq 1f
    cmp r4, #FILMFLAG
    bne 2f
1:  ldr r0, =0x20000303
    strb r4, [r0]
2:  bl cam_flag
    cmp r0, #0
    beq 3f                      @ any other camera: byte 0x16 is stock's
    ldr r0, =0x20000302
    strb r5, [r0]               @ the film speed last really sent: the same as now, or it goes out in the next round
3:  pop {r3, r4, r5, pc}

.thumb_func
boot:                           @ at 0x08004F52: when this chip starts, stock notes the first status as sent without sending it. If only this chip was restarted,
    push {r4, lr}               @ the main chip could keep an old film flag. Mark byte 0x17 as not sent: the true status goes out 40 ticks later
    ldr r3, =0x080055f9
    blx r3
    ldr r0, =0x20000303
    ldrb r1, [r0]
    movs r2, #0x5a
    cmp r1, r2
    bne 1f
    movs r2, #0x5b
1:  strb r2, [r0]
    pop {r4, pc}
.ltorg
