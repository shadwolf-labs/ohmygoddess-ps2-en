# Decisions taken while working unattended
Each: what, why, how to reverse. The earlier projects' decisions carry over unless listed here.

1. **PCSX2 port 28133, hidden desktop "omg_capture"** - never collides with Headhunter 28123, Yamato 28125-28128,
   Gatchaman 28129, Harlock 28130, Road Warrior 28131, Gunbuster 28132. Reverse: PORT in tools/ps2/pcsx2_setup.py,
   NAME in tools/capture/hidden_desktop.py.
2. **Ghidra and Java from D:\claude\Headhunter\headhunter-enhanced\devtools (read-only)**, as Gunbuster.
3. **Redump match checked against libretro's copy of the Redump database** (redump.org returned errors).
4. **Proportional English letters** (tools/elfpatch.py, tools/font.py): width table in the PKv1 decoder, which no
   file uses; letters 1 px apart (+1 px the game adds itself in dialogue). Reverse: OMG_SKIP=elf,font.
5. **'!' and "'" written as bytes 0xA1 / 0xA2** (the renderer reads the real ones as codes); their glyphs (two
   half-width katakana nobody uses in English) are replaced by copies of '!' and "'". Reverse: font.ALIAS.
6. **Translation by helpers (AI subagents) in 19 batches of ~4,000 Japanese characters**, each checked by
   tools/fit.py. Brief: docs/translation_brief.md. Output script/en/NNN.json. Reverse: delete a batch's json.
7. **Names from the 2005 TV anime's English release** (user's choice 2026-12-20); Hild's マーちゃん = "Mara-chan";
   Belldandy's 螢一さん = "Keiichi"; Skuld's お姉さま = "Big Sis". Game-only terms ours (GLOSSARY *).
8. **Event box ('w04) lines: 2 rows** (row 1 to the box edge 515 px, row 2 stops before the voice icon 424 px);
   'w01 hint bubbles 255 px x 3 rows (icon on row 3). Measured in game (captures/p1, p2, t5, t6). Reverse: ROWS_W04 in tools/fit.py.
9. **Program strings edited in place** (many are reached from code through $gp, so they can't move): English
   must fit each field; the checker enforces the byte limits. Reverse: n/a.
10. **ZUKN_JIS2S (DAT) left alone**: it is the developers' spreadsheet of the encyclopedia; the game uses the copy
   in the program. Reverse: translate it too if it turns out to be read.
11. **Place names in their short form everywhere**: Guiding Path, Present / Past / Future Realm (the program's name
   fields hold 15 bytes, "Path of Guidance" doesn't fit). Reverse: GLOSSARY + a search-and-replace in script/en.
12. **script/fixed.json** holds fixes made after in-game checks (overrides the helpers' files), so the batch files
   stay as delivered. Reverse: remove an entry.
13. **Pictures re-lettered in Bahnschrift** (bold, semi-condensed or condensed to fit) in the game's colours;
   copyright lines in Segoe UI to match "(c) Marvelous Interactive Inc."; new pixels use the sheet's existing
   palette (the rest stays identical). Table script/pictures.json, tool tools/pics.py. Reverse: OMG_SKIP=pics
   or remove a sheet from the table.
14. **Pause phrases**: タイトルに戻る -> "To Title", ゲームに戻る -> "Resume", マップ/ノート表示に切り換え ->
   "Map View" / "Notes View" (the pieces can't be reordered). Reverse: script/pictures.json.
15. **Title copyright line translated** ("(c) Kosuke Fujishima / Kodansha / "Goddess Relief Office" Branch");
   credit "Translation by shadwolf-labs" right of the Marvelous line (user's request). Reverse: pictures.json.
16. **Help bars: one row, up to 680 px** (as wide as the widest Japanese bar); long ones shortened
   ("Switch" for 人物切替). Reverse: HELP_PX in tools/fit.py + script/fixed.json.
17. **Voice subtitles for the clips with no text** (2026-12-20): 734 stage remarks (DL) and pause/costume/give-up
    reactions (VS), drawn by the game's own text renderer while the clip plays (tools/voicesubs.py, our own
    program segment), white with a black shadow, centred, bottom two rows (y 372/398, TV-safe). Pure sighs,
    grunts and laughs get none ("-", 46 clips); the title calls (AN*, "Ah! My Goddess" by each character) get
    none (the logo says it); unused alternate takes (I12080TA, I12110TA, I13020UL) and 0.3 s blips none.
    English from Whisper large-v3 heard + helpers (script/voices/v1-v3.json); Belldandy's 姉さん = "Urd" as in
    the main script. Seen in game: captures/v10. Reverse: OMG_SKIP=voices, or "-" for a clip.
18. **Ending staff roll: English labels on black boxes over the Japanese** (2026-12-20), moving with the roll:
    job titles, companies, cast character names, and the closing copyright card (3 lines, as on the title
    screen). People's names left as they are (romaji already beside them). 音響監督 "Audio Director" (the
    game's サウンドディレクター is "Sound Director"); 月刊「アフタヌーン」編集部 "Afternoon Editorial Dept." and TBS
    "Tokyo Broadcasting (TBS)" shortened to fit. Drawn by the game (no re-encoding). Seen in PCSX2: captures/m1.
    Reverse: OMG_SKIP=movies, or delete script/movies.json; English in script/credits_en.json.
19. **Voice subtitles on a black box** (2026-12-20). Stage remarks often play while the game's own hint
    window ("[Moving] Move to walk around.") is up at the bottom, and our subtitle overlapped its text
    (captures/p1 b5). Per the rule "don't move subtitles; black box behind ours if they overlap the game's
    text" - and since the overlap can't be predicted - every voice subtitle row now gets a snug solid black box
    (one stretched block glyph added to the font, byte 0xA3); the drop shadow is gone. Seen: captures/p2 s_02.
    Reverse: in tools/voicesubs.py put the old shadow call back (draw "#8000"+text at +2,+2 instead of VS_BOX).
20. **Our program block takes its memory from the unused stack, not from the game's pool** (2026-12-20). With the
    movie + voice subtitle block (67 KB) taken from the game's memory pool, Area 2A stage 3 crashed (out of memory
    while reading the disc); the original disc is fine there. The main thread reserves 768 KB of stack and uses
    about 4.4 KB, so the stack now starts 68 KB higher (700 KB left) and the pool is its original size again.
    Reverse: in tools/moviesubs.py remove the STACK_PAIRS loop (then the pool is 67 KB smaller again).
