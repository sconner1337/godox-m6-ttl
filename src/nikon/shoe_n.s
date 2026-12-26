@ Hot-shoe chip of the iT30Pro N (Nikon), stock V1.02 (STM32F0-class Cortex-M0, 16 MHz). New code for a Leica M6 TTL and a Minolta CLE.
@ Works only while the main chip says that M6 or CLE is picked (settings byte 7) and no digital Nikon is on the shoe. Otherwise every path is stock.
@ Contacts (from the stock code and Nikon's published pinout, NOT measured):
@   rear right = Nikon "data" : PA6 reads it, PA7 = 0 pulls it low (1 = let go)    -> the M6's clock and stop, the CLE's stop ("green")
@   rear left  = Nikon "clock": PA5                                                 -> the M6's data, both ways ("blue")
@   front right = Nikon pin 4 : PB0, high = a digital Nikon is awake. Low on the M6 and the CLE
@   centre = X : PA11, low = fire. PB7 = "burn" line to the main chip, low = burn
.syntax unified
.cpu cortex-m0
.thumb
.equ GPIOA,   0x48000000        @ MODER +0, IDR +0x10, BSRR +0x18, BRR +0x28, PUPDR +0x0C
.equ EXTI,    0x40010400        @ IMR +0, RTSR +8, FTSR +0xC, PR +0x14
.equ GREEN,   0x40              @ PA6
.equ BLUE,    0x20              @ PA5
.equ PICK,    0x20000449        @ settings byte 7 in the copy stock keeps after the checksum was right: 1 = M6, 2 = CLE
.equ COMP,    0x2000044a        @ settings byte 8: compensation, signed sixths, backwards
.equ DIGITAL, 0x20000232        @ 1 = a digital Nikon is talking
.equ ASLEEP,  0x20000272        @ not 0 = this chip rests
.equ READY,   0x2000022f        @ 1 = charged
.equ SPIOFF,  0x20000118        @ 1 = stock has already taken the pins back from the SPI
.equ LAST,    0x20000472        @ status as last sent to the main chip
.equ WAIT_US, 0x08006001        @ stock: r0 us
.equ OWN,     0x20000b00        @ our memory: above the stack (0x20000AF0); the Sony version's stack on the same chip reaches 0x20000C20
.equ FILM,    0                 @ 0 = stock, 1 = M6, 2 = CLE: what the pins are set up for
.equ TYPE,    1                 @ camera type from its last good message: 0x24 = M6 TTL, 0 = none yet
.equ ISO,     2                 @ its film speed
.equ SPOKE,   3                 @ 1 = it has fetched a complete answer
.equ BLUEOK,  4                 @ > 0: blue has been seen high lately, so it can be read
.equ STUCK,   5                 @ how many rounds green has been high without a break
.equ DIGI,    6                 @ how many rounds the digital-Nikon contact has been high in film mode
.equ TIMER,   28                @ rounds since the M6's last turn ended (half-word)
.equ NEXT,    30                @ rounds until it speaks again, 0 = not known (half-word)
.equ REPLY,   8                 @ 6 bytes, ready to send
.equ HEARD,   16                @ 10 bytes from the camera
.equ FILMFLAG, 0xA5             @ status byte 0x17 for the main chip: "M6 TTL and TTL"
.equ CLEFLAG, 0xC1              @ "CLE picked, and the stop contact is not stuck"
.equ LOOPS,   9000              @ 8 cycles each = 4.5 ms: longer than the longest burst (3.0 ms), shorter than stock (5 ms)

.global init, tick, data, stop, b0, boot, doze, link
init:                           @ at 0x080063EC, before the pins are set up. Goes on to stock's 0x08002CB8
    ldr r0, =OWN
    movs r1, #0
    movs r2, #32
1:  subs r2, r2, #4
    str r1, [r0, r2]
    bne 1b
    ldr r3, =0x08002cb9
    bx r3

alive:                          @ r0 = 1 if an M6 TTL has shown itself since M6 was picked: by its message, or, if blue can't be read, by fetching an answer. Changes r0, r1
    ldr r1, =OWN
    ldrb r0, [r1, #TYPE]
    cmp r0, #0
    beq 1f
    subs r0, #0x24
    beq 2f
    movs r0, #0                 @ some other camera
    bx lr
1:  ldrb r0, [r1, #SPOKE]
    bx lr
2:  movs r0, #1
    bx lr

tick:                           @ at 0x08005642, every 200 us while awake, in place of stock's look at the contacts (0x08004590)
    push {r4, r5, r6, lr}
    ldr r4, =OWN
    ldr r5, =GPIOA
    ldr r6, =EXTI
    ldr r0, =PICK
    ldrb r0, [r0]
    cmp r0, #2
    bhi 1f
    ldr r1, =DIGITAL
    ldrb r1, [r1]
    cmp r1, #0
    bne 1f
    movs r2, #0
    ldr r1, =0x48000410         @ PB0 high: a digital Nikon. Stock looks after it. In film mode only after 10 ms of it, a spike must not end the film mode
    ldr r1, [r1]
    lsls r1, r1, #31
    beq 3f
    ldrb r1, [r4, #FILM]
    cmp r1, #0
    beq 1f
    ldrb r2, [r4, #DIGI]
    adds r2, #1
    cmp r2, #50
    blo 3f
1:  movs r0, #0
    movs r2, #0
3:  strb r2, [r4, #DIGI]
2:  ldrb r1, [r4, #FILM]
    cmp r0, r1
    beq 4f
    strb r0, [r4, #FILM]        @ something else picked: start afresh
    movs r1, #0
    strb r1, [r4, #TYPE]
    strb r1, [r4, #ISO]
    strb r1, [r4, #SPOKE]
    strb r1, [r4, #BLUEOK]
    strb r1, [r4, #STUCK]
    strh r1, [r4, #NEXT]
    movs r2, #GREEN
    ldr r3, [r6]                @ green's interrupt off
    bics r3, r2
    str r3, [r6]
    ldr r3, [r6, #8]
    bics r3, r2
    str r3, [r6, #8]
    str r2, [r6, #0x14]
    cmp r0, #0
    bne 4f
    ldr r3, =SPIOFF             @ back to stock: it sets PA5, PA6 and PA7 up itself in the call below
    strb r1, [r3]
4:  cmp r0, #0
    bne 5f
    ldr r3, =0x08004591
    blx r3
    pop {r4, r5, r6, pc}
5:  bl pins
    ldrh r1, [r4, #TIMER]
    adds r1, #1
    lsrs r2, r1, #16
    bne 5f
    strh r1, [r4, #TIMER]
5:  ldr r2, [r5, #0x10]
    ldrb r1, [r4, #STUCK]       @ green high all the time?
    movs r3, #GREEN
    tst r2, r3
    beq 6f
    adds r1, #1
    cmp r1, #200
    bls 7f
    movs r1, #200
    b 7f
6:  movs r1, #0
7:  strb r1, [r4, #STUCK]
    ldrb r1, [r4, #BLUEOK]      @ blue seen high in the last 50 ms?
    movs r3, #BLUE
    tst r2, r3
    beq 8f
    movs r1, #251
8:  cmp r1, #0
    beq 9f
    subs r1, #1
9:  strb r1, [r4, #BLUEOK]
    @ the answer for the M6: 30 60/40 comp 14 00 00, proven with the Leica version on 2026-12-22
    movs r0, #0x30
    strb r0, [r4, #REPLY]
    movs r0, #0x40
    ldr r1, =READY
    ldrb r1, [r1]
    cmp r1, #1
    bne 1f
    movs r0, #0x60
1:  strb r0, [r4, #REPLY+1]
    movs r0, #0x14
    strb r0, [r4, #REPLY+3]
    ldr r0, =COMP
    ldrb r0, [r0]
    sxtb r0, r0
    movs r1, #0x20              @ Leica's code: bit 0x20 = less light, low bits = sixths
    cmp r0, #0
    bgt 2f
    movs r1, #0
    rsbs r0, r0, #0
2:  cmp r0, #18
    bls 3f
    movs r0, #0
    movs r1, #0
3:  orrs r0, r1
    strb r0, [r4, #REPLY+2]
    pop {r4, r5, r6, pc}

pins:                           @ r5 = GPIOA, r6 = EXTI. PA5, PA6, PA7 inputs: blue pulled up, green pulled down (PA7 too: it must not hold green). Green going high = interrupt. Changes r1, r2, r3
    movs r3, #0xfc
    lsls r3, r3, #8
    ldr r1, [r5]
    bics r1, r3
    str r1, [r5]
    ldr r1, [r5, #0xc]
    bics r1, r3
    movs r2, #0xa4
    lsls r2, r2, #8
    orrs r1, r2
    str r1, [r5, #0xc]
    movs r2, #GREEN
    ldr r1, [r6, #0xc]
    bics r1, r2
    str r1, [r6, #0xc]
    ldr r1, [r6, #8]
    orrs r1, r2
    str r1, [r6, #8]
    ldr r1, [r6]
    orrs r1, r2
    str r1, [r6]
    bx lr

link:                           @ at 0x0800645A, in the main loop, in place of stock's 0x08004F90 (settings from and status to the main chip, 4 ms, interrupts partly off). Not in the 6 ms
    ldr r0, =OWN                @ before the M6 speaks: its turn would tear the exchange apart, and the pulse would be measured too short. Stock asks again in the next round
    ldrb r1, [r0, #FILM]
    cmp r1, #1
    bne 1f
    ldrh r1, [r0, #NEXT]
    cmp r1, #0
    beq 1f
    ldrh r2, [r0, #TIMER]
    subs r1, r1, r2
    adds r1, #5
    cmp r1, #35
    bhi 1f
    bx lr
1:  ldr r3, =0x08004f91
    bx r3

doze:                           @ at 0x0800499E, going to sleep: stock's own wake-up contact first, then green too while M6 is picked. The pins were set for sleep just before
    push {r4, r5, r6, lr}
    ldr r3, =0x08004875
    blx r3
    ldr r0, =OWN
    ldrb r0, [r0, #FILM]
    cmp r0, #1
    bne 1f
    ldr r5, =GPIOA
    ldr r6, =EXTI
    bl pins
1:  pop {r4, r5, r6, pc}

data:                           @ at 0x0800283E, in the interrupt for PA6 and PA11. r4 = EXTI, r5 = ASLEEP. Stock: is the chip asleep? (Z = no). "Not Z" = stock leaves PA6 alone
    ldr r1, =OWN
    ldrb r2, [r1, #FILM]
    ldrb r0, [r5]
    cmp r2, #0
    bne 1f
    cmp r0, #0
    bx lr
1:  cmp r0, #0
    beq 2f
    ldr r1, =0x2000026b         @ asleep: wake up, as for a Nikon
    movs r0, #1
    strb r0, [r1]
    bx lr
2:  cmp r2, #1
    bne 3f                      @ CLE: green is only the stop
    push {r4, r5, r6, r7, lr}
    bl talk
    pop {r4, r5, r6, r7}
    pop {r3}
    mov lr, r3
    ldr r0, [r4, #0x14]
    lsls r0, r0, #20
    bpl 3f
    movs r0, #GREEN             @ the shutter opened meanwhile: stock looks for that only once, at the top, and would forget it. Back to the top
    str r0, [r4, #0x14]
    ldr r0, =0x080027d3
    bx r0
3:  movs r0, #1
    cmp r0, #0
    bx lr

@ One turn of the M6's talk. Green high for 100 us: the camera wants 6 bytes; for 160 us: it sends 10. Then 8 clocks per byte (18 us high, 18 us low), pauses of up to 420 us,
@ bits change when green rises and count when it falls, lowest bit first. Measured: captures/m6ttl-compensation.npz. Any wait ends at once when X falls.
talk:
    push {lr}
    ldr r4, =GPIOA
    ldr r5, =OWN
    ldr r7, [r4, #0x10]         @ blue at the start: the camera pulls it low 36 us before the long pulse
    movs r2, #0
    movs r1, #GREEN
    ldr r3, =400                @ 9 cycles a round
1:  adds r2, #1
    ldr r0, [r4, #0x10]
    tst r0, r1
    beq 2f
    cmp r2, r3
    bne 1b
    pop {pc}                    @ longer than 225 us: waking up, or a stop. No message
2:  cmp r2, #54
    blo 9f                      @ shorter than 30 us: no message (clock pulses are 18 us)
    cmp r2, #228
    bhs hear                    @ 128 us or more
    movs r0, #BLUE              @ this interrupt may have started late, then a long pulse looks short. Blue tells
    tst r7, r0
    bne say
    ldrb r0, [r5, #BLUEOK]
    cmp r0, #0
    bne hear
say:
    ldrb r0, [r5, #TYPE]        @ another kind of camera: be silent
    cmp r0, #0
    beq 1f
    cmp r0, #0x24
    bne 9f
1:  movs r0, #BLUE
    str r0, [r4, #0x28]         @ low first, then output
    ldr r1, [r4]
    lsls r0, r0, #5
    orrs r1, r0
    str r1, [r4]
    movs r6, #0
2:  adds r3, r5, r6
    ldrb r7, [r3, #REPLY]
    movs r3, #8
3:  bl high
    beq 5f
    movs r0, #BLUE
    lsrs r7, r7, #1
    bcs 4f
    str r0, [r4, #0x28]
    b 6f
4:  str r0, [r4, #0x18]
6:  bl low
    beq 5f
    subs r3, #1
    bne 3b
    adds r6, #1
    cmp r6, #6
    blo 2b
    movs r0, #1
    strb r0, [r5, #SPOKE]
    ldr r1, =1238               @ measured: it sends 247.7 ms after the end of an answer, and asks 56.4 ms after the end of a message
    bl again
    movs r0, #20                @ hold the last bit a few us more
7:  subs r0, #1
    bne 7b
5:  ldr r1, [r4]                @ let go of blue
    movs r0, #0x0c
    lsls r0, r0, #8
    bics r1, r0
    str r1, [r4]
9:  pop {pc}

hear:
    movs r6, #0
    movs r7, #0
1:  movs r3, #8
2:  bl high                     @ r0 = the contacts, green high
    beq 5b
    ldr r2, =400                @ keep the last look at blue before green falls. 10 cycles a round
3:  mov r1, r0
    ldr r0, [r4, #0x10]
    lsls r0, r0, #25            @ green -> sign
    bpl 4f
    lsrs r0, r0, #25
    subs r2, #1
    bne 3b
    b 9b
4:  lsrs r1, r1, #6             @ blue -> carry
    movs r1, #0
    adcs r1, r1
    lsls r1, r1, #7
    lsrs r7, r7, #1
    orrs r7, r1
    subs r3, #1
    bne 2b
    adds r1, r5, r6
    strb r7, [r1, #HEARD]
    adds r6, #1
    cmp r6, #10
    blo 1b
    ldr r1, =282
    bl again
    ldrb r0, [r5, #HEARD+3]     @ the whole message is here. Byte 4 = the kind of camera, byte 2 = film speed. 00 or FF: blue can't be read, that says nothing
    cmp r0, #0
    beq 9b
    cmp r0, #0xff
    beq 9b
    strb r0, [r5, #TYPE]
    ldrb r0, [r5, #HEARD+1]
    strb r0, [r5, #ISO]
    b 9b

again:                          @ r1 = rounds of 200 us until the camera speaks next. Changes r0
    strh r1, [r5, #NEXT]
    movs r0, #0
    strh r0, [r5, #TIMER]
    bx lr

high:                           @ wait until green is high. Z = no: 0.9 ms gone, or X has fallen. r0 = the contacts. Changes r0, r1, r2
    ldr r2, =1500
1:  ldr r0, [r4, #0x10]
    lsls r1, r0, #25
    bmi 2f
    lsls r1, r0, #20
    bpl 3f
    subs r2, #1
    bne 1b
3:  movs r1, #0
2:  bx lr
low:                            @ the same for green low
    ldr r2, =1500
1:  ldr r0, [r4, #0x10]
    lsls r1, r0, #25
    bpl 2f
    lsls r1, r0, #20
    bpl 3f
    subs r2, #1
    bne 1b
3:  movs r1, #0
    bx lr
2:  movs r1, #1
    bx lr

stop:                           @ at 0x08002824: PB7 is low (the main chip fires). Stock waits r0 = 5000 us here. r4 = EXTI, r7 = GPIOB, r5 and r6 in use
    push {r5, lr}
    ldr r1, =OWN
    ldrb r5, [r1, #FILM]
    cmp r5, #0
    beq 9f
    cmp r5, #2
    beq 1f
    bl alive
    cmp r0, #0
    beq 9f
    b 6f
1:  movs r0, #100               @ CLE: hold the line for 100 us whatever green says: the main chip needs it low until the tube starts (84 us). The CLE's stop came after 160 us at the earliest
    ldr r3, =WAIT_US
    blx r3
6:  movs r0, #9
    lsls r0, r0, #27            @ GPIOA
    movs r1, #GREEN
    movs r2, #0x80              @ PB7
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
5:  str r2, [r7, #0x18]         @ STOP: PB7 high, the main chip cuts the tube
    lsrs r0, r3, #1             @ stock stays here for 5000 us, so that a bouncing contact cannot fire twice: wait for the rest of it
    ldr r3, =1700
    adds r0, r0, r3
    ldr r3, =WAIT_US
    blx r3
    movs r0, #GREEN             @ forget green's edges, they are no message
    str r0, [r4, #0x14]
    pop {r5, pc}
9:  ldr r0, =5000
    ldr r3, =WAIT_US
    blx r3
    pop {r5, pc}

b0:                             @ at 0x08005B42: the status for the main chip is ready at r2; r0 = 0 must stay. Bytes 0x16 and 0x17 mean nothing to the main chip in stock. Replaces ldr r3,=LAST; movs r1,#0
    mov r7, lr
    ldr r4, =OWN
    ldrb r5, [r4, #FILM]
    cmp r5, #0
    beq 9f
    ldr r1, =ASLEEP
    ldrb r1, [r1]
    cmp r1, #0
    beq 1f
    ldr r3, =LAST               @ asleep: stock notes the status as sent without sending it, so change nothing
    ldrb r1, [r3, #0x16]
    ldrb r5, [r3, #0x17]
    b 8f
1:  cmp r5, #1
    bne 2f
    bl alive
    movs r5, #0
    movs r1, #0
    cmp r0, #0
    beq 8f
    movs r0, #0
    movs r5, #FILMFLAG
    ldrb r1, [r4, #ISO]
    b 8f
2:  movs r1, #0
    movs r5, #CLEFLAG
    ldrb r3, [r4, #STUCK]
    cmp r3, #100                @ stop contact high for 20 ms: it can't tell anything
    blo 8f
    movs r5, #0
8:  strb r1, [r2, #0x16]
    strb r5, [r2, #0x17]
9:  ldr r3, =LAST
    movs r1, #0
    bx r7

boot:                           @ at 0x08004CD2: when this chip starts, stock notes the first status as sent without sending it. If only this chip was restarted, the main chip
    push {r4, lr}               @ could keep an old film flag. Mark byte 0x17 as not sent
    ldr r3, =0x08005811
    blx r3
    ldr r0, =LAST
    ldrb r1, [r0, #0x17]
    movs r2, #0x5a
    cmp r1, r2
    bne 1f
    movs r2, #0x5b
1:  strb r2, [r0, #0x17]
    pop {r4, pc}
.ltorg
