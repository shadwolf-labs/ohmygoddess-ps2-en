# Technical notes - Aa Megami-sama (SLPS-25743)

Marvelous Interactive 2007, developer SHADE ("Shade Game Engine" SGE, a newer version of Gunbuster's engine).
Same ideas as Gunbuster (fix-up layout, scene bundles, voice format, renderer, font), different archive index
and compression.

## Disc (checked 2026-12-20)
- `Aa Megami-sama (Japan).iso`: DVD-5, plain 2048-byte sectors, 1,372,618,752 bytes (670,224 sectors). Exact match
  with Redump "Aa Megami-sama (Japan)" SLPS-25743 (also SLPS-25894, same image): CRC32 E3CC3D61, MD5
  c31ea4946dc857b1c86378df29578de0, SHA-1 cd80a83d6af3a4de5ac806c96511431f8634d8c0 (checked against libretro's copy
  of the Redump database; redump.org was down). Limited Edition SLPS-25742 = different image (CRC CD880535).
- SYSTEM.CNF: BOOT2 = cdrom0:\SLPS_257.43;1, VER 1.02, NTSC. Files: SLPS_257.43, IOPRP300.IMG, SGELIB.IRX,
  DAT/SCR/EVT/PRV/GRP/SND .BIN archives, CACHE0.BLN + CACHE1.BLN (file cache bundles), DBGM1/MBGM_01-19.W +
  DBGM2/MBGM_20-35.W (music "LPCM"), DBGM1/VCE1J.BIN (voices), MOVIE/MOV0000.PSS (ending credits, 2:35).
- PCSX2 boots it (MMV logo, SHADE logo, title). Disc has ~3.3 GB of room to grow.

## Program (SLPS_257.43)
- Load at $100000 (file offset 0x1000), .text to $214C60, .data $218000, .rodata $235C00, .sdata $247900,
  .bss $24BB00-$2ECAC4. $gp = $24F8F0. Ghidra project out/ghidra/omg.gpr, export out/ghidra/export.
- Japanese in the program data: encyclopedia (Machines, characters), chapter captions/memories, action /
  condition words in 8-byte fields, names (tools/elftext.py). Many are also referenced from code (gp-relative),
  so they are edited IN PLACE (English must fit the field).

## Archives (*.BIN) - tools/archive.py
- u32 table size in bytes, then 20-byte entries: char name[12], u32 size, u32 offset; last entry blank. Files on
  0x800 boundaries. DAT 19 files, SCR 26, EVT 222, PRV 51, GRP 2315, SND 124; VCE1J 2498 voices.

## Compression "PKv0" - tools/pk.py
- "PKv0", u32 unpacked size, command stream decoded by FUN_001bc0e0 (dispatch FUN_001bbed0 on PKv0-PKv3; size
  FUN_001bbe88). Commands by leading 1-bits: 0 = 2-byte copy (dist 12 bits+1, len 3-10), 10 = run on (copy
  continues, or literals after a literal), 110 = short copy (dist 1-8, len 2-5), 1110 = 1-16 literals, longer
  prefixes = runs of 64.. 0x10000 bytes. END = 0x80. Our encoder round-trips every file and often gives the
  original's exact size. PKv1-3 decoders exist but no file uses them (our code cave, see Program patches).

## File cache (CACHE0.BLN + CACHE1.BLN) - tools/cache.py
- CACHE0: u32 1000, u32 ?, u32 ?, 0, then 12-byte records (block id, offset, size) into CACHE1. Blocks: chain of
  16-aligned parts: tag "grp." "evt." "scr." "snd." (+ "../d" voice parts), u32 = the file's offset in its
  archive, u32 size, then the file exactly as stored (all 8,453 parts checked identical). The build replaces
  every copy of a changed file (and its offset if the archive was laid out again); blocks re-laid at 0x800.

## Text
- Dialogue: EVT message files *M (38 files). Header u32 n, u32 R (fix-up list), ..., table at 0x14 of records
  of 3 pointers (message id "MA00010HI" = file letter + number + SPEAKER code, voice name "A00010HI", text).
  Text: prefix "|24'w04" (event box, 2 rows) or "|24'w01" (window with 3 rows), Shift-JIS, \n rows, 0 end.
- DAT text (tools/dattext.py): DATCNSTS (tutorials "|26^1..."), MCARDS, STR_HLPS, STR_NOTES, STR_SYSS: offset
  tables (relative to the file); English that doesn't fit goes to a pool inserted before the fix-up list.
  PCHRS: object records of 68 bytes with a 16-byte name field. STR_MCSVS: 52-byte save descriptions.
  PCHRS records (0x44 bytes, table at PCHRS+0xC) start with the model code (OBEX0000O ...), the key FUN_00100388
  searches by name ("CHR:not MDLPARAM kind=%s" in char.cpp) - the search STOPS at the first empty code. A Japanese
  name can fill all 16 bytes with no zero (キューブロック＋), the next record's code following at once: writing
  past 16 bytes blanked OB0324O and every later model went missing (Machines encyclopedia crashed to the PS2
  menu; stages using them would too). Names are now capped at 16 bytes in export and build (2026-12-20).
  ZUKN_JIS2S: the developers' spreadsheet of the encyclopedia - not used (the program holds the real copy).
- E files of EVT, PRV: no text (scan hits are binary).
- Speakers: KE Keiichi, BE Belldandy, UL Urd, SK Skuld, HI Hild, MA Mara, GI Spirit of the Silver Watch, PE
  Peorth, LI Lind, TR Troubadour, CH Chihiro, TA Tamiya, OH Otaki, HA Sora Hasegawa, ME Megumi, BA Banpei.
- Count: 2,047 dialogue lines, 263 data strings, 76 fixed fields, 478 program strings; ~52,000 Japanese chars.

## Renderer FUN_00121028 (text, x, y, size, ...) - same family as Gunbuster's FUN_00114620
- Codes: 0 end, 0A new row, '#'+4 hex colour (#8888 back), '<'XX, '>'XXX, ';' digits toggle, '|'NN row height,
  '!' = set the row start x (indent), "'" escape ('s NN size, 'r, 'e, 'o x/y offsets; the message system uses
  'wNN for the window type), 08 marker, 09 + 2 digits = button icon (24 px), '^'N spacing.
  So English can't use ! ' # < > ; | ^ directly: '!' and "'" are written as bytes 0xA1 / 0xA2 (half-width kana
  slots) whose glyphs we replace with '!' and "'" (tools/font.py ALIAS).
- Single byte c -> glyph c + 0x31C (FUN_001c8918); 0xA0-0xDF lowered by 0x22 first. Single-byte advance =
  size * 23 / 200 at 0x1216C0 (+1 px when size < 100: dialogue is drawn that way); full-width 22.
- Glyph cache 242 slots (FUN_00121ed0); font ZENFONTF (GRP): u32 4416, offsets, glyphs packed with Gunbuster's
  LZ (tools/lz.py), 22x22 4 bpp. SYSFONTT = small ASCII font (menus?).
- Event box ('w04): text from x ~106 (640 scale), voice icon at x ~536 on row 2; 2 rows.
- Hint bubble ('w01, in the stages, beside a portrait): ~255 px per row, 3 rows, voice icon on row 3 (~220 px).
- Save states do NOT survive a rebuild: the game keeps the file positions (archive tables, cache index) in
  memory, so a state from an older disc reads the wrong sectors (black screen). Test new discs from a cold boot;
  stage text is loaded on entering a stage. Cold-boot route to the stage map: boot, Start, Circle, Circle,
  ff 10 s, then 12 x (Start, Circle); enter stage: Start, Left, Circle (captures/t6, ~3 min).

## Program patches - tools/elfpatch.py
- Proportional letters: 0x1216C0 "b 0x121690; li t7,23" -> "j 0x1BC298; nop"; our code takes t7 = 2 x width
  of the byte at *(160(sp)) - 1 from a 256-byte table, t6 = 200, jumps back. Code + table in the PKv1 decoder
  helpers (0x1BC298-0x1BC588, reached only for "PKv1" files, none on the disc); the dispatcher's PKv1 branch
  0x1BBF24 is a nop. Seen working in game 2026-12-20 (captures/p2).

## Screens
- Boot: MMV logo, SHADE logo, title (logo + "AH! MY GODDESS" small, "Push START Button"), menu はじめから /
  コンフィグ (pictures), first scene: beach, Spirit of the Silver Watch and Hild.
- run.py from cold boot: ff:on wait:25 ff:off wait:3, Start, Circle, Circle -> first scene (~45 s).

## Pictures (GRP) - tools/sgtx.py, tools/layout.py, tools/pics.py
- "SGTX": u16 w, u16 h, palette 256 x RGBA (CSM1 order) or 16 x RGBA, alpha 0-0x80, then 8-bit (or 4-bit, low
  nibble first) pixels. All stored PKv0-packed in GRP.
- Sprite layouts (*L files): u16 640, u16 448, u32 0, then 28-byte records: u16 flag, u16 sheet, u16 id,
  i16 x, i16 y, u16 src w, src h, u16 u, v (on the sheet), u16 drawn w, h, u16 ?, u8 rgba[4]. The sheet number
  is a slot the program fills (not a fixed file): e.g. SYSW02T is slot 1 in OPTIONL/TITLEL, 2 in COSTUMEL,
  4 in SEL_STGL. The records give the exact rectangle of every label (English must stay inside it).
- Menu words: SYSW02T (title menu, pause/map menu, options, costumes, encyclopedia titles), SYSW00T (stage
  pause: Retry / To Title / Map / Notes / Resume; [Map][View] pieces), SYSW01T + SYSW04T (header strips),
  SYS00T (map legend - drawn as a white stencil from the alpha: keep its own colour entries 64/65/67/79),
  STGFONTT (STAGE CLEAR banner), TITLET (copyright lines + our credit).
- The pause menu builds phrases from pieces ([タイトル][に戻る], [ゲーム][に戻る] share the suffix): English
  whole words go in the first piece, the suffix piece is left empty.

## Voices (DBGM1/VCE1J.BIN) - tools/voice_extract.py, tools/voice_draft.py
- 2,498 clips, stored as is: "SHDLIB VOICE2", u32 size at 0x10, u32 rate 0x14 (32000), PS2 ADPCM mono from 0x80.
- Message records (EVT *M: "M"+id, voice name or "_", text) name 1,710 clips. NOT ids.json's ctx (it keeps only
  the first of identical lines). 789 clips have no text: DL 687 (stage remarks, by situation: DL0xxx Keiichi,
  1xxx Belldandy, 2xxx Urd, 3xxx Skuld; listed in DAT NEGODAT: 64-byte records name[8] + numbers), VS 47 (pause /
  resume / costume / give-up reactions, incl. Hild, Mara, GI), AN 48 (every character saying the title: not
  subtitled), I12080TA I12110TA I13020UL (unused alternate takes: no reference anywhere), MG/MJ (0.3 s blips).
- Playback: wrappers 0x120238 / 0x1202A8 log "appLoad-Vce %s" and tail-jump to the loader FUN_001D6B90(name, slot
  0/1, wait) (returns 0 when loaded); play FUN_00120328 -> FUN_001D7040(slot) sets 0x2E1100 = 1 and 0x24BA38 =
  slot; the sound poll (FUN_001D66C0) clears 0x2E1100 when the clip ends. Event lines go the same way.

## Voice subtitles - tools/voicesubs.py (English: script/voices_en.txt)
- Our own program segment at 0x2ECB00 (after .bss 0x2ECAC4); the heap start (0x1001E4/EC), the free-memory sum
  (0x1D1200/10) and the sbrk start word (0x228844) moved to the block's end. ELF gets a 2nd PT_LOAD.
- Memory map: the game malloc()s ONE pool of "free-memory sum" bytes = 0x1FFEFF0 - (end + 0xC1000)
  (FUN_001D1200, used by FUN_001BF970) and runs its own allocator in it. The main thread's stack is
  0x1F40000-0x2000000 (SetupThread at 0x1001AC: a1 lui/addiu 0x1001B0/C4, size a2 0x1001B4/C8), but the game
  only ever uses ~4.4 KB of it (memory dumps after scenes, menus, loading: lowest touched 0x1FFEE80).
  Our block shrank the pool by 67 KB and Area 2A stage 3 ran out: the disc reader's buffer (FUN_001D19B0)
  came back NULL -> TLB miss store at pc 0x1D1B28 addr 0. moviesubs.apply now moves the stack base up and the
  stack size / the 0xC1000 at 0x1D1204/08 down by the block size, so the pool is as big as on the original.
- vs_load replaces the 2 tail jumps to the loader: remembers our entry for the name per slot. vs_frame replaces the
  main loop's profiler call "jal 0x1D0DB8; li a0,5" at 0x1CFAE4 (after the game update, before the draw layers
  are linked): while 0x2E1100 > 0 and the playing slot has an entry, draws its rows with FUN_00121028.
- Draw layers (0..0x524): HIGHER = IN FRONT. 0x10 was behind the portraits, 0x518 under the event box; text 0x524
  with the black shadow ("#8000") on 0x523 is over everything (captures/v8). Rows y 372/398, centred at x 320.
- Measure: FUN_00121028(1.0f, text, -10000, -10000, 100, 100, 0, 0, 0) returns the width.
- Proven in game 2026-12-20 on a test line (captures/v5 mid-screen, v8 over the event box).

## Movie player and ending credits - tools/moviesubs.py (ported from Gunbuster), tools/credits.py
- One movie: MOVIE/MOV0000.PSS, the ending staff roll: MPEG-2 640x448 29.97 fps, 2:35 (4,660 frames). The roll
  scrolls up 1.3389 TV lines a frame (frame 0 to ~4470), then the copyright card (frames 4501-4627, fade out).
- Played by FUN_00107958 (scene change) when 0x219454 > 0 (index into the name table *0x247E28) -> FUN_001D7DC0
  -> FUN_001D8300 (prints "decode MPEG2 === %d" at 0x1D8324 = our sub_init hook). TEST: at the stage map poke
  0x219454 = 1, then enter a stage: the ending plays (captures/m1), then the stage loads (m2).
- Same SHADE library as Gunbuster (code matched): decoder thread FUN_001D8D20 (Gunbuster 0x2127C8), packets
  FUN_001D93A0 (0x212BC0), slot decoded FUN_001DAAA0 (0x2142A8, call 0x1D8EDC), pk close FUN_001EBAA8 (call
  0x1D96D4), vblank FUN_001D9710; slot queue 0x2E1A50 (+4 packets, slots 0x66940 apart); XYOFFSET 1728/1936.
- Our addition: "scroll" items (bit 15 of the part count): y - (frames since start * SCROLL) >> 16 rows.

## Font extra
- Byte 0xA3 (half-width kana slot, unused by the game's text) = a solid 22x22 block (tools/font.py BLOCK): drawn
  with "#8000" and a width % of about (px * 100 / 22) it makes a black box of any width (voice subtitles).

## Debugging crashes
- captures/pcsx2/inis/PCSX2.ini [Logging] EnableEEConsole/EnableFileLogging = true: the game's TLB misses and
  messages land in captures/pcsx2/logs/emulog.txt. The game's error text is formatted at 0x21E598 (peek it).
- Bisect with OMG_SKIP (text / evt, dat, elfstr / font, pics, elf / movies, voices).

## Speech models (Faster-Whisper-XXL r245.4)
- large-v2/large-v3/medium/large-v3-turbo from its _models; needs --compute_type float32 (GPU shared).
- anime-whisper (quantumcookie/anime-whisper-ct2-fp16 = litagin/anime-whisper as CTranslate2) and kotoba-whisper
  v2.0 live in work/asr/models/faster-whisper-anime and -kotoba (run: --model anime --model_dir work/asr/models).
  Both are distilled (2 decoder layers): XXL SEGFAULTS (exit 139, no message, GPU or CPU) because config.json's
  alignment_heads name layers up to 25. Fix in our copies: alignment_heads = [[1, h] for h in range(20)].
- Unsure voice clips: work/asr/voices/unsure.json (models disagree or helpers doubted), wavs in work/audio/unsure.

## Maps and jumping to them (tests only)
- Current map: realm 0x218A24, stage 0x218A28 (stage map = 1:12). Stage table *0x247E18 (from DAT STAGES):
  20-byte entries {realm id, ptr to stage list (12-byte entries, id first), name}; ends with -1.
  1 SYSTEM (1-19), 2 "Area 1" (1-15), 3/4/5 "Area 2A/2B/2C" (1-8 each), 6 "Area 3" (1-18), 7 EVENT (1-41 story
  scene maps), 98 TESTMAP (1-7), 99 TEST (1-3).
- Map change request FUN_00107DE8(a0 realm, a1 stage, a2 flags, f12-f14 position): stores them at 0x218A24/28.
  Jump = write "addiu s2, zero, R" (0x24120000|R) at 0x107E28 and "addiu s3, zero, S" at 0x107E34 (originals
  0x0080902D, 0x00A0982D), enter any stage from the Stage Select, write the originals back. tools/tour.py
  (every map, log check), tools/review.py R:S (the user's viewings).
- The jump itself makes two reads of address 0 in a string routine (pc 0x20C234, 0x20C318) - the original disc
  too (captures/o2): an artifact of the jump (the stage select's own data no longer match), not of the patch.
- Any other "TLB Miss" in emulog.txt = a bad read that would halt a real PS2 (Gunbuster's lesson).
