| Côté 68000 : menu de choix du son, puis, en mode FM, charge le pilote Z80 et lui transmet à chaque tick les
| 14 registres AY tenus par le runtime. Appelé à la place du début de $429A.

    .equ AY,      0xFF808E
    .equ MAGIC,   0xFFD300          | seul mot de RAM utilisé (zone libre)
    .equ MODE,    0xFFD302          | .b : 0 = FM, 1 = PSG (RAM effacée au reset)
    .equ GOD,     0xFFD303          | .b : 1 = god mode
    .equ LIVES,   0xFF9410          | RAM MSX $C410 : vies en réserve
    .equ HEALTH,  0xFF9415          | RAM MSX $C415 : vie de Simon (32 max)
    .equ STAGE,   0xFFD304          | .b : niveau choisi au menu (0 = normal)
    .equ APPLIED, 0xFFD305          | .b : niveau déjà écrit pendant l'intro
    .equ GSTATE,  0xFF9000          | RAM MSX $C000 : 2 démo, 3 intro, 4 chargement
    .equ PAD1,    0xA10003
    .equ VDPDATA, 0xC00000
    .equ VDPCTRL, 0xC00004
    .equ VDPINIT, 0x0F9C            | init vidéo du runtime (efface la VRAM)
    .equ ZRAM,    0xA00000
    .equ MBOX,    ZRAM+0x1F00
    .equ BUSREQ,  0xA11100
    .equ ZRESET,  0xA11200

    .text
    .globl hook
hook:
    bsr     stage
    tst.b   GOD
    beq.s   9f
    tst.b   LIVES
    beq.s   9f                      | hors partie
    cmpi.b  #1,LIVES
    bne.s   8f
    move.b  #2,LIVES
8:  tst.b   HEALTH
    beq.s   9f                      | mort en cours : laisser finir
    cmpi.b  #32,HEALTH
    bhs.s   9f
    move.b  #32,HEALTH
9:  tst.b   MODE
    bne.s   4f                      | PSG : ni Z80 ni YM2612
    movem.l %d0/%a0-%a1,-(%sp)
    cmpi.w  #0x464D,MAGIC
    beq.s   1f
    bsr     load
1:  move.w  #0x100,BUSREQ
2:  btst    #0,BUSREQ
    bne.s   2b
    lea     AY,%a0
    lea     MBOX,%a1
    moveq   #13,%d0
3:  move.b  (%a0)+,(%a1)+
    dbra    %d0,3b
    move.b  #1,(%a1)
    move.w  #0,BUSREQ
    movem.l (%sp)+,%d0/%a0-%a1
4:  movem.l %d0-%d2/%a0,-(%sp)      | instructions remplacées en $429A
    move.b  0xFFD347,%d1
    jmp     0x42A4

| Niveau de départ : mêmes écritures que la routine Konami en $5E34. Faites
| pendant l'intro d'une nouvelle partie, puis le choix est consommé.
stage:
    tst.b   STAGE
    beq.s   2f
    cmpi.b  #3,GSTATE
    bne.s   1f
    movem.l %d0/%a0,-(%sp)
    moveq   #0,%d0
    move.b  STAGE,%d0
    move.b  %d0,0xFFA000            | $D000 : numéro de niveau
    lea     0x1F5ED2+0x1E6A,%a0     | table $5E6A de la ROM MSX embarquée
    move.b  0(%a0,%d0.w),0xFFA002   | $D002 : bloc du château
    clr.b   0xFFA001                | $D001
    move.b  #1,0xFF940D             | $C40D
    lea     bcd,%a0
    move.b  0(%a0,%d0.w),0xFF9411   | $C411 : niveau affiché
    move.b  #1,APPLIED
    movem.l (%sp)+,%d0/%a0
    rts
1:  tst.b   APPLIED
    beq.s   2f
    clr.b   STAGE
    clr.b   APPLIED
2:  rts

bcd:    .byte 0x00,0x01,0x02,0x03,0x04,0x05,0x06,0x07,0x08,0x09
        .byte 0x10,0x11,0x12,0x13,0x14,0x15,0x16,0x17,0x18
    .even

load:
    move.w  #0x464D,MAGIC
    move.w  #0x100,BUSREQ
    move.w  #0x100,ZRESET
1:  btst    #0,BUSREQ
    bne.s   1b
    lea     z80blob,%a0
    lea     ZRAM,%a1
    move.w  #z80end-z80blob-1,%d0
2:  move.b  (%a0)+,(%a1)+
    dbra    %d0,2b
    clr.b   MBOX+14
    move.w  #0,ZRESET               | remet à zéro Z80 et YM2612
    moveq   #100,%d0
3:  dbra    %d0,3b
    move.w  #0x100,ZRESET
    move.w  #0,BUSREQ
    rts

| ---------------------------------------------------------------- menu
| Appelé à la place de « bsr VDPINIT » au démarrage, interruptions coupées.
| Les adresses de plan viennent de cette init : plan A en $C000, 32 cases.
    .globl menu
menu:
    jsr     VDPINIT
    movem.l %d0-%d7/%a0-%a2,-(%sp)
    lea     VDPDATA,%a1
    lea     VDPCTRL,%a2

    move.l  #0x44000000,(%a2)       | police en VRAM $0400 (tuile = code ASCII)
    lea     font,%a0
    move.w  #(fontend-font)/4-1,%d0
1:  move.l  (%a0)+,(%a1)
    dbra    %d0,1b

    move.l  #0xC0020000,(%a2)       | couleur 1 des palettes 0 (blanc),
    move.w  #0x0EEE,(%a1)
    move.l  #0xC0220000,(%a2)       | 1 (gris)
    move.w  #0x0666,(%a1)
    move.l  #0xC0420000,(%a2)       | et 2 (rouge)
    move.w  #0x022E,(%a1)

    lea     texts,%a0
2:  moveq   #0,%d0
    move.b  (%a0)+,%d0              | ligne
    bmi.s   3f
    moveq   #0,%d1
    move.b  (%a0)+,%d1              | colonne
    moveq   #0,%d2
    move.b  (%a0)+,%d2              | palette
    bsr     print
    bra.s   2b
3:  moveq   #0,%d7                  | choix courant
    bsr     choices
    bsr     showstage
    move.w  #0x8154,(%a2)           | affichage activé
    bsr     pad
    move.w  %d0,%d6
    moveq   #0,%d5                  | avancement du code Konami

4:  bsr     frame
    bsr     pad
    move.w  %d0,%d1
    not.w   %d6
    and.w   %d6,%d1                 | boutons nouvellement enfoncés
    move.w  %d0,%d6
    tst.w   %d1
    beq.s   4b
    bsr     konami
    move.w  %d1,%d0
    andi.w  #0x03,%d0               | haut / bas
    beq.s   5f
    eori.w  #1,%d7
    move.w  %d1,-(%sp)              | choices écrase d1
    bsr     choices
    move.w  (%sp)+,%d1
5:  move.w  %d1,%d0
    andi.w  #0x0C,%d0               | gauche / droite : niveau 0 à 18
    beq.s   7f
    moveq   #0,%d2
    move.b  STAGE,%d2
    addq.w  #1,%d2
    btst    #3,%d0
    bne.s   8f
    subq.w  #2,%d2
    bpl.s   8f
    moveq   #18,%d2
8:  cmpi.w  #19,%d2
    blo.s   9f
    moveq   #0,%d2
9:  move.b  %d2,STAGE
    move.w  %d1,-(%sp)
    bsr     showstage
    move.w  (%sp)+,%d1
7:  andi.w  #0xF0,%d1               | A, B, C ou Start
    beq.s   4b
6:  bsr     frame                   | attendre le relâchement
    bsr     pad
    andi.w  #0xF0,%d0
    bne.s   6b

    move.b  %d7,MODE
    jsr     VDPINIT                 | rend un écran vierge au jeu
    movem.l (%sp)+,%d0-%d7/%a0-%a2
    rts

| affiche « STAGE < nn > »
showstage:
    lea     stagetxt,%a0
    moveq   #18,%d0
    moveq   #9,%d1
    moveq   #0,%d2
    bsr     print
    moveq   #0,%d0
    move.b  STAGE,%d0
    lea     bcd,%a0
    move.b  0(%a0,%d0.w),%d0
    move.l  #0x44A20003,(%a2)       | ligne 18, colonne 17
    move.w  %d0,%d1
    lsr.w   #4,%d1
    addi.w  #0x30,%d1
    move.w  %d1,(%a1)
    andi.w  #15,%d0
    addi.w  #0x30,%d0
    move.w  %d0,(%a1)
    rts

stagetxt: .asciz "STAGE <    >"
    .even

| d1 = boutons nouvellement enfoncés, d5 = avancement. Haut Haut Bas Bas
| Gauche Droite Gauche Droite B A (re-saisir le code désactive).
| B et A appartenant au code sont retirés de d1 pour ne pas valider.
konami:
    lea     code,%a0
    cmp.b   0(%a0,%d5.w),%d1
    beq.s   2f
    cmpi.b  #0x01,%d1               | un Haut peut recommencer la séquence
    bne.s   1f
    cmpi.w  #2,%d5
    beq.s   4f                      | troisième Haut : on reste à deux
    moveq   #1,%d5
    rts
1:  moveq   #0,%d5
    rts
2:  addq.w  #1,%d5
    cmpi.w  #9,%d5
    blo.s   4f
    cmpi.w  #10,%d5
    blo.s   3f
    moveq   #0,%d5
    eori.b  #1,GOD
    lea     godon,%a0
    tst.b   GOD
    bne.s   5f
    lea     godoff,%a0
5:  moveq   #26,%d0
    moveq   #10,%d1
    moveq   #2,%d2
    bsr     print
3:  moveq   #0,%d1
4:  rts

code:   .byte 0x01,0x01,0x02,0x02,0x04,0x08,0x04,0x08,0x10,0x40
godon:  .asciz "GOD MODE ON"
godoff: .asciz "           "
    .even

| d0 = ligne, d1 = colonne, d2 = palette, a0 = chaîne terminée par 0
print:
    lsl.w   #6,%d0
    add.w   %d1,%d1
    add.w   %d1,%d0                 | décalage dans le plan A
    swap    %d0
    clr.w   %d0
    addi.l  #0x40000003,%d0         | écriture VRAM à $C000 + décalage
    move.l  %d0,(%a2)
    ror.w   #3,%d2                  | palette en bits 13-14
1:  moveq   #0,%d0
    move.b  (%a0)+,%d0
    beq.s   2f
    or.w    %d2,%d0
    move.w  %d0,(%a1)
    bra.s   1b
2:  rts

choices:
    lea     optfm,%a0
    moveq   #12,%d0
    moveq   #6,%d1
    moveq   #0,%d2
    tst.w   %d7
    beq.s   1f
    lea     offfm,%a0
    moveq   #1,%d2
1:  bsr     print
    lea     offpsg,%a0
    moveq   #15,%d0
    moveq   #6,%d1
    moveq   #1,%d2
    tst.w   %d7
    beq.s   2f
    lea     optpsg,%a0
    moveq   #0,%d2
2:  bra     print

| attend le début du prochain retour vertical
frame:
1:  move.w  (%a2),%d0
    btst    #3,%d0
    bne.s   1b
2:  move.w  (%a2),%d0
    btst    #3,%d0
    beq.s   2b
    rts

| d0 = S A C B R L D H (1 = enfoncé) en bits 7..0, hors R et L inutilisés
pad:
    move.b  #0x40,PAD1
    nop
    nop
    moveq   #0,%d0
    move.b  PAD1,%d0
    move.b  #0x00,PAD1
    nop
    nop
    moveq   #0,%d1
    move.b  PAD1,%d1
    move.b  #0x40,PAD1
    andi.w  #0x3F,%d0               | C B R L D H
    andi.w  #0x30,%d1               | Start A
    lsl.w   #2,%d1
    or.w    %d1,%d0
    not.w   %d0
    andi.w  #0xFF,%d0
    rts

texts:                              | ligne, colonne, palette, texte
    .byte   4,9,2
    .asciz  "VAMPIRE KILLER"
    .byte   8,10,0
    .asciz  "CHOIX DU SON"
    .byte   20,9,1
    .asciz  "HAUT/BAS : SON"
    .byte   22,5,1
    .asciz  "GAUCHE/DROITE : STAGE"
    .byte   24,9,1
    .asciz  "START : JOUER"
    .byte   -1
optfm:  .asciz "> FM STEREO + DRUMS"
offfm:  .asciz "  FM STEREO + DRUMS"
optpsg: .asciz "> PSG ORIGINAL     "
offpsg: .asciz "  PSG ORIGINAL     "
    .even
font:
    .incbin "font.bin"
fontend:

z80blob:
    .incbin "z80.bin"
z80end:
