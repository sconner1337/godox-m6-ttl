@ Main chip (Cortex-M4, 168 or 56 MHz). TTL firing path 0x0800F7D4: stock burns 26 us. If the shot came over the shoe and the hot-shoe chip
@ says "M6 TTL in TTL mode" with M6 picked, "Leica M7 in TTL mode" with M7 picked, or "silent camera in TTL mode" with CLE picked: burn until its line (PA10) goes high, full power at most. In every other case: stock.
.syntax unified
.cpu cortex-m4
.thumb
.global prep, early, burst, heat
.equ MAXUS, 2990                @ longest burst, normal head (stock full power: 3000)
.equ MAXWIDE, 495               @ the same with the wide panel / diffuser in place (stock full power there: 500)
.thumb_func
film:                           @ r0 = 1 only for a shot that came in over the shoe contact, flash in TTL, matching film flag from the hot-shoe chip. Changes r0, r1
    ldr r0, =0x2000060d         @ set by the shoe handler 0x08010448 alone, around its shot (radio receiver mode clears it first)
    ldrb r0, [r0]
    cmp r0, #1
    bne 1f
    ldr r0, =0x20000584         @ flash mode
    ldrb r0, [r0]
    tst r0, #3
    bne 1f
    ldr r0, =PICKED             @ the user has picked M6, M7, or CLE mode on the flash
    ldr r0, [r0]
    ldr r1, =M6WORD
    cmp r0, r1
    beq 2f
    ldr r1, =M7WORD
    cmp r0, r1
    beq 4f
    ldr r1, =CLEWORD            @ or the CLE mode
    cmp r0, r1
    bne 1f
    movs r1, #0xc1              @ the flag that goes with CLE
    b 3f
4:  movs r1, #0xa7              @ the flag that goes with Leica M7
    b 3f
2:  movs r1, #0xa5              @ the flag that goes with M6 TTL
3:
    ldr r0, =0x200003d8         @ no wireless
    ldrb r0, [r0]
    cbnz r0, 1f
    ldr r0, =0x20000e8b         @ film flag from the hot-shoe chip
    ldrb r0, [r0]
    cmp r0, r1
    bne 1f
    movs r0, #1
    bx lr
1:  movs r0, #0
    bx lr

.thumb_func
prep:                           @ at 0x0800F7DA: replaces bic r1,r1,#8. r4 = 0 = "nothing burnt" for the path that skips the burst (radio master)
    bic r1, r1, #8
    movs r4, #0
    bx lr

.thumb_func
early:                          @ at 0x0800F7F8: stock 8 us pause before the tube. If the camera has already said stop by then, do not light the tube at all
    push {r5, lr}
    ldr r1, =0x080279fd
    blx r1
    bl film
    cbnz r0, 3f
    ldr r0, =0x2000060d         @ not a film shot: stock. But a shot from the shoe while the lock of a film burst is still on stays dark, also when M6
    ldrb r0, [r0]               @ has just been switched off
    cmp r0, #1
    bne 1f
    bl locked
    cbz r0, 1f
    b 2f
3:  ldr r1, =0x40020000
    ldr r1, [r1, #0x10]
    tst r1, #0x400
    bne 2f
    bl locked                   @ still locked from the last film burst: no second one, whatever "ready" says
    cbz r0, 1f
2:  pop {r5, lr}
    ldr r1, =0x0800f80f         @ as if the burst had been switched off: r4 = 0 = nothing burnt
    bx r1
1:  pop {r5, pc}

.thumb_func
burst:                          @ at 0x0800F804. Tube is already on (PA1). r0 = 26, r4 = GPIOA. Returns with the tube off, r0 = us burnt, 0 = stock burst
    mov r12, lr
    bl film
    mov lr, r12
    cbz r0, plain               @ test button, radio, slave, sync socket, any other camera, or a bare contact: stock
    movw r0, #MAXUS
    ldr r1, =0x20000603         @ wide panel in place?
    ldrb r1, [r1]
    cbz r1, 1f
    movw r0, #MAXWIDE
1:  mov r12, r0                 @ (r5-r11 belong to the caller)
    ldr r2, =0x40023804         @ the real clock, read from the clock generator: stock's own note at 0x20000089 changes a moment BEFORE the clock does
    ldr r2, [r2]
    ubfx r2, r2, #6, #9
    cmp r2, #56
    it ne
    movne r2, #168
    muls r0, r2, r0
    ldr r1, =0xE000E010         @ SysTick, used as in stock 0x08027874
    movs r3, #0
    str r3, [r1]                @ stop it before setting it up
    str r0, [r1, #4]
    str r3, [r1, #8]
    movs r3, #5
    str r3, [r1]
1:  ldr r3, [r1]
    tst r3, #0x10000
    bne 2f
    ldr r3, [r4, #0x10]
    tst r3, #0x400
    beq 1b
    mov r3, #0x20000
    str r3, [r4, #0x18]         @ tube off
    movs r3, #0
    str r3, [r1]                @ freeze the count, then see whether the time ran out at the same moment
    ldr r3, [r1]
    tst r3, #0x10000
    bne 2f
    ldr r3, [r1, #8]
    subs r0, r0, r3
    udiv r0, r0, r2
    adds r0, #2                 @ rounded up, and the moment between tube on and the start of the count
    bx lr
2:  mov r3, #0x20000
    str r3, [r4, #0x18]         @ tube off, full burst
    mov r0, r12
    bx lr
plain:
    movs r0, #26
    push {r4, lr}
    ldr r1, =0x08027875
    blx r1
    mov r3, #0x20000
    str r3, [r4, #0x18]
    movs r0, #0
    pop {r4, pc}

.thumb_func
heat:                           @ at 0x0800F81C. r0 = us burnt. 0: stock 100 us pause. Else as the manual path: 3000 us pause, then count the heat
    cbnz r0, 1f
    movs r0, #100
    ldr r1, =0x080279fd
    bx r1
1:  push {r4, r5, r6, lr}
    adr r1, steps               @ power step for the heat counter, always rounded up (stock tables 0x0805075C, one per head position)
    ldr r2, =0x20000603
    ldrb r2, [r2]
    cbz r2, 3f
    adds r1, #12
3:  movs r4, #100
4:  ldrh r2, [r1], #2
    cmp r0, r2
    bhi 2f
    subs r4, #10
    cmp r4, #50
    bhi 4b
2:  movw r0, #3000
    ldr r1, =0x080279fd
    blx r1
    ldr r1, =0x200005cf         @ not a high-speed-sync burst
    movs r0, #0
    strb r0, [r1]
    ldr r1, =0x20000509         @ as the manual path (0x0801618C): 0 after a burst of 1/2 power or more, else 1 (stock TTL path: always 1)
    cmp r4, #90
    it lo
    movlo r0, #1
    strb r0, [r1]
    ldr r5, =0x2000060c         @ TTL power the counter reads
    ldrb r6, [r5]
    strb r4, [r5]
    ldr r1, =0x08013e11
    blx r1
    strb r6, [r5]
    ldr r1, =LOCK               @ not ready again until the capacitor has been measured afresh (and the X contact has opened): 12 rounds of 5 ms.
    ldr r0, =LOCKED+12          @ Stock would keep "ready" on an old measurement. The measurements and the charger are left alone
    str r0, [r1]
    ldr r1, =0x200005cc
    movs r0, #0
    strb r0, [r1]
    pop {r4, r5, r6, pc}
.align 2
steps: .hword 312, 156, 92, 65, 46, 0   @ normal head: 1/2, 1/4, 1/8, 1/16, 1/32
    .hword 201, 113, 76, 54, 39, 0      @ wide panel

.global tick, gate
.equ LOCK, 0x2001fa00           @ RAM above the stack (0x2001F438), touched by nobody (checked in the emulator). NOT 0x2001FFF0: that is the restart marker of stock. Unknown at power-on, hence the pattern
.equ LOCKED, 0xf17a5c00
.thumb_func
locked:                         @ r0 = rounds left (1-12), 0 = no lock. Changes r0, r1
    ldr r0, =LOCK
    ldr r0, [r0]
    ldr r1, =LOCKED
    subs r0, r0, r1
    cmp r0, #12
    it hi
    movhi r0, #0
    bx lr

.thumb_func
tick:                           @ at 0x0802D6DC: every 5 ms, right before stock's charge control 0x0801093C: count the lock down
    push {r4, lr}
    bl locked
    cbz r0, 1f
    ldr r1, =0x200005cc         @ in case this service was just writing "ready" when the shot came
    movs r2, #0
    strb r2, [r1]
    ldr r1, =LOCK
    ldr r2, [r1]
    subs r2, #1
    str r2, [r1]
1:  pop {r4, lr}
    ldr r0, =0x0801093d
    bx r0

.thumb_func
gate:                           @ at 0x0800DAD8, the only place where stock turns "ready" on after charging. Locked: leave by stock's own "not now" exit
    push {r4, lr}
    bl locked
    cbz r0, 1f
    ldr r4, =0x2000060f
    ldr r1, =0x0800db53
    bx r1
1:  ldr r0, =0x200005cd         @ the instruction this jump replaced
    ldr r1, =0x0800dadd
    bx r1
.ltorg


.equ PICKED, 0x2001fc00         @ our RAM above the stack, see look.c (struct own, first word)
.equ M6WORD, 0x364d5f4e         @ M6 mode picked; anything else = not
.equ M7WORD, 0x374d5f4e         @ M7 mode picked
.equ CLEWORD, 0x454c435f        @ CLE mode picked
.global cycle, screen, load, pack, button, defaults
.thumb_func
cycle:                          @ at 0x0800EFD8, the panel's mode button in TTL: r0 = mode byte, r1 = wireless, r2 = its address. Stock goes to M. TTL > M6 > M7 > CLE > M
    push {r0, r1, r2, lr}
    mov r0, r1
    ldr r3, =c_cycle
    blx r3
    mov r3, r0
    pop {r0, r1, r2, lr}
    cbnz r3, 1f
    and r0, r0, #0xf8           @ the instruction this call replaced
    bx lr
1:  ldr r3, =0x0800efeb         @ stay in TTL: on to what stock does after a change
    bx r3

.thumb_func
screen:                         @ at 0x08044A0C, every pass of the screen update: the stock distance band first (stock skips it in Multi), then ours
    push {r4, lr}
    ldr r1, =0x20000584
    ldrb r1, [r1]
    and r1, r1, #3
    cmp r1, #2
    beq 1f
    ldr r1, =0x0800e8b9
    blx r1
1:  mov r4, r0
    ldr r1, =c_screen
    blx r1
    mov r0, r4
    pop {r4, pc}

.thumb_func
button:                         @ at 0x0802C054: stock writes "TTL", "M" or "Multi" on the panel's mode button; then ours
    push {r4, lr}
    ldr r2, =0x0803b3ad
    blx r2
    ldr r1, =c_button
    blx r1
    pop {r4, pc}

.thumb_func
load:                           @ at 0x080190DC: settings record -> variables, then our two values
    push {r4, lr}
    ldr r1, =0x080310e5
    blx r1
    ldr r1, =c_load
    blx r1
    pop {r4, pc}

.thumb_func
defaults:                       @ at 0x0801912E (no saved settings) and 0x0800C8C6 (factory reset): stock's defaults, then ours, before they are saved
    push {r4, lr}
    ldr r1, =0x0800e70d
    blx r1
    ldr r1, =c_defaults
    blx r1
    pop {r4, pc}

.thumb_func
pack:                           @ at 0x0801D4CA and 0x08016BC4: variables -> record, then ours
    push {r4, lr}
    mov r4, r0
    ldr r1, =0x0800dded
    blx r1
    mov r0, r4
    ldr r1, =c_pack
    blx r1
    pop {r4, pc}
.ltorg

@ ---- added for the Leica look
.global touch, up, down
.thumb_func
touch:                          @ in place of LVGL's read of the finger (pointer at 0x08040B80): r0 = driver, r1 = where the answer goes
    push {r4, lr}
    mov r4, r1
    ldr r2, =0x0804f849
    blx r2
    mov r0, r4
    ldr r1, =c_touch
    blx r1
    pop {r4, pc}
.thumb_func
up:                             @ at 0x0800DD2A and 0x0800DD34, the wheel's two handlers. r0 = clicks
    movs r1, #1
    b 1f
.thumb_func
down:
    movs r1, #0
1:  ldr r2, =c_wheel
    bx r2
.ltorg

@ ---- standby LED: smooth ~2 s gamma-corrected breathe on PC11 every 8 s (replacing stock's 1 s brief flash at 0x08021244)
@ On entry from 0x08021244 (via B.W): running on 16 MHz HSI after STOP wake, cpsid i active, SysTick stopped.
@ Live caller registers that must be preserved: r4=0, r5=standby state ([r5,#0]=wake flag, [r5,#14]=standby sec counter),
@ r6=0xAAAA (IWDG key), r7=IWDG handle ptr ([r7]=IWDG->KR), r8, r9, sl=GPIOC->ODR, fp.
.global standby_led
.thumb_func
standby_led:
    ldrh r0, [r5, #14]          @ standby second counter (just incremented on this RTC wake)
    and r1, r0, #7
    cmp r1, #6                  @ 6 x 1 s STOP + ~2.1 s breathe = 8 s cycle (advances counter by +2 after breathe)
    bne 9f                      @ silent wake: back to STOP immediately
    push {r4, r8, r9, fp}
    ldr r3, =0x40013C00         @ EXTI base (kept in r3 across breathe loop for <1 us wake polling)
    ldr r4, =0xE000E010         @ SysTick (stopped in STOP mode; save CTRL & LOAD)
    ldr r8, [r4, #0]
    ldr r9, [r4, #4]
    movs r0, #0
    str r0, [r4, #0]
    movs fp, #0                 @ frame = 0..2047 (2048 * 1.024 ms = 2.097 s)
1:  ldr r0, [r3, #0]            @ EXTI->IMR
    ldr r1, [r3, #0x14]         @ EXTI->PR
    ands r0, r0, r1
    lsls r0, r0, #16            @ GPIO wake lines 0..15 only (ignore RTC line 17)
    bne 7f
    tst fp, #0xff
    bne 2f
    ldr r0, [r7, #0]            @ feed IWDG every 256 frames (~262 ms)
    str r6, [r0, #0]
2:  mov r0, fp                  @ symmetric triangle t in 0..511
    movw r1, #2047
    cmp r0, #1024
    it hs
    subhs r0, r1, r0
    lsrs r0, r0, #1             @ t in 0..511
    movw r1, #1536              @ h = (t * t * (1536 - 2*t)) >> 18  (Hermite smoothstep, 0..511)
    sub r1, r1, r0, lsl #1
    mul r0, r0, r0
    mul r0, r1, r0
    lsrs r0, r0, #18
    mul r0, r0, r0              @ duty = (h * h) >> 8  (gamma ~2.0, 0..1020 out of 1024)
    lsrs r0, r0, #8
    lsls r2, r0, #4             @ on_ticks = duty * 16 (0..16320 ticks at 16 MHz HSI = 0..1020 us)
    cbz r2, 4f                  @ duty == 0: keep PC11 off for full 16384 ticks
    ldrh r0, [sl, #0]           @ PC11 ON (green button LED)
    orr r0, r0, #0x800
    strh r0, [sl, #0]
    subs r1, r2, #1             @ SysTick counts LOAD+1 cycles
    movs r0, #0
    str r1, [r4, #4]
    str r0, [r4, #8]            @ clear VAL & COUNTFLAG
    movs r0, #5
    str r0, [r4, #0]            @ ENABLE | CLKSOURCE (TICKINT=0)
3:  ldr r0, [r3, #0]            @ poll EXTI continuously (<1 us latency for short PA5/PC13/PC4 pulses)
    ldr r1, [r3, #0x14]
    ands r0, r0, r1
    lsls r0, r0, #16
    bne 7f
    ldr r0, [r4, #0]
    tst r0, #0x10000
    beq 3b
    movs r0, #0
    str r0, [r4, #0]
4:  ldrh r0, [sl, #0]           @ PC11 OFF
    bic r0, r0, #0x800
    strh r0, [sl, #0]
    rsb r2, r2, #16384          @ off_ticks = 16384 - on_ticks (64..16384)
    subs r1, r2, #1
    movs r0, #0
    str r1, [r4, #4]
    str r0, [r4, #8]
    movs r0, #5
    str r0, [r4, #0]
5:  ldr r0, [r3, #0]
    ldr r1, [r3, #0x14]
    ands r0, r0, r1
    lsls r0, r0, #16
    bne 7f
    ldr r0, [r4, #0]
    tst r0, #0x10000
    beq 5b
    movs r0, #0
    str r0, [r4, #0]
    add fp, fp, #1
    cmp fp, #2048
    blo 1b
    ldr r0, [r3, #0]            @ final EXTI check after frame 2047 (no blind spot before re-entering STOP)
    ldr r1, [r3, #0x14]
    ands r0, r0, r1
    lsls r0, r0, #16
    bne 7f
    ldr r0, [r7, #0]            @ breathe complete: feed IWDG, restore SysTick, advance standby counter by +2 s
    str r6, [r0, #0]
    str r9, [r4, #4]
    movs r0, #0
    str r0, [r4, #8]
    str r8, [r4, #0]
    ldrh r0, [r5, #14]
    adds r0, r0, #2
    strh r0, [r5, #14]
    pop {r4, r8, r9, fp}
9:  ldr r0, =0x080210b3         @ back to STOP loop
    bx r0
7:  ldrh r0, [sl, #0]           @ wake event pending mid-breathe: turn PC11 off immediately
    bic r0, r0, #0x800
    strh r0, [sl, #0]
    movs r0, #0
    str r0, [r4, #0]
    str r9, [r4, #4]
    str r0, [r4, #8]
    str r8, [r4, #0]
    ldr r0, [r7, #0]
    str r6, [r0, #0]
    pop {r4, r8, r9, fp}
    cpsie i                     @ service pending EXTI ISR (clears EXTI->PR; PA5/PC13/PC4 glitches set [r5,#0]=1)
    dsb
    isb
    nop
    nop
    cpsid i
    ldrb r0, [r5, #0]
    cbz r0, 8f                  @ real wake -> jump to stock wake-up path
    strb r4, [r5, #0]           @ spurious PA5/PC13/PC4 glitch -> clear flag (r4==0) and return to STOP
    b 9b
8:  ldr r0, =0x08021113         @ full wake-up path
    bx r0
.ltorg
