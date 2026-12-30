# Progress

## 2026-12-20 - set-up, tools, full translation draft, pictures, voice subtitles started
Finished
- Disc checked (exact Redump match). All formats worked out (NOTES.md): archives, PKv0 compression (our encoder
  round-trips every file), file cache CACHE0/1 (rebuilt identically), text in EVT/DAT/program, font, renderer.
- English shows in game: proportional letters (program patch + adjusted font), '!' and "'" through spare glyphs,
  event box measured (2 rows) - captures/p1, captures/p2.
- Whole script translated by helpers (19 batches, 0 fit problems): dialogue 2,088 strings, data 411, fixed
  fields 79, program 523. Speaker codes fixed in the export and re-checked. 17 hint-bubble lines and the long
  help bars shortened (script/fixed.json). Whole script in script/OMG_script.xlsx (2,864 lines, 105 picture labels).
- Pictures: 36 sheets re-lettered in English (tools/pics.py, script/pictures.json): title (copyright + "Translation
  by shadwolf-labs"), all menus, pause menu, Config, Stage Select, map legend, STAGE CLEAR, stage and realm
  banners, realm captions. Seen in game: title (captures/v1, after the halo fix), menus/Config/pause/legend
  (t7-t10), stage banner "Guiding Path / Stage I" (v2).
- Voice subtitles: 789 voice clips have no text (687 stage remarks, 47 pause/costume/give-up reactions, 48 title
  calls - not subtitled - and 7 unused/blips). Our own code (tools/voicesubs.py, a new program segment) draws the
  English with the game's own text renderer while a clip plays: proven in game on a test line (captures/v5, v8).
- Voice subtitles translated (script/voices/v1-v3.json, 688 shown, 46 grunts without) and seen in game on the
  stage remarks ("Aren't you thirsty?", "Yeah!" ... captures/v10).
- Ending staff roll: English labels on black boxes ride over every Japanese job title, company and cast name
  (and the copyright card), drawn by the game; seen in PCSX2 from start to end (captures/m1), game continues after.
- Encyclopedia and Costume screens checked (captures/c1, c2): all English after adding 4 program strings the
  scan had missed (通常 Normal, プロローグ Prologue, 待機 Idle, 予兆 Omen: elftext.EXTRA, ids appended).
- FIXED A CRASH: the Machines encyclopedia (and any later stage using those machines) crashed to the PS2 menu.
  One object name filled its whole field and our build overwrote the next model's code; names are now capped.
  Found by turning on the game's log in our emulator copy and bisecting builds (OMG_SKIP=evt/dat/elfstr).
- Voice subtitles now sit on a snug black box (they overlapped the game's tutorial hint window): DECISIONS #19.
- Memory card: all messages fit after narrowing their first row (they follow "MEMORY CARD slot 1");
  format + save + slot description ("Guiding Path: Entrance") seen in game (captures/c3, c4).
- Speech re-check done: 274 unsure clips (models disagree or helper doubted) heard by 4 models - large-v3,
  large-v2, anime-whisper (anime-trained; CTranslate2 copy downloaded into work/asr/models) and kotoba-whisper
  (table: work/asr/voices/rehear.tsv, tools/voice_rehear.py). Almost all confirmed the English. Changed 3:
  Urd "Spirits of thunder!" -> "Spirits of fire!" (all 4 hear 火), Keiichi "Yeah, yeah." -> "Hey, hey...",
  Mara "Her Ladyship" -> "Lady Hild" (ヒルド様).
Learned
- The event box ('w04) only shows 2 rows; the 'w01 window 3. Dialogue gets 1 extra px per letter from the game.
- Program strings must stay in place (code reaches them via $gp), so their English is byte-limited.
- Save states don't survive a rebuild (black screen): always test a new disc from a cold boot.
- Draw layers: higher number = in front (0x524 is the top).
- ids.json's ctx names only the first of identical lines: use the EVT message records for "which clips have text".
Didn't work
- Japanese prefix codes went through the '!'/"'" alias and printed "'w04" on screen - fixed (prefix kept raw).
- Subtitle layers 0x518 (under the event box) and 0x10 (behind portraits) - now 0x524.
- Title calls (AN*) never played on the title screen in our runs: not needed (they get no subtitles).
- anime-whisper / kotoba-whisper crashed silently in Faster-Whisper-XXL (exit 139): their settings name layers
  the slimmed-down models don't have; fixed in our copies (NOTES.md "Speech models").
- Playing stage 1 by script works (stick = hold:LUp etc.) but steering through 3D puzzles blind is slow:
  later stages are better checked in the user's own play-through.
- Automatic glossary check over the whole script: no real inconsistencies (hits were "you"/"my sisters" forms).
Next
- Minor, for the user's review: a character's shoe can cover the end of a voice subtitle when they walk to the
  very bottom of the screen (captures/v10 cur_004). The game draws 3D models after all 2D text; fixing it would
  mean deep engine changes, so left as is unless the user minds.
- Check the pause reactions (VS clips) in game.
- In-game checks still open: STAGE CLEAR banner, realm select, notes, Machines detail pages (none unlocked
  yet), and play through later stages (the object-name crash shows untested screens can hide real bugs).
- Real-PS2 safety checks (our program segment + movie hook: same method as Gunbuster).
- Then: review with the user (REVIEW_LOG.md, at most two scenes per viewing, cutscenes first).

## 2026-12-20 (night) - every map visited, a memory crash fixed, release prepared (NOT published)
Finished
- Map tour (tools/tour.py): every stage of every realm (98 maps) entered by a test jump and played for ~30 s,
  emulator log checked for bad reads. The same tour on the original disc for comparison (OMG_TOUR=orig).
- FIXED A CRASH: Area 2A stage 3 ran out of memory (disc read buffer could not be allocated) because our
  subtitle code (67 KB) came out of the game's memory pool. The program stack has 768 KB and uses ~4.4 KB, so
  our block now comes out of the stack; the pool is the original size again (DECISIONS #20, NOTES.md).
- Re-tour on the fixed disc: all 83 directly reachable maps OK. 15 story maps crash after the test jump on the
  ORIGINAL disc too (they need a picture an earlier scene loads), so they can't be reached that way; their
  lines up to that point show fine.
- Normal session (cold boot, continue, stage 1, walking, pause): zero bad reads in the log.
- Seen in game: pause reactions subtitled ("Break time.", "Hold on, time out."), notes/pause screen, Config,
  encyclopedia list + detail ("Normal"), many stage remarks, story scenes in all areas.
- Release prepared locally: tools/release.py (from Gunbuster) -> work/release/Aa.Megami-sama.English.v1.0.xdelta
  (77 MB) + README.txt. Checked twice: our decoder AND Delta Patcher 3.1.6 turn the Redump image into a disc
  identical to test_j.iso (MD5 5e274d0d...). README.md with 8 screenshots (screenshots/), .gitignore.
- Git repository created locally and committed as shadwolf-labs. NOT pushed, no GitHub release made.
- README "Building from source" proven: a fresh clone + the Redump image, following the 5 steps, builds a
  test_j.iso identical to ours (MD5 5e274d0d...).
Learned
- PCSX2 sometimes faults on a hardware timer read right after loading a save state (pc 0x1E6A28 addr
  0x10001010): an emulator artifact - the same maps pass on a retry.
- In a stage, Select opens the pause menu (Start does nothing there).
Didn't work
- The long background tour was stopped once by Claude Code when the PC ran low on memory (other projects'
  jobs were using it); resumed in short batches.
Next (needs you)
- Your quick review, then say "release": I push to GitHub and make the v1.0 release with the patch.
- Optional: the 3D-shoe-over-subtitle note (Known limitations in README) - say if you want it gone.

## 2026-12-20 - v1.0 RELEASED
- The user reviewed the game in PCSX2 ("It looks great!"), kept the shoe-over-subtitle note, and said release.
- Pushed to https://github.com/shadwolf-labs/ohmygoddess-ps2-en (main) and published release v1.0 with
  Aa.Megami-sama.English.v1.0.xdelta (77,089,342 bytes, SHA-256 8ffd5a96...) + README.txt; upload checked.
- Next: reports from players (Issues); a real-PS2 test by the user if possible; Limited Edition patch if found.

## For the user (nothing blocking)
- Limited Edition SLPS-25742 image, if found: a second patch is possible later.

## 2026-12-20 - clean-up after v1.0
- Deleted (user's OK): work/asr/models (anime + kotoba speech models, 2.9 GB), captures/pcsx2/sstates (old save
  states, 1.2 GB), all test screenshot folders in captures/ (1.3 GB). Freed ~5.4 GB.
- Kept on purpose for a possible 1.1: work/disc, work/unpacked, work/build, work/audio etc. (rebuildable from the
  .iso), the PCSX2 copy, out/ghidra. Speech models must be downloaded again if new voice checks are needed.
- Keep: the original .iso, test_j.iso (= the patched release disc), work/release (the patch), script/ (incl.
  OMG_script.xlsx), tools/, docs, screenshots/, the PCSX2 copy itself (captures/pcsx2 without sstates).
