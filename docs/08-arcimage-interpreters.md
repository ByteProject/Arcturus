# arc_image for interpreter authors: the contract, the format, the loaders

Version 1.6

This is the implementer's guide to arc_image, the optional picture band in
Arcturus games. Everything you need to support it is here: this document,
a working reference loader for your machine, and the test pictures. You
should not need to read the Arcturus source at all.

First, where the art comes from, since that is what everyone asks. The
author paints one master picture per scene, a PNG at 320x72 or 320x96.
Everything else is generated from it by the `arcimg` tool, and nobody ever
edits the generated files by hand:

- For the retro machines, arcimg writes one small `.arc` file per picture
  per machine (`8.C64`, `8.CPC`, and so on). The pixels inside are already
  in that machine's own memory order, so your loader unpacks bytes and
  never converts anything.
- For modern systems there is no conversion at all. The master PNGs are
  simply packed into a Blorb.

So the masters are the single source, and the files you read are delivery
copies that get rebuilt whenever the art changes.

What you get when you take on a machine:

- this document: part A, part B, and your machine's chapter in part C;
- `arc_image/probes/<target>/`, a working reference loader for that
  machine, commented against this spec, with its build command;
- the two test pictures, `9.<TAG>` and `12.<TAG>`, the same scene in both
  band shapes (they are named after the modes, and the ids inside match);
- the `arcimg` tool itself. `arcimg render X.arc -o X.png` turns any `.arc`
  back into a PNG, so you can see exactly what your loader should be
  putting on screen, and `arcimg convert` makes fresh assets from master
  PNGs.

## Part A: the interpreter contract

arc_image adds a picture band to a conformant Z-machine version 5, 7,
or 8 interpreter: a picture across the top of the screen, with the text
area and status line below it. The extension is defined for all three
versions because the Standard defines them as identical apart from file
size and packed-address scale; an interpreter that supports version 7
would need extra effort NOT to support arc_image there. Arcturus
itself emits versions 5 and 8 only. A game that uses pictures is still
an ordinary story file, and an interpreter that knows nothing about
arc_image plays it unchanged as text. Here is the whole contract.

1. CAPABILITY. If your interpreter can show pictures AND has pictures
   for the story being played, set Flags 1 bit 1 (the Standard's
   "picture displaying available" bit) at boot, and set it again after
   restart and restore, since the Z-machine rewrites the header on both.
   A text-only build, or a story that comes without pictures, leaves
   the bit alone.

   Advertise per story, not per interpreter. An interpreter with a text
   mode plays old games too, and games compiled with Inform 6.10 (the
   mid-1990s releases; Balances is one) carry a status-line routine
   that reads this same bit with its version 3 meaning, "the status
   line is a clock", and prints the score and turn counters as a time
   of day when it is set. Those games never draw and never need the
   bit, so decide at load time, from the presence of the story's
   picture set, the way the shipped interpreters do: Haumea arms
   pictures from the disk's picture index and a text-only disk leaves
   the bit clear; Varuna sets it only when an image band exists.

   OPTIONAL, for an interpreter that cannot know. Where pictures are
   loose files beside the story and nothing indexes them (a FAT32 card,
   a TRSDOS disk), the interpreter has no picture set to consult before
   the first draw. For that case only, the story itself says whether it
   draws: arcc sets Flags 2 bit 3 (the Standard's "game wants to use
   pictures" request bit) in every story that uses draw_image, and
   leaves it clear otherwise, as every non-Arcturus version 5 game
   does. Such an interpreter sets Flags 1 bit 1 only when Flags 2 bit 3
   is set in the story as loaded, one header read at boot and again
   after restart and restore. An interpreter that already knows from
   its own picture index needs none of this and keeps its rule; the
   game never reads Flags 2 bit 3 itself, and clearing it, as the
   Standard allows for a request an interpreter cannot honor, changes
   nothing. Stories compiled before arcc 2.28.3 carry the bit clear and
   play as text on an interpreter that reads it; recompile to restore
   their pictures there.

   The game reads that bit while it runs and never draws when it is
   clear, so on an interpreter that does not advertise pictures the draw
   opcode is never even reached. And if it somehow were, the Standard
   says unknown EXT opcodes are to be skipped (1.1, section 14.2). So
   there are two layers of safety here, and you get the outer one for
   free by doing nothing.

   A third layer covers the interpreters that decode ahead. An engine
   that compiles a whole basic block to native or to JavaScript before
   running any of it (the JIT-style web engines do this) meets every
   instruction in the block, including the ones a runtime guard would
   have skipped, so a guard alone does not hide a private opcode from
   it. The library therefore issues `draw_image` from a routine that
   holds nothing else, called only after the capability bit said yes. A
   routine is decoded when it is called, so on a text-only interpreter
   that routine is never entered, never decoded, and the opcode is never
   seen at all. Nothing is asked of you here; it is simply why an
   engine that halts on unknown extended opcodes still plays these
   stories.

   That covers decoding a block at a time. It does not cover an engine
   that pre-analyses whole functions, walking call targets before
   anything runs: such an engine reaches the routine without the
   capability bit ever being read, and the opcode is in front of it
   again. If you build one, the rule that keeps every private-opcode
   story playable is to raise nothing at analysis time and fault only
   when execution actually arrives at the instruction. The capability
   bit is the real gate, and it is a run-time value.

2. THE OPCODE. EXT:0x80 (extended opcode 128, in the range the Standard
   reserves for private use), named `draw_image`, two operands, no store, no
   branch:

       draw_image image-id mode

   - `image-id` is the resource slot: the picture to show is the asset
     numbered image-id for this platform (the file naming is per target,
     part C). id 0 means CLEAR the band.
   - `mode` tells you how tall the band is, and it is the authority on
     that. There are two band modes, named after where they come from,
     and mode 0, which has no fixed band:

         mode 9    Arthur mode    9 text rows, 72 pixels tall
         mode 12   DAAD mode     12 text rows, 96 pixels tall
         mode 0    picture size   modern interpreters only (point 2a)

     Modes 9 and 12 are the portable ones. Only they guarantee that a
     game's pictures can be carried from a modern system all the way down
     to every supported retro machine.

     Infocom's Arthur put its pictures in the shallower band across the
     top third of the screen; the DAAD games used the deeper one across
     the upper half. The band is always the mode times 8 pixel rows, in
     the machine's own pixels, which is why both numbers land on whole
     text rows and the text below always sits flush.

     In modes 9 and 12, size your screen from this operand alone. Never
     measure a picture to decide your layout: on an 8-bit machine you have to lay out the
     screen, and often your memory, before a picture is anywhere near
     loaded. In practice a game keeps one mode from beginning to end, but
     honour the operand on every call rather than assuming.
   - An unknown id, a missing or unreadable asset: IGNORE the call silently
     and play on. A picture is presentation, never game state.
   - OPERAND WIDTHS. Both operands are ordinary Z-machine operands: the
     instruction stream encodes each as a small constant, a large
     constant, or a variable, and after decoding both are 16-bit values.
     Decode them generically and the widths never concern you. For your
     own tables: the image id is a WORD by format (the .arc header stores
     it as one, part B), so do not build byte-wide id tables; the mode
     fits a byte by design, and its values are 9, 12 and 0.

2a. MODE 0, THE PICTURE'S OWN SIZE. Mode 0 is for games that are written
   for modern systems only and whose pictures were not made for a band: a
   map, a photograph, a tall portrait, a painting of any shape. The game
   names the picture, and the interpreter reads the size from the picture
   file.

   Mode 0 is a choice for the whole game, like 9 and 12. A game that wants
   its pictures on retro machines uses 9 or 12.

   WHAT A MODERN INTERPRETER DOES. "Modern" here means an interpreter that
   reads the original pictures from a Blorb or a directory and can scale
   them.

   - Read the width and height from the picture, and keep its proportions.
     Never stretch it and never cut anything off.
   - Limit its height. A picture takes at most two thirds of the window's
     height, and at least 8 lines of text stay visible below the status
     line. Where the two disagree, in a small window or with a large font,
     the 8 lines win. A picture that would be taller is scaled down as a
     whole.
   - How far to enlarge a small picture is up to you. Whole steps (2x, 3x)
     with the picture centered keep pixel art crisp, and it is what Actaea
     does.
   - Work the size out again when the window changes.
   - Pictures in one game may differ in size, so the space they take may
     change from one picture to the next. The rules for a band that appears
     or changes (point 3) apply each time: no unread line is lost, and no
     text is covered.
   - Everything else is as in modes 9 and 12. The picture stays until the
     next draw, id 0 takes it down, and an id you cannot resolve is ignored.

   Mode 0 is optional. An interpreter that only knows the two bands treats
   a mode 0 draw as a clear: it takes the current picture down and shows
   nothing, and the game plays on as text.

   WHAT A RETRO INTERPRETER DOES. Nothing. There is no case to handle and
   no code to add. A picture that does not have a band size cannot be
   converted for a retro machine (`arcimg convert` refuses it), so a retro
   disk of a mode 0 game holds no pictures and is built as a text game. The
   capability bit stays clear, and the draw is never reached.

   One rule follows for anyone writing a retro interpreter or a disk
   builder: take the band's height from the converted picture files, which
   carry 9 or 12 in their header (part B), and never calculate it from the
   operand of a draw.

3. THE BAND. On a fixed-screen interpreter (the retro machines, and any
   modern one that models the classic Z-machine screen) the picture
   occupies the top of the screen; the interpreter's text screen model
   (including the Z-machine upper window and status line) lives strictly
   below it. Modes 9 and 12 must both work. The band persists across turns
   until the next draw_image call replaces or clears it; the story's library
   already deduplicates (a re-LOOK issues no draw), so the interpreter needs
   no redraw caching of its own.

   TWO PROFILES, ONE INVARIANT. The invariant behind everything below
   is that the player never loses unread text and a picture never
   covers the current beat (the beat rule, the retro section). An
   interpreter satisfies it in one of two ways, and the choice is the
   interpreter author's, made for the machine; the machines named here
   are examples, not a roster. The WINDOWED PROFILE is for anything
   with the horsepower to move a live page: the desktop interpreters
   and the web, the ST, Amiga, DOS, and MSX2 class, and the modern
   retro machines (the MEGA65, the Spectrum Next). There the band
   appears with the first draw and the rules of this section apply in
   full. The FIXED-BAND PROFILE is for the classic 8-bits, where
   performance and simple elegance carry equal weight: the band stands
   from boot and never comes down, and the retro section replaces this
   section's first-draw and release machinery with something much
   smaller.

   THE FIRST DRAW RE-BASES THE SCREEN (windowed profile). Until the first draw_image
   whose id is not 0, the band does not exist: the text window is the
   WHOLE screen, and a long intro pages exactly as any long text does,
   [MORE] at genuine window-full and never earlier. The first nonzero
   draw arrives with the first room's text and re-bases the screen: the
   band appears at the top, and EVERYTHING visible on the current page,
   intro tail and banner included, ends up below it. How it gets there
   is yours (scroll it, redraw it); that it gets there is the contract.
   Update the header's screen-height field to the rows that remain,
   exactly as you would for any screen change. Two consequences fall
   out on their own: an intro that fits below the band boots as one
   composition, picture above, all its text below; and an intro long
   enough to page never shows a picture until the page the room text
   lands on. THE RE-BASE NEVER EATS A LINE. Every line on the page
   being re-based is unread (no input has intervened), so none of it
   may be discarded. If the page fits below the band, it goes below
   whole. If it does NOT fit, page it below the band from its top:
   band above, the first window-full of the page, a genuine [MORE],
   and so on until the newest lines stand bottom-anchored above the
   prompt. The final frame is the same tail either way; the
   difference is that every line passed before the player's eyes on
   the way, behind honest [MORE]s. An interpreter with scrollback
   keeps the older frames reachable too, but scrollback never
   substitutes for the [MORE]s. No advance declaration exists or is
   needed: the first real draw_image IS the declaration. (A clear that arrives before any
   picture was ever shown reserves nothing and is a no-op.)

   WHAT A CLEAR MEANS IS FIXED; WHAT IT LOOKS LIKE IS PROFILED. Id 0
   takes the current picture down, always. What happens to the SPACE
   depends on the profile. On the fixed-band profile the answer is
   fixed: the band blanks and keeps its rows, always (the retro
   section). On the windowed profile it is the interpreter author's
   discretion. KEEP the band reserved if
   you like: a blank strip in the background color, the text area
   below keeping its size, the layout holding still. Or RELEASE it:
   give the rows back to the text area, and re-base the band when the
   next nonzero draw arrives (the first-draw machinery above, run
   again). Actaea's window releases: enter a pictureless room and the
   prose takes the whole window; walk on and the band returns. All of
   these presentations are fully conformant, and a game must not
   assume any of them. Clears happen in ordinary play (a room without
   a picture in a game whose other rooms have them). Note that the
   library sends the game's real mode even on a clear call, so in modes 9
   and 12 a clear still tells you the band's shape.

   ON A MODERN INTERPRETER, PRESENTATION IS YOURS. The fixed band is only
   binding where a fixed screen makes it so. If you are not tied to a cell
   grid, show the picture however suits your interpreter: scrolled inline
   with the prose so earlier scenes stay visible above, in a resizable
   panel, faded between scenes. Keep three things and the rest is up to
   you. Hold the mode's aspect (mode x 8 rows across the width, or the
   picture's own in mode 0; scale as much as you like, just do not stretch
   it out of shape). Keep each
   picture tied to the moment it was drawn. And let id 0 take the current
   picture down. That freedom is on purpose, so the same stream of
   draw_image calls can drive a pinned band on an 8-bit machine and a
   flowing gallery in a browser, both of them correct.

3a. THE ORDER YOU CAN RELY ON (the op contract). If your layout moves the
   status line when the band changes (the releasing choice above), you
   need to know WHEN the bar is repainted relative to the image ops.
   Cosmos guarantees two invariants, on the wire, in every game built
   from arcc 1.3.39 on:

   - EVERY FULL-SCREEN ERASE IS IMMEDIATELY FOLLOWED BY RE-ESTABLISHMENT.
     An erase_window -1 (a game recoloring its background, or an
     explicit clear_screen) unsplits and wipes everything, bar included;
     the very next ops re-split and repaint the bar. You never sit on a
     dead split waiting for the next prompt.
   - EVERY REAL IMAGE CHANGE IS IMMEDIATELY FOLLOWED BY A BAR PAINT.
     After each draw_image that changes the picture (draws and id-0
     clears alike; the dedup means no-change turns send nothing), the
     status line is repainted before any text flows. So the bar always
     seats itself AFTER the band has moved, and lands in the right spot
     whichever presentation you chose. A band-keeping interpreter sees
     one redundant repaint per scene change and nothing else.

     That paint is a WHOLE one: the row is reserved again and every cell
     of it is written, room name included, because an interpreter that
     released the band's rows may have handed the bar's row away with
     them. Ordinary turns are not whole. When nothing on the left has
     changed, the bar rewrites only its numbers, since they are the only
     part that moves, and a full row of writes per turn is real work on a
     memory-mapped screen. Both shapes are the same bar; do not read a
     partial paint as the story forgetting the room name.

     The numbers on the post-band paint belong to the turn IN PROGRESS,
     not the one that is ending: the picture is drawn while the command is
     being carried out, and the move counter advances after it. So a scene
     change shows the new room with the previous move count for the length
     of one room description, and the paint at the prompt carries the
     finished count. That is the intended stream, not a defect.

   A boot therefore always reads: clear (id 0) | bar | [erase | bar,
   if the game recolors] | first picture | bar | opening text | bar at
   the first prompt. A room transition always reads: picture | bar |
   room text. Both shipped demos are pinned to this stream in the test
   suite, so it cannot drift.

4. DEGRADATION. A text-only interpreter needs to do nothing at all: the
   bit stays clear, the opcode is never reached, and even if it somehow
   were, the Standard says to skip it. The same story file plays
   identically on a picture build and a text build, pictures aside.

5. Z-MACHINE COLOURS. The band's palette belongs to the ART and is never
   modified by the interpreter; a game's set_colour requests concern the
   TEXT AREA only, and each chapter says how its machine honors them
   (a reserved system range on DOS, a per-frame palette split on the
   Amiga, a declared-or-approximated choice on the ST). The general rule:
   pictures must never change what a game's color requests mean, and
   color requests must never repaint a picture.

## The modern desktop and the web (the Blorb path)

If you are writing a modern interpreter, Part A and this section are all
you need. Everything from Part B onwards, the `.arc` container and the
codecs and the per-machine chapters, is the retro machines' business, and
you can skip it entirely. On the desktop there is nothing to convert: the
pictures are the author's own files, exactly as they were painted or
photographed.

THE PACK. The pictures travel as a Blorb: each picture is a `Pict`
resource (picture 8 is Pict 8, a `PNG ` chunk holding the master bytes
verbatim). `mygame.blorb` accompanies a separate story file;
`mygame.zblorb` embeds the story itself as Exec 0 (a `ZCOD` chunk), the
single-file shape the Gargoyle family opens directly. arcimg writes
both (`pack`, `pack --zblorb STORY`).

PNG AND JPEG. Both are picture formats of the Blorb standard, and a pack may
hold either: a `PNG ` chunk or a `JPEG` chunk. Every modern interpreter must
read PNG. It should read JPEG as well, since photographs come that way. One
that cannot treats a JPEG like any picture it cannot read: it ignores the
draw, and the game plays on. JPEG is for modern systems only. The retro
machines are converted from PNG masters, so a game that wants its pictures
there paints them as PNG.

If you already read Blorb, there is nothing new to learn: the resource
number is the arc_image id, and the mode still comes from the opcode.
(An earlier `.arcres` zip pack existed briefly and was retired; if you ever meet one in the wild, it is a plain zip of
`<id>.png` files, and repacking it is one arcimg command.)

A loose directory of numbered pictures beside the story also works, but that
is for debugging while writing a game; released games ship the Blorb.
Actaea looks for the pack first and falls back to the story's own
directory.

THE WEB. Proteus, the Arcturus web interpreter (proteus/ in this
repository), plays the same pictures in the browser: the `proteus`
tool embeds a zblorb (or a story plus its pictures Blorb) into one
self-contained HTML page, band and all. Nothing in this chapter
changes for it; it consumes exactly the contract above.

One note on picture size. In modes 9 and 12 the masters do not have to be
320 wide. Any
size works as long as it keeps the band's aspect (40:9 for mode 9, 10:3
for mode 12), and you scale it to your band. 320 is simply the
resolution the retro conversions are derived from, not a limit. In mode 0
a picture may have any size and any shape (Part A, point 2a).

THE DECLARATION CHUNK. arcimg adds one to every Blorb it writes. It says
that this Blorb holds pictures for arc_image, and gives the version of the
extension they were made for and the band geometry: 9 lines (320x72
pixels) or 12 lines (320x96 pixels).

    'ARCI'  length 2
    +0  1  extension version (currently 1)
    +1  1  band mode: 9, 12, or 0 = no band height declared

A 0 here does not by itself mean that the game draws in mode 0. It is also
what a pack holds when its maker did not declare a band. The operand of the
draw decides.

A Blorb without this chunk holds no arc_image pictures, so treat it as
the ordinary Blorb it is and play it the way you always have: no band,
and leave the capability bit alone.

Two things the chunk does not change. It is a rule about Blorbs only, so
a plain `.z5` or `.z8` sitting beside an images directory
involves no Blorb at all and needs nothing extra; Part A on its own is
still the whole runtime contract. And it never overrides the opcode: the
mode operand on each `draw_image` call remains the authority, so a
declared 0, or a game that changes mode along the way, still renders
correctly. Think of the chunk as advance notice, not as an instruction.

RENDERING. Present the picture however suits your interpreter (Part A,
point 3: on a modern terp the fixed band is a default, not a mandate).
Actaea pins it as a band above the text; another interpreter scrolls it
inline with the transcript, storybook-style, and that is equally
conformant. What to keep: the mode's aspect (mode x 8 rows over the
width, scaled freely but not distorted), the picture tied to the moment
it was drawn, and id 0 clearing it. Pixel art scales crispest on integer
factors, so a nearest-neighbour or integer zoom keeps it sharp; a
smooth scale is your call. draw_image with an id you cannot resolve:
ignore silently and play on.

REFERENCE IMPLEMENTATION. Actaea's window front-end is the working
desktop loader this section was written from: `actaea/vm.py` (the opcode
and the capability bit), `actaea/screen.py` (the band in the screen
model), `actaea/gui/` (the rendering). The whole path is a few dozen
lines; the protocol was designed so that it stays that way.

## Part B: the .arc file format, version 1

One file per image id per target. Everything is BIG-ENDIAN. All offsets in
bytes.

HEADER, 16 bytes:

    +0   4  magic "ARCI" (0x41 0x52 0x43 0x49)
    +4   1  container version, 1
    +5   1  target id (part C: each chapter names its own)
    +6   1  mode, 9 or 12
    +7   1  section count
    +8   2  native width in pixels
    +10  2  native height in pixels (mode x 8)
    +12  2  image id (matches the filename; a cheap sanity check)
    +14  1  codec: 0 = RLE, 1 = ZX0, 2 = LZSA2 (fixed per target, part C)
    +15  1  provenance: 0 converted, 1 hand-authored. Loaders IGNORE it
            (it protects an author's native edits from reconversion)

SECTION TABLE, section-count entries of 6 bytes, at offset 16:

    +0   1  section type
    +1   1  flags (0 unless the target chapter defines bits)
    +2   2  uncompressed length
    +4   2  compressed length (includes the end sentinel)

The compressed section streams follow the table immediately, in table
order, each packed with the file's codec. A loader locates section N's
stream by summing the compressed lengths before it.

Section types: 1 bitmap, 2 screen matrix, 3 color matrix, 4 attributes,
5 palette, 6 line table, 7 registers. Which sections a target carries, and
their exact meaning, is per target (part C); two rules hold everywhere:

- Section payloads are in the machine's NATIVE memory order. The loader
  never reorders, shuffles, or converts anything; it unpacks bytes to where
  they live.
- Palette payloads are in the machine's NATIVE hardware encoding and are
  written to the hardware verbatim.

THE CODEC (header byte 14): 0 = RLE, 1 = ZX0, 2 = LZSA2. Each machine's
chapter names exactly one codec, so a real interpreter only ever carries
one decoder. Reading the codec byte and refusing anything else is
perfectly good behaviour. (Codec 3 does not exist: it was reserved
briefly and dropped before any file used it, because what it was for, a
bounded lookback window, became a guarantee on codec 1 instead.) Which
machine gets which, and why:

- ZX0 (Einar Saukas) for the 8-bit cell targets (C64, Spectrum +3, CPC,
  and the rest of the small-machine family). Best ratio of the field,
  and the smallest decompressors in the business: the canonical Z80
  decoder is about 70 bytes, the 6502 port about 130. These pictures
  share a floppy with the story; every byte counts.
- LZSA2 (Emmanuel Marty) for the 16-bit big-disk targets (Amiga, ST,
  DOS; later MSX2, Next, MEGA65). About 5% larger than ZX0 on the
  corpus, but it packs two orders of magnitude faster (the author's
  regeneration loop) and decompresses faster on 68000/8086. Those disks
  have room; a z5 story caps at 256K either way.

ZX0 IN ONE PARAGRAPH (the full executable specification is
zx0_decompress in arcimg, a verbatim port of the reference dzx0): the
stream interleaves single indicator bits, interlaced Elias gamma values,
and plain bytes. Three block kinds: LITERALS (gamma length, then that
many bytes), REPEAT (gamma length, copy from the last offset), and NEW
OFFSET (gamma-inverted MSB where 256 marks the end of the stream, an LSB
byte, then gamma length-minus-one whose FIRST bit rides bit 0 of that
LSB byte: the backtrack trick every decoder must honor). After literals
the next bit chooses repeat (0) or new offset (1); after any copy it
chooses literals (0) or new offset (1). offset = MSB*128 - (LSB >> 1);
decompression is a plain byte loop that reads back into its own output.

THE WINDOW GUARANTEE, the number every retro loader depends on. arcimg
packs every codec-1 stream so that no match offset ever exceeds 2048
bytes. You can rely on that absolutely: it is part of the format, not a
tendency. It costs nothing in practice, since the packed sizes come out
byte-identical to an unbounded window on C64, CPC, and Spectrum alike,
and in return your decoder never has to reach further back than 2048
bytes of what it has already written. That single promise is what makes
the second memory model below possible. Two models satisfy the format,
and each machine's chapter says which one it uses:

- STAGING (the plentiful-RAM model, the 16-bit chapters and any 8-bit
  machine with room to spare). Decompress a whole section into a
  contiguous buffer with a published dzx0, then blit the buffer to the
  screen. Fastest (block moves), simplest, and it wants source + a full
  band resident at once.
- RING (the tight-RAM and write-only-video model, the 8-bit cell
  chapters). Keep a single 2048-byte ring in main RAM holding the last
  2048 output bytes; decode one byte at a time, writing each to the ring
  AND straight out to the screen, and serve every back-reference from
  the ring. The window guarantee is what makes this sufficient: 2048
  bytes of history is all a codec-1 stream can ask for. The compressed
  source is read strictly forward, so it may itself be streamed from
  disk in sector bites. This is the model for a machine that cannot
  afford a staging band beside a running Z-machine (a 64K profile), and
  the ONLY model for a machine whose video memory cannot be read back at
  all (a port-addressed graphics board, a serial VDP): the per-byte
  screen write is the one platform-specific step. Cost is per-byte emits
  instead of block moves, paid once per room entry.

Both models decode the identical bitstream; a ring loader and a staging
loader reading the same .arc file produce the same pixels. The published
Z80 and 6502 dzx0 routines implement the staging model as written. The
ring model's Z80 reference is
[arc_image/probes/dzx0r_z80.asm](../arc_image/probes/dzx0r_z80.asm):
about 100 bytes, built as the smallest possible delta on the standard
dzx0 (only the two LDIR copy paths are re-plumbed; the Elias gamma
reader, the negative-offset bookkeeping, and the end-marker detection
are carried verbatim), with a single platform-supplied `emit` routine as
the only port point. It is executed instruction-by-instruction against
the corpus in the test suite (tests/test_dzx0r.py), so a port starts
from decoder logic that is already proven; the CPC chapter (C.6) is the
reference ring loader built on it. The 6502 ring reference lands with
the C64 probe rebuild.

THE RLE SCHEME (codec 0; control byte c):

    c = 0x00..0x7F   literal: copy the next c+1 bytes to the output
    c = 0x81..0xFF   run: repeat the next byte 257-c times (2..128)
    c = 0x80         end of section

The uncompressed length in the table is authoritative; the 0x80 sentinel
lets a streaming loader run without a counter. RLE reference decoders,
both about a dozen instructions:

x86 (16-bit, ds:si = stream, es:di = destination; from the R2 DOS probe,
kept as the codec-0 reference):

    unrle:  lodsb
            cmp  al, 80h
            je   .end
            jb   .lit
            mov  cl, al
            not  cl            ; 255 - c
            add  cl, 2         ; 257 - c
            xor  ch, ch
            lodsb
            rep  stosb
            jmp  unrle
    .lit:   mov  cl, al
            xor  ch, ch
            inc  cx
            rep  movsb
            jmp  unrle
    .end:   ret

68000 (a0 = stream, a1 = destination; from the R2 ST probe, kept as the
codec-0 reference). Mind the dbra
trap: it leaves $FFFF in the counter word, so clear the register EVERY
iteration before the byte load:

    unrle:
    .next:  moveq   #0,d0
            move.b  (a0)+,d0
            cmp.b   #$80,d0
            beq     .end
            blo     .lit
            neg.b   d0
            addq.b  #1,d0          ; 257 - c
            move.b  (a0)+,d1
            subq.w  #1,d0
    .run:   move.b  d1,(a1)+
            dbra    d0,.run
            bra     .next
    .lit:                          ; c+1 literals
    .cl:    move.b  (a0)+,(a1)+
            dbra    d0,.cl
            bra     .next
    .end:   rts

LZSA2 IN ONE PARAGRAPH (the full executable specification is
lzsa2_decompress in arcimg, ported from BlockFormat_LZSA2.md and
verified byte-identical against the reference tool over the corpus;
sections are RAW blocks, no stream header): a block is consecutive
commands, each a token byte XYZ|LL|MMM plus optional extensions. LL
(bits 4-3) literals follow the token: 0-2 direct, 3 means read a nibble
(0-14 adds to 3; 15 means read a byte: 0-237 adds to 18, 239 means a
little-endian 16-bit absolute count follows). Then the match offset by
XYZ (bits 7-5), stored NEGATIVE, unexpressed high bits set to 1: 00Z a
nibble is offset bits 1-4 and NOT Z is bit 0; 01Z a byte is bits 0-7
and NOT Z is bit 8; 10Z a nibble is bits 9-12, NOT Z is bit 8, a byte
is bits 0-7, then subtract 512; 110 two bytes big-to-little are a full
16-bit offset; 111 reuses the previous offset. Then the match length:
MMM+2 direct for 0-6, else read a nibble (0-14 adds to 9; 15 means read
a byte: 24 plus it, 233 means 16-bit absolute follows, and 232 is END
OF DATA). Nibbles come from a one-byte buffer, high half first. The EOD
test is the documented tri-state: add 24 to the byte and branch on
overflow. Reference assembly decompressors for Z80, 6502, and 8088 ship
in the lzsa repository under a permissive license; the probes carry
adapted 8086 and 68000 versions as they convert to the codec.

6502 and Z80 RLE decoders land with their waves' chapters if a target
chooses codec 0; for ZX0 use the published decompressors (the official
Z80 versions ship with ZX0 itself) or the ring variants in the probe
directories (`dzx0r_z80.asm`, `dzx0r_6502.asm`).

## The retro screen: the fixed band, the stamp, and the gap

Part A's ops are the whole protocol on a modern machine, where the band
is its own surface and rows are free. On a memory-mapped retro screen
the same ops need an orchestration model, and the model is the
FIXED-BAND PROFILE: the screen never changes shape. On these machines
performance and simple elegance carry equal weight with everything
else, and a standing screen buys both; the hard defects of a
memory-mapped screen live in its moving parts, not its standing
parts. The profile and the stamp are REQUIRED; the rest names the quality
path and the allowed freedom.

THE FIXED BAND (required; the profile). The band is reserved from boot
and never comes down. The interpreter knows the game's mode before it
executes an instruction (the ARCI chunk in the Blorb names it, and a
disk builder bakes it into the build), reserves the band at that
height, and shows it BLACK until the game's first draw. The text
window lives below the band from the first byte of output: the intro
scrolls and pages there, [MORE] at genuine window-full of THAT window,
and if the intro has not yet reached the first pictured room, the band
simply stays black above it. The interpreter never draws of its own
accord; the picture arrives when the game reaches the location that
carries it, which for the usual opening is moments after boot. There
is no full-screen phase, no re-base, and no division of a live page:
part A's first-draw machinery belongs to the windowed profile and does
not exist here. A game that ships no pictures at all deserves the
text-only interpreter build instead, and the disk builder knows the
difference at build time, so the fixed band never enters.

THE STAMP (required). A picture draw STAMPS the new picture into the
standing band, and that is the whole event. Text never occupies the
band's rows, so a stamp cannot cover a line of text, read or unread.
The op stream still orders the draw before the text of the room that
wants it, so the picture is already up when the prose arrives.

THE BEAT, satisfied by construction. The invariant behind both
profiles is the beat rule: the beat is everything printed since the
last player input (the echoed command, travel prose from handlers, a
cutscene, and then the room text that follows the draw), and it must
stay readable, never covered by a picture. The windowed profile
enforces this actively: after any band change the view must still
show the beat, and a scrollback satisfies retention but is never a
licence to leave the player staring at the wrong part of the story.
The fixed band satisfies the rule by construction: no draw ever
touches a text row, so there is nothing to enforce and no enforcement
code to get wrong.

THE STATUS LINE AT BOOT (by design). The bar first paints with the
first prompt: no prompt on screen, no status line. A [MORE] pause
before the first prompt therefore shows the band and the text with no
bar, and that is correct, not a missing paint. From the first prompt
on, the bar repaints every turn and re-seats after every band change,
before the room text flows.

THE CLEAR (fixed by the profile). draw_image with id 0 blanks the band
to the background and the band KEEPS its rows; it never rejoins the
scroll. Part A's keep-or-release discretion belongs to the windowed
profile alone. An author who dislikes a blank strip across a
pictureless stretch of the game ships a placeholder picture for those
rooms; that is an authoring convention with classic precedent (Arthur
and the DAAD games did exactly this), not interpreter code. (A clear
that arrives before any picture was drawn blanks an already black
band: nothing happens, and nothing needs to.)

THE GAP (allowed; document yours). A machine may be unable to seat the
status line flush under the band. The CPC is the proven case: the CRTC
cannot split the screen at exactly that raster line without visible
artifacts, and the cure is one blank buffer line between band and bar.
DAAD's own CPC interpreter does exactly this, so the gap line has
classic-era precedent. Such a
filler line is fully conformant: take it, report the honest remaining
text rows in the screen-size header (the library reads and adapts),
and record the reason in your port's notes so the next machine's
implementer recognizes the constraint as hardware, not taste.

## Part C: the targets

Each chapter covers one machine: its target id and tag, the video setup,
the sections and how they are laid out in that machine's memory, the
loader recipe, and the asset naming. A machine gets a chapter once its
reference loader works; the others are still on the roadmap.

Read each chapter next to its probe. The probe directory is part of the
package, not an appendix: it holds the working loader the chapter was
written from, with its test assets, its built binary, and its build
script. Where the prose and the probe could ever disagree, believe the
probe, since that one is machine-checked.

### C.1 DOS (target id 3, tag DOS, files `<id>.DOS`)

Probe: [arc_image/probes/dos/](../arc_image/probes/dos/), source
`probe.asm` (the LZSA2 decompressor carried verbatim), the embedded test
assets 9.DOS and 12.DOS, and the built PROBE.COM. Build:
`nasm -f bin probe.asm -o PROBE.COM`.

VIDEO. VGA/MCGA mode 13h, 320x200, 256 colors, chunky (one byte per pixel,
linear at A000:0000). This is the ONLY DOS target: no EGA or CGA variants
exist or are planned (Infocom's own precedent: of their CGA/EGA/MCGA
picture sets, only MCGA is worth honoring). The interpreter draws its own
text in graphics mode below the band; an 8x8 font gives 40x25 cells, rows
9..24 (mode 9) or 12..24 (mode 12) for text.

PIXEL SHAPE. The art is square-pixel. Present it unscaled or
integer-scaled, WITHOUT CRT aspect correction: mode 13h pixels on a period
monitor are ~1.2x tall, and correcting for that (e.g. an emulator's
aspect=true) vertically stretches the art. Square presentation is the
contract (found the hard way: the probe's sun was an egg under DOSBox-X
aspect correction).

SECTIONS, in file order:

- bitmap (type 1): width x height bytes, row-major from the band's top-left.
  Decode straight to A000:0000; the band starts at screen row 0, so no
  offset math exists at all.
- palette (type 5): 768 bytes, 256 entries x 3 bytes R,G,B, each already a
  6-bit DAC value (0..63). Write verbatim: OUT 3C8h, 0 then 768 OUTs to
  3C9h. Never rescale. Palette entries 0..15 are a standard text palette
  (the interpreter may use them for its text colors); the art occupies 16
  upward.

Z-COLOURS: entries 0..15 are the standard PC palette and carry every
Z-machine color; the interpreter's text uses them and never touches the
art's 16..255. Nothing to align, nothing to approximate.

LOADER RECIPE (the probe's shape): verify the magic; walk the section table
twice, palette pass first (so the picture never flashes in wrong colors),
bitmap pass second; each pass decodes its section to its destination.
The chapter's codec is LZSA2 (part B); do not write the decompressor
yourself: Emmanuel Marty's space-efficient 8088 routine from the lzsa
distribution (zlib license) is carried verbatim in the probe source and
drops in as published, with the probe's own calling convention (ds:si =
raw block, es:di = destination; trashes ax/bx/cx/dx/bp). Everything
around it stays under 120 instructions. Clear the band region before
drawing a new image only if the new image is narrower than the old (they
never are; a mode change between draws is the one case, and re-entering
mode 13h clears the screen anyway).

ASSETS. `<id>.DOS` beside the story file (8.3-safe by construction: the id
is decimal, at most five digits). The standard test pair: 9.DOS (mode 9),
12.DOS (mode 12).

MEMORY. Both the bitmap and the palette decode into VRAM and ports; the
loader needs no buffer beyond the 768-byte palette staging (and even that
can stream). Conventional-memory cost: effectively zero.

### C.2 Atari ST (target id 2, tag AST, files `<id>.AST`)

Probe: [arc_image/probes/ast/](../arc_image/probes/ast/), source
`probe.s` with the embedded test assets 9.AST and 12.AST. Build:
`vasmm68k_mot -Ftos -o PROBE.PRG probe.s`.

CODEC. LZSA2 (part B). The decompressor is the shared 68000 routine
[arc_image/probes/lzsa2_68k.s](../arc_image/probes/lzsa2_68k.s), written
from the part B spec (the lzsa distribution has no 68000 routine) and
proven byte-exact under vamos on real sections from both packers before
it reached an emulator; reuse it rather than writing your own. Register
convention: a0 = raw block, a1 = destination, trashes d0-d5/a2, register
only (no absolute addresses, so it rides position-independent code
unchanged). Its one constraint: match offsets apply as sign-extended
16-bit adds, correct because no .arc section exceeds 32K uncompressed.

Two 68000 lessons the probe paid for, so an implementer does not: an .arc
file can be ODD-length, so anything embedding or loading one to memory
must align it (an even boundary) before touching the header with word or
long reads, or the 68000 answers with an address error; and the
decoder's counter register must be cleared EVERY iteration (dbra leaves
$FFFF in the counter word; part B's listing has it right).

VIDEO. ST low resolution, 320x200, 16 colors from 512 (STF; 4096 on the
STE), 4 bitplanes, the fixed hardware interleave: per 16-pixel group, 4
consecutive words hold planes 0..3; 160 bytes per row; the screen is one
32000-byte block at Physbase(). Text below the band with the 8x8 system
font: 40x25 cells, rows 9..24 or 12..24.

SECTIONS, in file order:

- bitmap (type 1): height x 160 bytes, the native word-interleaved rows,
  top-left first. Decode straight to Physbase(); the band is the top of the
  screen, offset zero.
- palette (type 5): 16 words, STF hardware format (0x0RGB, 3 bits per gun).
  Hand the whole block to Setpalette() (XBIOS 6) or write to 0xFF8240
  verbatim. An STE build may also honor a second palette section with
  flags bit 0 set (4-bit guns, STE-shuffled); none is emitted today.

THE TEXT COLORS. The palette is luminance-sorted by the converter: entry 0
is the art's darkest color and entry 15 its lightest, and the converter
guarantees entry 15 is readable ink (it trades one art slot for white only
when the art has no light color). The interpreter prints its text in
ink 15 on paper 0 and never needs palette entries of its own.

Z-COLOURS: the STF has one palette per frame and no reliable raster split,
so while a picture is displayed an interpreter chooses one of two
conformant answers: declare colors unavailable (Flags 1 bit 0 is the
interpreter's own declaration; text runs ink 15 on paper 0), or honor
set_colour approximately by mapping each requested color to its nearest
art-palette entry. Either way the art palette itself is never modified.

LOADER RECIPE: verify magic; walk the table; palette section to
Setpalette, bitmap section decoded to Physbase(). The probe is ~90
lines of 68k including the TOS scaffolding.

ASSETS. `<id>.AST` beside the story (GEMDOS 8.3-safe). Test pair: 9.AST,
12.AST.

### C.3 Amiga (target id 1, tag AMI, files `<id>.AMI`)

Probe: [arc_image/probes/ami/](../arc_image/probes/ami/), sources
`boot.s` and `payload.s` with the embedded test assets. Build:
`python3 build_adf.py` assembles both with vasm and lays the bootable
ADF; no filesystem, no Workbench: a bootblock trackload.

CODEC. LZSA2 (part B), decoded by the same shared 68000 routine as the
ST, [arc_image/probes/lzsa2_68k.s](../arc_image/probes/lzsa2_68k.s):
register-only, so the bootblock's position-independent world needs no
relocation for it; see C.2 for the convention and the 32K offset
constraint. The facts:

- bitmap (type 1): 5 bitplanes, row-interleaved ILBM-style (row of plane
  0, row of plane 1, ..., 40 bytes each; 200 bytes per pixel row in
  total). Display with 5 bitplane pointers offset 40 bytes apart and a
  modulo of 160 on each, and the interleave displays in place: no
  de-interleaving, no copying.
- palette (type 5): 32 words of $0RGB (OCS 4-bit guns), COLOR00..COLOR31
  verbatim.
- The band is the top of the display; text below is the interpreter's
  business.
- Z-COLOURS AND THE SPLIT: the copper list that ends the band (the same
  wait the probe uses to switch the planes off) is where the interpreter
  reloads the color registers for its text area, EVERY frame: the art
  keeps all 32 entries above the line, and below it the interpreter
  aligns the Z-machine colors onto registers it owns outright. The
  probe's one-frame lesson applies to the restore direction too: whatever
  the bottom of the frame changes, the top of the list must set back.
- As a courtesy to implementations that do not split, the converter
  luminance-sorts the palette: entry 0 is the art's darkest (a stable
  dark paper) and entry 31 a guaranteed-readable light ink.

### C.4 Commodore 64 (target id 4, tag C64, files `<id>.C64`)

Probe: [arc_image/probes/c64/](../arc_image/probes/c64/), source
`probe.asm` with the ring decoder `dzx0r_6502.asm` beside it and the
embedded test assets 9.C64 and 12.C64. Build (ACME):
`acme -f cbm -o probe.prg probe.asm`.

VIDEO. Multicolor bitmap mode: $D011 = $3B, $D016 = $D8, $D018 = $18
(VIC bank 0, matrix at $0400, bitmap at $2000). 160x200 wide pixels,
2:1; the band is the top 9 or 12 cell rows. Per 4x8 cell: three free
colors (matrix high nibble = pixel code 1, low nibble = code 2, color
RAM = code 3) plus one global background (code 0, $D021).

CODEC. ZX0 (part B) under the 2048 window guarantee, decoded by the
RING model: `dzx0r_6502.asm`, a clean transcription of the reference
state machine (about 230 bytes, machine-verified), with a 2K-aligned
ring as its only working memory and a single JMP vector as the emit.
Every C64 section is contiguous in native order, so the one emit the
machine needs is a linear store-and-advance. Entry: X = source lo, A =
source hi; it owns zero page $08-$12. Each stream ends at its own end
marker, so the loader never counts output bytes. (A RAM-rich setup may
still stage with the bitfire routine, `dzx0_6502.asm`, kept beside it;
the stream is identical.)

THE LAYOUT RULE the ring build must honor: the bitmap section DECODES
INTO $2000-$3FFF, so nothing the loader still needs may sit there. The
probe parks its embedded images at $4000, above the canvas; the first
ring build placed them across $2000 and watched the bitmap decode
overwrite its own yet-undecoded color stream. An interpreter loading
sections from disk has no such hazard (the compressed data arrives in
buffers it controls), but any embedded-asset arrangement does.

SECTIONS, in file order, every payload already in native memory order:

- bitmap (type 1): cell-ordered rows for $2000 (2880 bytes in mode 9,
  3840 in mode 12). Decode straight to $2000.
- screen (type 2): the video matrix cell colors for $0400 (360 / 480).
- color (type 3): the color RAM nibbles for $D800 (360 / 480).
- registers (type 7): one byte, the shared background; write to $D021.

Z-COLOURS. The fixed 16 carry every Z-machine color; the interpreter's
text lives in the cells BELOW the band (its own matrix and color RAM
rows), so text colors and art never share a register except $D021, the
global background. The screen model is the interpreter's choice of two
classic constructions: a raster split at the band boundary (bitmap mode
above, cheap text mode below; the VIC's stable raster interrupt makes
this easier than the CPC's rupture) or a full-screen bitmap with the
font rendered into it. Either honors this chapter unchanged. An interpreter that lets the player recolor the
background must accept that the band's code-0 pixels recolor with it
(the same global-register nature the Amiga chapter documents for
COLOR00); keeping the story's background equal to the art's register is
the simple answer.

LOADER RECIPE (the probe's shape): clear the canvas (bitmap, matrix,
color RAM) so the sub-band area sits flat; verify the magic; walk the
section table once, dispatching each type to its native destination and
advancing the data cursor by the table's compressed lengths. Under 120
instructions around the decoder. The probe waits on KERNAL GETIN
between the two images; a real interpreter draws its text below the
band instead.

ASSETS. `<id>.C64` beside the story. The standard test pair: 9.C64
(mode 9), 12.C64 (mode 12), the mode-9 file being the TOP SLICE of
the mode-12 conversion (arcimg slice9; the C.9 doctrine): registers
and every shared row byte-identical between the two.

MEMORY. The 2K ring: the entire decode working set (this machine never
staged, but the R3 build used a decoder that reads back its own output,
which the ring retires). Bitmap and matrix emit into the VIC bank,
color RAM into $D800, one byte for the register section. Zero page:
$08-$12 for the decoder, $02-$07 and $13/$14 for the walk and emit.
The compressed source is read strictly forward, so it may be streamed
from disk in sector bites rather than held whole.

### C.5 ZX Spectrum +3 (target id 9, tag ZX3, files `<id>.ZX3`)

Probe: [arc_image/probes/zx3/](../arc_image/probes/zx3/), source
`probe.asm` with the ring decoder
[arc_image/probes/dzx0r_z80.asm](../arc_image/probes/dzx0r_z80.asm) and
the embedded test assets. Build: `sjasmplus probe.asm` (emits both
probe.sna, the 128K snapshot, and probe.bin, the raw image).

VIDEO. The ULA screen, identical on every model from the 48K to the +3:
bitmap at $4000 in the interleaved thirds, the attribute file at $5800.
The band is the top 72 or 96 pixel rows (9 or 12 attribute rows); below
it everything stays paper black, the interpreter's text area.

CODEC. ZX0 (part B) under the 2048 window guarantee, decoded by the
RING model: dzx0r_z80.asm with a 2K ring, no staging buffer, each byte
emitted straight to the ULA screen. Reuse the decoder; do not write
your own. (A RAM-rich setup may still stage with the classic dzx0; the
stream is identical.)

SECTIONS, in file order:

- bitmap (type 1): the band's 32-byte pixel rows in ASCENDING ULA
  ADDRESS order (third, line-in-char, char-row). That order is linear
  runs with hops, which is exactly what the ring loader's screen emit
  implements: within one line-in-char the destination walks rmax*32
  contiguous bytes (rmax = this third's char-row bound, height/8 capped
  at 8), then hops one $100 page to the next line, and after 8 lines
  hops to the next $800 third. A write, a countdown, and a hop (the
  probe's emit_scr plus thirdinit; take them). A PARTIAL third (the
  band's tail) spans only rows/8 char-rows: bound the run per third
  from the header's height, never assume 8.
- attributes (type 4): one byte per cell, row-major, contiguous: decode
  STRAIGHT to $5800 through the plain buffer emit. Mind the number:
  type 4 is SEC_ATTR; type 2 is the C64's color matrix, and the probe's
  first build checked 2 and painted a perfect picture in black on
  black.

Z-COLOURS. The fixed 15 carry every Z-machine color. The interpreter's
text lives in the attribute rows below the band; the art's attributes
are never shared with text, so nothing needs aligning.

ONE MORE PITFALL (beyond the type-4 one above): a bare-metal loader
must claim its own stack before it touches the screen. An inherited SP
may sit inside the display file, and clearing the screen then wipes
the return addresses.

ASSETS. `<id>.ZX3` beside the story. The standard test pair: 9.ZX3
(mode 9) and 12.ZX3 (mode 12), hand-authored art brought in through
the scr/unscr loop (header byte 15 stamped); beside them art14.ZX3,
bw8.ZX3, and bw14.ZX3 cover the hand-authored and the automated form
of two scenes.

MEMORY. The 2K ring: the entire decode working set (the R3 staging
buffer of 3072 bytes is retired); attributes decode straight to the
attribute file. The compressed section is read strictly forward, so it
may be streamed from disc in sector bites rather than held whole.

### C.6 Amstrad CPC (target id 6, tag CPC, files `<id>.CPC`)

Probe: [arc_image/probes/cpc/](../arc_image/probes/cpc/), source
`probe.asm` with the ring decoder
[arc_image/probes/dzx0r_z80.asm](../arc_image/probes/dzx0r_z80.asm) and
`build_sna.py` (a hand-built v1 snapshot, pure Python). Build:
`sjasmplus probe.asm` then `python3 build_sna.py`.

VIDEO. Mode 0, 160x200 fat pixels, 16 pens from the 27-color cube. OWN
THE CRTC: program the standard 40x25 screen at $C000 yourself (R0-R13:
63, 40, 46, $8E, 38, 0, 25, 30, 0, 7, 0, 0, $30, 0); an injected or
firmware-scrolled machine has a nonzero display offset in R12/R13 and
the picture wraps and shifts. Clear the full 16K before the first draw:
whatever was on screen shows through the sub-band area otherwise.

CODEC. ZX0 (part B) under the 2048 window guarantee, decoded by the RING
model: this chapter is the reference ring loader. The
decoder is dzx0r_z80.asm, about 100 bytes, and its whole working memory
is one 2K-aligned ring; each decoded byte goes to the ring and out
through an `emit` the probe points at the screen writer or a buffer
writer per section. No staging band exists. This is the 64K posture the
CPC 464 aim requires: an interpreter holds the Z-machine, the story, the
compressed section, and 2K, nothing more. (A 6128-class setup with RAM
to spare may still stage with the classic dzx0_z80.asm; the stream is
identical either way.)

SECTIONS, in file order:

- bitmap (type 1): Mode 0 bytes in SUB-BLOCK order. The screen's eight
  $800 blocks each hold every 8th raster line, and the band's rows land
  contiguously at each block's START: the ring loader's screen emit
  writes linearly into block 0 until height*10 bytes have landed, hops
  to the next block base ($C000 + s*$800), and repeats. A write, a
  counter, and a hop; no other math exists.
- palette (type 5): 16 ink indices IN THE 27-CUBE, r*9+g*3+b with gun
  levels 0..2. This is NOT the firmware's ink numbering: the cube is
  RGB-ordered, the firmware order is luminance-grouped, and a loader
  built with the familiar firmware table paints systematically wrong
  colors (this probe's second build did). The cube-indexed hardware
  table, verbatim:

      54 44 55 56 46 57 52 42 53   ; r=0: g=0,1,2 x b=0,1,2
      5C 58 5D 5E 40 5F 5A 59 5B   ; r=1
      4C 45 4D 4E 47 4F 4A 43 4B   ; r=2

  Program pens 0-15 through the gate array (pen select, then color with
  bit 6 set).
- registers (type 7): one byte, the border ink as a cube index.

Z-COLOURS. The 27-cube contains every Z-machine color at full
saturation (as cube indices: black 0, blue 2, green 6, cyan 8, red 18,
magenta 20, yellow 24, white 26). The art's sixteen pens are never
modified; the TEXT region is mode 1, four concurrent pens, reloaded per
frame by the split below, so the interpreter allocates text pens to the
Z-colors a game actually requests and degrades gracefully past four in
one frame (an IF page rarely wants more than paper, ink, and an
emphasis). This is Haumea's one real color-design point; nothing else
on the machine constrains it.

THE SPLIT SCREEN (the interpreter's screen model). Mode 0 and mode 1
fetch the SAME 80 bytes per scanline: the memory layout is identical,
only the gate array's pixel interpretation differs. So an interpreter
keeps ONE linear screen and switches mode at the band boundary with a
raster-timed gate-array write (the classic rupture, off the 300Hz
interrupt): band rows render mode 0 in 16 colors, the text below
renders mode 1 at 320 wide. The same interrupt may reload pens 0-3 for
the text region and restore the art's palette at frame top, giving text
its own paper and ink without touching the picture: below the band the
probe's pen 0 wears the image's first palette entry (grey for one test
image, purple for the other), and the region pen reload is how a real
interpreter makes that area its own. This is the CPC's equivalent of
the Amiga chapter's copper clause; DAAD's CPC games shipped exactly
this construction.

ASSETS. `<id>.CPC` beside the story. The standard test pair: 9.CPC
(mode 9), 12.CPC (mode 12).

MEMORY. The 2K ring plus 17 bytes of palette/register buffers: the
entire decode working set (the R3 probe's 7680-byte staging band is
retired). The compressed section is read strictly forward, so it may be
streamed from disc in sector bites rather than held whole. The keyboard
is read through the PPI/AY row scan (the probe's anykey is the
reference).

### C.7 TRS-80 Model 4 (target id 15, tag TRSM4, files `ARC<id>.TR4`)

The first target whose interpreter lives outside the family: Shawn
Sijnstra builds and maintains Canopus, the Model 4 engine. The TARGET
is first-class arc_image regardless: arcimg converts, packs, and
renders it like any other, this chapter is its blueprint, and the
test assets ship with the family.

Probe: [arc_image/probes/trsm4/](../arc_image/probes/trsm4/), source
`probe.asm` with the ring decoder
[arc_image/probes/dzx0r_z80.asm](../arc_image/probes/dzx0r_z80.asm)
carried unchanged (THIS is the machine the ring model was built for:
the board cannot be read back, so the ring is the only model) and
`build_cmd.py` (a /CMD load module, pure Python). Build: `sjasmplus
probe.asm` then `python3 build_cmd.py probe.bin probe.cmd 3000`; run:
`trs80gp -m4 -gt -vs probe.cmd` (Model 4, Tandy hi-res board, sharp
display). The full probe is executed end to end on a mini-Z80 with a
port model of the board (X/Y/data, X auto-inc on write, no Y wrap) and
a scripted keystroke: both images byte-exact in the modeled graphics
RAM, the area below the band clean. One hardware assumption is a
single equate (CTRL, the port $83 option byte), CALIBRATED against
trs80gp's Tandy board by VRAM readback: bit 7 selects the X axis for
the write clock (clear = the clock steps Y instead), bit 2 reverses X,
bit 3 reverses Y, bit 6 changes the addressing mode (avoid), bits 4-5
inert in this emulation; the probe ships $83. ON WRITE PACING: you do not need any. Real Tandy boards never drop a
write. They insert wait states on video memory access, one to four per
access and sometimes more, and with wait states disabled a conflict
shows up as white hash on screen rather than as a lost byte. If you see
a single byte go missing under trs80gp, that is an emulator bug (found
while building this probe and reported upstream), not something your
loader needs to work around.

VIDEO. The hi-res board: 640x240 1bpp on a 4:3 screen, so pixels are
half as wide as tall. The band is 640x72 (mode 9) or 640x96 (mode 12):
the 320-wide master doubles horizontally, which restores the aspect
AND doubles the dither grid; a monochrome target's whole quality
budget is its halftone, so the doubling is not an upscale but a
resolution purchase. Text is 80x24 in an 8x10 font; the band's 72/96
pixel rows sit above the text area (the 8-pixel row contract of part A
governs band SIZE; how the 10-pixel font rows flow below it is the
interpreter's screen model).

CODEC. ZX0 (part B) under the 2048 window guarantee, decoded by the
RING model; on this machine the ring is not an option but the ONLY
model, since the board's memory is port-addressed and cannot be read
back. dzx0r_z80.asm is the reference; the emit is a port write.

SECTIONS: one.

- bitmap (type 1): 80 bytes per row, top to bottom, bit 7 the LEFTMOST
  pixel (132 lights x....x..), 5760 bytes in mode 9, 7680 in mode 12.
  No palette, no attributes, no registers: monochrome is monochrome.

CONVERSION (the arcimg side, for the record): luminance, a
percentile-anchored contrast stretch (a mono image lives on its tonal
range), then ordered Bayer dither at the full 640 grid.

Z-COLOURS. None. A game's color requests degrade to nothing, per the
part A contract; the interpreter renders its text in the machine's one
ink.

ASSETS. `ARC<id>.TR4` beside the story: TRSDOS caps a suffix at three
characters and a filename must begin with a letter (Shawn Sijnstra's
report from the real machine), so this target's files break the
family's `<id>.<TAG>` convention BY DESIGN. The .arc header id stays
authoritative, so nothing but the name differs. The standard test
pair: ARC9.TR4, ARC12.TR4.

MEMORY. The 2K ring: the entire decode working set. The compressed
source is read strictly forward and may be streamed from disk in
sector bites.

### C.8 Atari 8-bit (target id 10, tag A8, files `<id>.A8`)

Probe: [arc_image/probes/a8/](../arc_image/probes/a8/), source
`probe.asm` with the shared ring decoder
`../c64/dzx0r_6502.asm` and the embedded test pair 9.A8 and 12.A8.
Build (ACME): `acme -f plain -o probe.xex probe.asm` (the XEX header
is part of the source, six bytes ahead of the load). Verified end to
end on Altirra (XL, PAL).

VIDEO. ANTIC mode E: 160 wide pixels, 2 bits each, one scan line per
row; the band is the top 72 or 96 rows. The display list is the whole
screen model: three blank-line groups (the third with its DLI bit
set), an LMS row pointing at the bitmap, then plain mode-E rows with
the LAST row of every 8-line segment flagged $8E, and a JVB. Pixel
codes read the four GTIA registers: %00 COLBK, %01 COLPF0, %10
COLPF1, %11 COLPF2. The line table gives every scan line its four
register bytes; the values repeat within each 8-line segment, so the
loader compacts them to one four-byte palette per segment and replays
the palettes with a DLI chain. A GTIA register byte is
(hue << 4) | luma with the luma bit 0 clear; the bytes in the file
are hardware truth and go to the registers unmodified. (The hue
CIRCLE runs opposite to most RGB models of it, mirrored about hue 5;
arcimg 1.25.0 encodes for the hardware, probe-proven, so an
interpreter needs no correction. An emulator-side RGB model is the
only place the mirror exists.)

THE DLI DISCIPLINE, every clause paid for on the metal:

- The pre-WSYNC path is a register save and ONE load: pha, load the
  staged background, sta WSYNC. Nothing else. A mode-E line leaves
  the CPU roughly every other cycle, and a 33-cycle prologue rode
  that starvation to the WSYNC deadline at cycle 105: fires 0-9
  squeaked in and the last fire tipped past it, painting its boundary
  one row late, stably. Ten cycles to the wait, always.
- The stores stream out AFTER the release, through the horizontal
  blank and the next line's DMA-free head: COLBK from the held
  register, then load/store pairs for the three playfields, done
  before the first visible pixel.
- The chain is SELF-LOCATING: after the stores, read VCOUNT and
  compute the segment just ended ((VCOUNT - 18) >> 2 on the PAL
  geometry with the band at the top); stage the NEXT segment's four
  bytes into zero page for the following fire. The top-blank fire
  (VCOUNT below the band) applies segment 0 and stages segment 1;
  the last boundary stages segment 0 for the next frame. No frame
  counter, no shared cursor, no race.
- The seed of the chain is written ONLY in the vertical blank. A
  mid-frame seed lands at a random beam position and displaces the
  chain for that whole display.
- The OS deferred vertical-blank stage is REPLACED (SETVBV, deferred
  vector to a minimal handler: pet ATRACT, XITBV). The stock stage-2
  copies its color shadows into the hardware registers late enough
  to land mid-display, which repaints segment 0's rows with shadow
  values: the flickering top band. Petting ATRACT (also in the key
  wait) keeps the OS attract cycling from ever touching the colors.

CODEC. ZX0 (part B) under the 2048 window guarantee, decoded by the
same ring model as the C64 chapter, ONE relocation deep: the
decoder's default zero-page cells $08-$12 are OS state here (DOSVEC,
POKMSK among them), so the probe assigns the cells into the floating
point scratch at $D4-$EA via the decoder's !ifdef seam before
inclusion. A loader that clobbers the interrupt mask while running a
DLI chain is lying to itself.

THE LAYOUT RULE. The bitmap decodes into its 4K home ($9000 in the
probe; any 4K-clean base) and is wiped before every draw; embedded
assets live BELOW it. And an assembler trap: acme's `>` binds tighter than `+`, so the wipe bound must be
written `#(>BMP) + $0f`; the unbracketed form wiped 64K of address
space through the POKEY registers, audibly.

SECTIONS, in file order, every payload already in native order:

- bitmap (type 1): linear rows, 40 bytes each, 4 pixels per byte,
  2880 bytes in mode 9, 3840 in mode 12. Decode straight to the
  bitmap base.
- line table (type 6): 4 GTIA bytes per scan line (288 / 384 bytes),
  repeating within each 8-line segment. Decode to a buffer, compact
  to the per-segment palette table (48 bytes), arm segment 0.

Z-COLOURS. The interpreter's text lives below the band in an ANTIC
text mode: the display list simply switches mode after the band's
rows, which is this machine's native gift; no raster split needs
building because the DL IS the split. The band's DLI chain never
fires below the band, so text colors own the registers there.

LOADER RECIPE (the probe's shape): wipe the bitmap and the palette
table; verify the magic; walk the section table once, dispatching
each type and advancing by the compressed lengths; compact the line
table; seed the chain in the vertical blank; enable the DLI. The
whole loader is small enough that the DLI discipline above is most
of the thinking.

ASSETS. `<id>.A8` beside the story. The standard test pair: 9.A8
(mode 9), 12.A8 (mode 12), both picture 8 of the corpus, the mode-9
file being the TOP SLICE of the mode-12 conversion (arcimg slice9;
the C.9 doctrine): line table and every shared row byte-identical.

MEMORY. The 2K ring (2K-aligned); the decoded line-table buffer (384
bytes) and the 48-byte segment table; zero page for the decoder and
the walk. The compressed source is read strictly forward and may be
streamed from disk in sector bites.

### C.9 Commodore Plus/4 (target id 5, tag P4, files `<id>.P4`)

Probe: [arc_image/probes/p4/](../arc_image/probes/p4/), source
`probe.asm` with the shared ring decoder `../c64/dzx0r_6502.asm` and
the embedded test pair 9.P4 and 12.P4 (plus pic12.P4, a second
picture on the third keypress). Build (ACME):
`acme -f cbm -o probe.prg probe.asm`; run: `xplus4 -autostart
probe.prg`. A calibration companion lives beside it, `palette.asm`,
the staircase that measured the palette: the TED facts below were
measured on the machine, not taken from documentation.

VIDEO. TED multicolor bitmap: $FF06 = $3B (bitmap, screen on, 25
rows), $FF07 = $18 (multicolor, 40 columns), bitmap base via $FF12
(bits 5-3; the probe uses $6000), attribute matrices via $FF14 (bits
7-3): the LUMINANCE matrix at base+$000, the COLOUR matrix at
base+$400. 160 wide pixels, 2 bits each; the band is the top 9 or 12
cell rows. Per 4x8 cell: two private colors plus two global
registers: pixel %00 reads $FF15, %11 reads $FF16.

THE ATTRIBUTE TRUTHS, all probe-proven on the emulator's metal, none
of them entirely in the folklore:

- HUES read straight: %01 takes its hue from the color matrix HIGH
  nibble, %10 from the LOW.
- LUMINANCE READS CROSSED: %01 takes its luminance from the
  luminance matrix LOW nibble, %10 from the HIGH. The .arc color
  section carries the bytes in hardware order already ((lumaB << 4)
  | lumaA), so a loader copies both matrices verbatim and must NOT
  "correct" anything.
- The global registers want (luma << 4) | hue; the .arc regs section
  carries (hue << 4) | luma (the family's native order), so the
  loader swaps nibbles on exactly those two bytes. The border
  register $FF19 follows the SAME convention, probe-verified with
  the display disabled (the whole screen becomes border: three
  planted values read army green, white, salmon, all decoding as
  (luma << 4) | hue on the measured table).
- Hue nibble 0 is BLACK AT EVERY LUMINANCE; the grey ladder is hue
  1. That is how 121 counts: 15 ladders of 8 plus black. A palette
  measured off the screen must remember that black on black is
  invisible: the first staircase anchored one column off and cost a
  corpus a morning.

CODEC. ZX0 (part B) under the 2048 window guarantee, the same ring
decoder as the C64 chapter with its default zero page ($08-$12): the
probe runs under SEI and never returns to BASIC, so the BASIC
workspace is free. The 2K-aligned ring sits at $0800 (cassette and
input buffers, likewise free).

THE LAYOUT RULE. Display memory lives ABOVE the program: a PRG
loading at $1001 with two embedded pictures ends past $2E00, and a
bitmap at the classic $2000 makes the loader's wipe eat its own
assets (the probe's first launch: black screen, then a green border
as the runaway decode strafed the TED registers; the A8 chapter's
POKEY lesson, transposed). The probe uses bitmap $6000, matrices
$5800/$5C00.

SECTIONS, in file order, every payload already in native order:

- bitmap (type 1): C64-family cell-ordered rows (per cell row, per
  cell, eight line bytes), 2880 bytes in mode 9, 3840 in mode 12.
- screen (type 2): per-cell hue pairs, (hueA << 4) | hueB, for the
  COLOUR matrix (360 / 480 bytes). Copy verbatim.
- color (type 3): per-cell luminance pairs IN HARDWARE ORDER,
  (lumaB << 4) | lumaA, for the LUMINANCE matrix. Copy verbatim.
- registers (type 7): two bytes, background then aux, each
  (hue << 4) | luma: nibble-swap each into $FF15 and $FF16.

Z-COLOURS. The interpreter's text lives below the band: either a
raster split into a TED text mode below the band's rows, or a
full-screen bitmap with the font rendered in. Text colors share
only the two global registers with the art; keeping the story
background equal to the art's background register is the simple
answer, as on the C64.

LOADER RECIPE (the probe's shape): wipe the bitmap and both
matrices, blacken the registers; verify the magic; walk the section
table once, dispatching each type to its native destination and
advancing by the compressed lengths; nibble-swap the two register
bytes last. The attribute truths above are the entire difficulty;
the loader itself is small.

ASSETS. `<id>.P4` beside the story. The standard test pair: 9.P4
(mode 9), 12.P4 (mode 12), both picture 8 of the corpus, and the
mode-9 file is the TOP SLICE of the mode-12 conversion (arcimg
slice9): registers identical, every shared row and attribute cell
byte-identical. This is doctrine: a mode 9 that is a different
version of the picture is a quality issue. The first
test pair was converted independently and elected the same globals
in opposite roles with brighter cell pairs; a probe verifying
against such a pair verifies nothing about consistency.

MEMORY. The 2K ring; zero page for the decoder and the walk; the
matrices and bitmap in their display homes. The compressed source is
read strictly forward and may be streamed from disk in sector bites.

### C.10 MSX1 (target id 7, tag MS1, files `<id>.MS1`)

Probe: [arc_image/probes/ms1/](../arc_image/probes/ms1/), source
`probe.asm` with the shared ring decoder
[arc_image/probes/dzx0r_z80.asm](../arc_image/probes/dzx0r_z80.asm)
carried unchanged, the embedded test pair 9.MS1 and 12.MS1, and
`mk_disk.py` (a bootable 720K Disk BASIC .dsk, pure Python:
AUTOEXEC.BAS fences BASIC with CLEAR and BLOADs the probe with `,R`).
Build: `sjasmplus probe.asm` then `python3 mk_disk.py`; run: openMSX
with the disk in drive A (any MSX1 with a drive).

VIDEO. TMS9918A Screen 2 (Graphics II), the three-thirds tile mode.
The probe's register file, written once: R0 = $02 (M3), R1 = $C0
(16K, display on, no interrupts), R2 = $06 (name table $1800), R3 =
$FF (color table $2000, full), R4 = $03 (pattern table $0000, full),
R5 = $36 and one byte 208 at $1B00 (sprites terminated), R6 = $07,
R7 = $01 (backdrop black). The band is 256x72 (mode 9) or 256x96
(mode 12) at the top of the screen: tile rows 0..8 or 0..11, 8 bytes
per 8x8 tile, 32 tiles per row. The name table is IMPLICIT: the
loader writes the identity (0..255, three times, one per third) once
at startup and never touches it again; the band's tiles fill the
pattern and color tables from the top, and clearing both tables to
zero beforehand keeps every row below the band on the black backdrop
(color 0 is transparent, and the backdrop shows through).

CODEC. ZX0 (part B) under the 2048 window guarantee, ring-decoded.
This is the friendliest emit of the whole family: BOTH sections
stream to the VDP data port, whose address auto-increments on every
write, so the emit vector is two instructions (`out`, `ret`) and
there is no walk state at all. Set the VRAM write address to $0000
before the bitmap section and to $2000 before the color section;
decode; done. The decoder's per-byte pace through the ring satisfies
the TMS9918A's VRAM access spacing; the reference loader adds no
explicit delays.

SECTIONS: two, both in name order, 2304 bytes each in mode 9, 3072
in mode 12.

- bitmap (type 1): the Screen 2 pattern table for the band's tiles,
  8 bytes per tile, bit 7 the leftmost pixel.
- color (type 3): the matching color table, one byte per pattern
  byte: foreground nibble high, background nibble low, TMS9918A
  color indices (1..15; 0 is transparent and shows the backdrop).

CONVERSION (the arcimg side, for the record): an exact per-octet
two-color solve over the source pixels with the tint-loyalty
distance, the dark sanctuary, and the earned-salience moon rule; the
window is columns 24..279 of the master, top-anchored.

Z-COLOURS. The TMS9918A's fixed 15 colors carry the standard set
well enough for text: map per the part A contract, and render the
interpreter's text below the band in whatever ink the screen model
chooses; the band's own colors live entirely in its color table and
are not the interpreter's concern.

ASSETS. `<id>.MS1` beside the story (MSX-DOS and Disk BASIC both
live happily inside 8.3). The standard test pair: 9.MS1 (mode 9),
12.MS1 (mode 12), picture 8 of the corpus, the mode-9 file the top
slice of the mode-12 conversion (arcimg slice9).

MEMORY. The 2K ring: the entire decode working set; VRAM is
port-addressed and never read back. The compressed source is read
strictly forward and may be streamed from disk in sector bites.

### C.11 MSX2 (target id 8, tag MS2, files `<id>.MS2`)

Probe: [arc_image/probes/ms2/](../arc_image/probes/ms2/), source
`probe.asm` with the vendored reference LZSA2 decoder
`unlzsa2_fast.asm` (spke & uniabis, from the lzsa repository, license
notice intact) and the embedded test pair 9.MS2 and 12.MS2. The
decoder is proven by execution before anything trusts it:
`test_unlzsa2.py` decodes every LZSA2 stream in this repository on a
simulated Z80 and compares each against the reference unpacker.
Build: `sjasmplus probe.asm` then `python3 mk_disk.py`; run: openMSX
with the disk in drive A (any MSX2 with a disk drive).

VIDEO. V9938 Screen 5 (Graphics 4): 256x212 addressable, 4 bits per
pixel, one global 16-entry palette from 512 colors. The probe's
register file: R#0 = $06 (M4), R#1 = $40 (display on, no interrupts),
R#2 = $1F (bitmap at VRAM $0000), R#7 = $00 (backdrop = palette entry
0), R#8 = $0A (VRAM refresh on, sprites disabled), R#14 = $00. The
band is the top 72 or 96 lines, 128 bytes per line, linear; rows
below the band stay zero (palette entry 0) down to the text area.
Screen 5 is a true bitmap, so text renders into it the DOS way; the
sixteen colors are shared between band and text, so the per-region
palette clause applies (part A): art palette above the band boundary,
text palette below, swapped per frame on the V9938's line interrupt.

TWO HARDWARE TRUTHS a loader must respect, both measured on the
machine:

- THE DISK SYSTEM OWNS THE TOP OF RAM. HIMEM on a two-drive MSX2
  sits near $DE79; anything LOADED above it lands in the disk ROM's
  live work area and the machine reboots, in a loop, since the boot
  disk then reloads. Load low; if a staging buffer must reach higher,
  write it only after the loader owns the machine and the disk system
  is finished.
- R#14 INCREMENTS ITSELF. When the VRAM address counter crosses a
  16K boundary, the V9938 bumps R#14; a later address setup that
  trusts a previously written R#14 lands one bank up, and the picture
  paints into invisible VRAM. Reprogram R#14 as part of every address
  setup.

CODEC. LZSA2 (part B), decoded STAGED, the 16-bit manner: LZSA2
back-references read the decompressed output and VRAM is
port-addressed, so the stream decompresses into a RAM buffer first
and the buffer is blitted to the VDP data port. Blank the display
(R#1 bit 6) during decode and blit and no VRAM access pacing is ever
needed; the reveal is one register write.

SECTIONS: two.

- bitmap (type 1): Screen 5 nibble-packed pixels, high nibble the
  left pixel, 128 bytes per line, linear; 9216 bytes in mode 9,
  12288 in mode 12. Blitted to VRAM $0000.
- palette (type 5): 16 V9938 palette-register pairs (first byte
  R2-R0 in bits 6-4 and B2-B0 in bits 2-0, second byte G2-G0), 32
  bytes: written through R#16 = 0 and 32 writes to the palette port.

CONVERSION (the arcimg side, for the record): the quantize class
through the MSX window (columns 24..279 of the master, top-anchored,
shared with MSX1): median-cut to 16, palette snapped to the 3-bit
guns before mapping, and the ST text contract, whose constraint set
this machine shares exactly: entry 0 the darkest color, the last
entry a guaranteed-readable light ink.

Z-COLOURS. Map the standard set into the shared palette per part A;
on this machine the per-region palette swap gives text its own
sixteen, so nothing is sacrificed to the band.

ASSETS. `<id>.MS2` beside the story (8.3-safe). The standard test
pair: 9.MS2 (mode 9), 12.MS2 (mode 12), picture 8 of the corpus, the
mode-9 file the top slice of the mode-12 conversion (arcimg slice9).

MEMORY. A 12288-byte staging buffer plus the ~210-byte decoder; the
compressed source is read strictly forward and may be streamed from
disk in sector bites. VRAM is port-addressed and never read back.

### C.12 Agon Light (target id 16, tag AGN, files `<id>.AGN`)

The second target whose interpreter lives outside the family: Shawn
Sijnstra brings his Canopus engine to the Agon, and this target is
built to his specification: VDP mode 3 (640x240), the full fixed
64-color palette, RGBA2222, raw rows. The TARGET is first-class
arc_image like any other; this chapter is its blueprint.

Probe: [arc_image/probes/agn/](../arc_image/probes/agn/), source
`probe.asm` (a Z80-mode MOS executable assembled with sjasmplus),
`mk_sd.py` (stages the SD card directory: the probe and the MOS
autoexec; the staged directory IS the distribution, on emulator and
FAT32 card alike), and `test_unrle.py`, which executes the probe's
RLE decoder on a simulated Z80 against the embedded pairs before
anything trusts it. Run: `fab-agon-emulator --firmware console8
--sdcard sdcard/`.

VIDEO. VDP mode 3: 640x240, 64 colors, text at 80 columns in an 8x8
font. The band is the top 72 or 96 rows, one byte per pixel,
RGBA2222 (bits 1-0 R, 3-2 G, 5-4 B, 7-6 alpha; the band ships alpha
%11). No palette anywhere: the 64-color cube is the hardware. The
rows below the band belong to the text.

TWO CONVENTIONS a Z80-mode loader must respect:

- MOS API CALLS FROM Z80 MODE go through the .LIS-suffixed RST
  opcodes (`db 49h, D7h` for the VDU write, `db 49h, CFh` for the
  MOS API): a plain RST lands on the program's own vector page, and
  a jp.lil into the flash handler discards the mixed-mode return
  linkage the handler's long RET expects. The suffix is the whole
  contract.
- THE DISPLAY PATH IS A CONVERSATION, NOT A MEMORY MAP. The band
  goes up as a VDP buffer (Buffered Commands API, VDP 2.2.0+): clear
  the buffer, write one block whose length is the section's
  uncompressed length, consolidate, select it as a bitmap, bind with
  `VDU 23,27,&21,w;h;1` (format 1 = RGBA2222), draw. All VDU
  parameters are LITTLE-endian; the .arc table is BIG-endian; the
  loader swaps as it speaks.

CODEC. RLE (codec 0, part B): on this machine simplicity beats
ratio, since FAT32 storage is plentiful and a streaming loader wants
no memory management. It makes this the purest loader of the whole
family: THERE IS NO
FRAMEBUFFER AND NO STAGING. The decoder's emit is the VDU write
itself, so every decoded byte streams down the serial link directly
into the VDP buffer; the band never exists in eZ80 RAM at all. The
decode working set is the ~20-instruction decoder. The write-block
header carries the byte count up front, so the stream needs no
framing and no counter on the wire.

SECTIONS: one.

- bitmap (type 1): raw RGBA2222 rows as specified above; 46080 bytes
  in mode 9, 61440 in mode 12, RLE-compressed in the file.

CONVERSION (the arcimg side, for the record): 2x horizontal first
(mode 3 pixels are half as wide as tall, the Model 4's aspect logic,
and the dither grid doubles with it), then the nearest-color map
over the full cube with the standard gentle ordered dither. Every
master color sits at most half a 2-bit step from a native one.

Z-COLOURS. Sixty-four fixed colors carry the standard set directly;
text below the band renders in whatever the interpreter chooses, and
nothing is shared or sacrificed.

ASSETS. `<id>.AGN` beside the story (FAT32; the universal
conventions apply). The standard test pair: 9.AGN (mode 9), 12.AGN
(mode 12), picture 8 of the corpus, the mode-9 file the top slice of
the mode-12 conversion (arcimg slice9).

MEMORY. The ~20-instruction decoder and the section walk; the
compressed source is read strictly forward and may be streamed from
the SD card in sector bites. Nothing else.

### C.13 ZX Spectrum Next (target id 12, tag NXT, files `<id>.NXT`)

The Next receives the paintings literally: an ST-class master's colors
sit exactly on the machine's 3-bit guns, so the whole Rabenstein corpus
converts with zero differing pixels (measured, 2026-08-17, and frozen
as a test), and the Next edition of a game's art IS its master art.
The friendliest loader of the Z80 family follows from the hardware.

Probe: [arc_image/probes/nxt/](../arc_image/probes/nxt/), source
`probe.asm` (plain Z80, no Z80N opcodes, assembled with sjasmplus),
`mk_nex.py` (wraps it into a standard .nex: code in bank 0, the two
pair files riding banks 1 and 3), `run_probe.py` (the headless
pre-proof: the probe executes on Haumea's simz80 core under a TBBlue
port model, and the layer bytes, the palette writes, and the register
discipline are all proven against the pair files before any emulator
runs), and the vendored reference decoder `unlzsa2_fast.asm` (spke &
uniabis, unchanged). Run: ZEsarUX `--machine TBBlue probe.nex` (or
CSpect, or real hardware from SD; core 3.0 required, stated in the
.nex header). Verified pixel-perfect on ZEsarUX 13.0 (Stefan's eye,
2026-08-17).

VIDEO. Layer 2 in the 320x256 8bpp mode (NextReg $70 = $10, core
3.0+). The layer's memory IS the screen: plain banked RAM from the
16K bank named in NextReg $12 (the probe states the default, 8),
laid out COLUMN-MAJOR, address = x*256 + y. The .arc bitmap section
is column-major by design, so placing a column is one LDIR and there
is no bit-shuffling anywhere. The band is framed by the hardware
clip window (NextReg $18, index reset via $1C bit 0: X1 0, X2 159 in
the 320 mode's pair units, Y1 0, Y2 the band's last row); nothing
below it is ever painted, the fallback color ($4A) shows instead.
The ULA is switched off outright ($68 bit 7): the interpreter's text
below the band is the interpreter's business (its own layer, its own
palette), and nothing is shared or sacrificed.

CONVENTIONS a loader must respect:

- NEXTREG ACCESS NEEDS NO Z80N. The classic port pair ($243B select,
  $253B data) reaches every register; the probe uses nothing else,
  which is also what lets it run on any plain Z80 core.
- THE PALETTE IS A TWO-WRITE PROTOCOL. Select the Layer 2 first
  palette for writing with $43 = %00010000 (auto-increment on), zero
  the index via $40, then stream the .arc palette section's 512
  bytes straight to $44: the section is stored in exactly the
  hardware's order (first byte RRRGGGBB, second byte the ninth bit),
  so the upload is a loop with no transformation.
- THE CURSOR COMES FROM THE TABLE. The decoder's exit registers are
  not part of its contract: advance the stream cursor by the section
  table's compressed length, never by trusting where the decoder
  left a register (the probe's first build did, and handed the
  palette decoder garbage).

CODEC. LZSA2 (codec 2, part B), decoder unlzsa2_fast (210 bytes).
The probe stages a decoded section in main RAM ($4000-$B7FF in its
own map) and copies columns into MMU-mapped layer pages (NextReg
$57, one 8K page at $E000, 32 columns per page, ten pages for the
320); an interpreter with its own memory plan may equally decode
straight into layer RAM, which LZSA2 permits since the layer is
ordinary readable memory, provided its destination is linear across
the bank seams.

SECTIONS: two.

- bitmap (type 1): 320xH bytes column-major (for each x, the band's
  H bytes top to bottom); 23040 bytes in mode 9, 30720 in mode 12.
- palette (type 5): 256 two-byte entries in NextReg $44 order.

CONVERSION (the arcimg side, for the record): the quantize class
verbatim, median-cut to 256 of the 512-color RGB333 space, palette
snapped to the 3-bit guns before mapping, then map; from a 16-color
master this is the identity. No text contract: Layer 2 is the band's
own layer, and no palette entry is reserved.

Z-COLOURS. The interpreter's text lives on the ULA (or its own
tilemap) with its own colors; the band's 256 entries are free.

ASSETS. `<id>.NXT` beside the story (FAT32 SD; the universal
conventions apply). The standard test pair: 9.NXT (mode 9), 12.NXT
(mode 12), picture 8 of the corpus, the mode-9 file the top slice of
the mode-12 conversion (arcimg slice9), the header id stamped to the
mode name as on every target.

MEMORY. The 210-byte decoder, the section walk, and a staging buffer
the size of one decoded section (or none, decoding into the layer
directly); the compressed source is read strictly forward and may be
streamed from SD in sector bites.

### C.14 MEGA65 (target id 13, tag M65, files `<id>.M65`)

The MEGA65 receives the paintings even more literally than the Next:
the VIC-IV palette has 8-bit guns, so there is no snap at all, and ANY
master with 255 or fewer colors converts pixel-perfect (the corpus
measured zero differing pixels; the law is frozen as a test). The
loader is free of tricks in the same way: full-color mode makes each
8x8 character 64 chunky palette bytes, and the .arc bitmap section IS
the character set in reading order, decompressed straight to its base.

Probe: [arc_image/probes/m65/](../arc_image/probes/m65/), source
`probe.asm` (plain 6510 opcodes plus ONE DMAgic job, assembled with
ACME), `run_probe.py` (the headless pre-proof: a strict 6502 core
under a VIC-IV register model, proving the character data, the
screen matrix, the palette pages, the color-RAM fill, and the
register discipline against the pair files before any emulator
runs), and the vendored reference decoder `unlzsa2_6502.asm`
(Emmanuel Marty & Peter Ferrie, unchanged; self-modifying: source
and destination are stored into its instruction stream, NIBCOUNT at
zero page $FC). Run: Xemu `xmega65 -prg probe.prg`, or from SD on
the metal. Verified pixel-perfect on Xemu (ROM 920422, Stefan's eye,
2026-08-17): no artifacts, no boot flash.

VIDEO. VIC-IV full-color text at H320: the knock ($D02F gets $45
then $54), then 16-bit characters with full color for both char
ranges and full CPU speed in one register ($D054 = $47: VFAST,
CHR16, FCLRLO, FCLRHI), LINESTEP 80, CHRCOUNT 40, DISPROWS the
band's rows. Five lessons the metal taught, each one a register an
interpreter must own rather than inherit:

- THE HOTREG DISCIPLINE. While hot registers are enabled, every
  legacy VIC-II write makes the VIC-IV recalculate its layout from
  the legacy view, clobbering the precise registers. The order is
  fixed: knock, legacy writes, HOTREG off ($D05D bit 7), and only
  then the precise registers.
- CHAR NUMBERS ARE ABSOLUTE. In full-color mode a char number
  times 64 is an absolute chip-RAM address; CHARPTR plays no part.
  The screen matrix therefore counts from charset_base/64 upward
  (the probe's first build counted from 0 and displayed zero page
  and stack as art).
- CHRCOUNT IS NOT YOURS UNTIL YOU SET IT. The ROM boots an
  80-column screen; a 40-char band on an inherited CHRCOUNT of 80
  interleaves every other row.
- COLOUR RAM IS REACHED BY DMA. The band needs its color-RAM cell
  pairs zeroed (attributes clean), and the $D800 CPU window proved
  unreliable for that in MEGA65 mode: the boot screen's stale
  attributes stayed and garbled exactly the rows under the old boot
  text. One enhanced DMAgic fill of $FF80000 (option $81 megabyte,
  F018A FILL list, triggered through $D701/$D702/$D705) is the
  platform's own idiom and the probe's single non-6510 touch. Pin
  COLPTR ($D064/$D065) to zero so the VIC reads what was filled.
- BLANK FIRST, REVEAL WHOLE. Nothing of the setup should ever be
  seen: display off the legacy way (DEN, $D011 bit 4) with border
  and backdrop on the BOOT palette's black as the very first
  visible act, and the reveal (rows, our colors, display on) only
  after decode, palette, and matrix all stand. Palette entry 255 is
  never used by pixels (the format reserves it for the hardware's
  alpha path), which hands the loader a free entry: set black, it
  serves border, backdrop, and the blank char.

The screen matrix is formulaic and PER IMAGE: the band's cells
(rows*40) run sequentially from charset_base/64, and every cell
after them, thirteen rows in all, names an all-black char (64 bytes
of $FF, palette 255), so the partial row the 200-line window exposes
below the band shows black, never stale entries.

CODEC. LZSA2 (codec 2, part B). The probe stages nothing: sections
decompress to their final homes (the charset base; a 765-byte
palette buffer), and the stream cursor advances by the table's
compressed length, never by trusting the decoder's exit registers.

SECTIONS: two.

- bitmap (type 1): the full-color character set, 64 bytes per 8x8
  char in reading order; 23040 bytes in mode 9, 30720 in mode 12.
- palette (type 5): 255 RGB triples, nibble-swapped exactly as the
  VIC-III/IV palette registers want their bytes ($D100/$D200/$D300
  pages), so the upload is a copy. Index 255 is the interpreter's.

CONVERSION (the arcimg side, for the record): the quantize class
verbatim with an identity snap; median-cut to 255 is the whole
conversion, and a small-palette master passes through exactly.

Z-COLOURS. The interpreter's text below the band renders however it
chooses; with 255 free entries and index 255 in hand, nothing is
shared or sacrificed.

ASSETS. `<id>.M65` beside the story (SD; the universal conventions
apply). The standard test pair: 9.M65 (mode 9), 12.M65 (mode 12),
picture 8 of the corpus, the mode-9 file the top slice of the
mode-12 conversion (arcimg slice9), the header id stamped to the
mode name as on every target.

MEMORY. The decoder, the section walk, the 765-byte palette buffer,
and the DMA list. The probe's own 64K arrangement (boot relocation,
the pairs high under the I/O hole) is probe furniture, not part of
the contract: a real interpreter with banking or DMA at hand places
the charset wherever it likes and points the three pointers at it.

### C.15 Apple II (target id 11, tag AP2, files `<id>.AP2`)

The signal class, and the only machine in the family whose color is
not a palette at all: on the composite wire the NTSC decoder colors
each dot by the last four dots that passed it, so what the artist sees
is a consequence of bit SEQUENCES, not of pixel values. The conversion
models that wire (see below), and a loader's only duty is to place
bytes exactly and let the signal do the rest.

DHGR ONLY, 128K MACHINES (Stefan's ruling, 2026-08-17): a IIe, IIc, or
IIgs. A 48K HGR machine cannot host a z5 story plus a picture band in
the first place, so the single-page HGR variant is not part of the
contract.

Probe: [arc_image/probes/ap2/](../arc_image/probes/ap2/), source
`probe.asm` (plain 6502, assembled with ACME), `mk_a2probe.py` (lays
the assembled probe onto a bootable 140K .dsk behind qboot),
`run_probe.py` (the headless pre-proof: the strict 6502 core under a
main/aux softswitch model, proving both pages' bytes through the
line-address scatter, the below-band black, and the switch end-state
against the pair files before any emulator runs), the vendored ZX0
decoder `dzx0_6502.asm` (Tobias Bindhammer, bitfire, BSD 3-Clause),
and `qboot.s` (Peter Ferrie, public domain, configured but otherwise
unchanged; it is already ACME source). Run: AppleWin with probe.dsk in
drive 1. Verified on AppleWin, Apple //e enhanced, in both composite
and RGB modes (Stefan's eye, 2026-08-17).

VIDEO. Double hi-res is reached by six softswitches, and a loader that
sets them in this order owns the screen: `$C00D` 80COL on, `$C050`
graphics, `$C057` hi-res, `$C052` full screen, `$C05E` AN3 off (the
DHGR gate itself), `$C001` 80STORE on. With 80STORE set, `$C055` and
`$C054` (PAGE2 on and off) then bank the `$2000-$3FFF` window between
the AUXILIARY and MAIN hi-res pages, which is the entire memory story:
the loader writes the aux page with PAGE2 on, the main page with it
off, using ordinary stores.

Two conventions a loader must respect:

- THE LINE-ADDRESS TABLE. Hi-res rows are not linear; row y begins at
  `$2000 + (y & 7) * $400 + ((y >> 3) & 7) * $80 + (y >> 6) * $28`.
  This is the family's one documented exception to dumb linear
  unpacking: the .arc sections are in display row order, and the
  loader scatters each 40-byte row to its own address (the probe lets
  the assembler build the table).
- THE HIGH BIT IS NOT YOURS. In DHGR the seventh bit of each byte
  plays no part in the picture; the converter never sets it, and a
  loader must not either. Setting it shifts the signal.

DISPLAY PATH, THE ONE WARNING WORTH A PARAGRAPH. The conversion
targets the COMPOSITE decode: a real Apple II's own video output, a TV
or composite monitor, which is what almost every machine had. An RGB
card (Video-7 and kin, or the IIgs's RGB output) decodes DHGR as
ALIGNED four-bit nibbles instead: sixteen flat colors, no artifact
blending, and none of the in-between hues the sequences buy. Both
paths render the same bytes legibly, and the corpus was reviewed on
both, but an interpreter that documents its picture quality should
say which display it means. Emulators expose the same fork (AppleWin's
"Composite Monitor" and "Composite Idealized" against "RGB
Card/Monitor").

BOOT, for a probe and for anyone building one. The Disk II ROM reads
physical sector 0 of track 0 into `$0800` and runs it; everything
after that is that sector's problem, which is why this probe carries
qboot: one boot sector that reads its own two remaining pages
(`$BE00`, `$BF00`, on physical sectors 2 and 4, the classic 2:1
spacing that gives the ROM routine time to re-arm) and then seeks and
loads any run of sectors into consecutive pages. qboot reads in
PHYSICAL order, so `mk_a2probe.py` places page n of the payload at
physical sector n, translating to the file's DOS 3.3 logical order
with Ferrie's own table (physical to logical: 0, 7, 14, 6, 13, 5, 12,
4, 11, 3, 10, 2, 9, 1, 8, 15). Track 0 belongs to the loader; the
payload begins at track 1, sector 0.

CODEC. ZX0 (codec 1, part B), decoder dzx0_6502. Each section
decompresses to a staging buffer and its rows are then scattered
through the line table with PAGE2 selecting the page; the stream
cursor advances by the section table's compressed length, never by
trusting a decoder's exit registers.

SECTIONS: two.

- bitmap (type 1): the AUXILIARY page, 40 bytes per row in display row
  order; 2880 bytes in mode 9, 3840 in mode 12.
- screen (type 2): the MAIN page, the same shape. Together they are
  the 560 dots of each row, aux byte first, seven dots per byte.

CONVERSION (the arcimg side, for the record): the 320-wide master is
cropped to 280 (left-weighted, eight columns off the left, the MSX1
window principle), and each scanline is solved by a dynamic program
over all 560 dot positions: at every dot the NTSC decoder shows the
color named by the last four dots through the phase table, so the DP
chooses each bit to minimise the distance between that color and the
master column beneath it. The palette is the emulator-verified
sixteen of the ii-pix lineage. The result reaches colors between the
sixteen through sequences, at the cost of the soft chroma edges the
machine has by nature: on this wire a hue cannot change faster than
the four-dot window slides.

Z-COLOURS. Text below the band is the interpreter's own business;
DHGR text and the picture share no palette state.

ASSETS. `<id>.AP2` beside the story. The standard test pair: 9.AP2
(mode 9), 12.AP2 (mode 12), picture 8 of the corpus, the mode-9 file
the top slice of the mode-12 conversion (arcimg slice9), the header id
stamped to the mode name as on every target.

MEMORY. The decoder, the section walk, and a staging buffer the size
of one page's section (3840 bytes at most); the compressed source is
read strictly forward and may be streamed from disk.
