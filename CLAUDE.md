# Oh My Goddess PS2 translation - project guide

English fan translation of the Japanese PS2 game *Aa Megami-sama* (ああっ女神さまっ, Marvelous Interactive 2007,
developer SHADE, SLPS-25743, a DVD-5): an original puzzle-adventure story with the *Ah! My Goddess* cast
(Keiichi, Belldandy, Urd, Skuld, Hild, Mara ...). Translation only, not a port: it stays a PS2 game, released as
an xdelta patch. Done the same way as the finished projects in `D:\claude\` (Gunbuster PS2 is the closest: same
developer, older engine; also Yamato PS2 1-4, Harlock PS2, Gatchaman PS2). Do NOT modify those projects; copy
what we need (tools/from_gunbuster holds Gunbuster's game tools for reference).

## The user
- Not a programmer. Plain English, explain any jargon. Short reports; say clearly what you need from them.
- Decisions: the options, what each means for the game, and a recommendation with reasons.
- When they must do something: one step at a time, wait for them to confirm.
- Never claim something works without proof (screenshots, test runs, memory checks); say what is a guess.
- Ask before anything that can't be undone (deleting, pushing to GitHub, publishing), and before downloading or
  installing new programs. Exception: once a new test disc is confirmed good, the older one it replaces may go.

## Ground rules
- Never modify, move or rename the .iso. Work on copies; one test disc, rebuilt in place: test_j.iso.
- Only translation-related changes. Must work on a real PS2 (burned DVD and usual loaders): no emulator-only
  tricks; respect PS2 memory, timing and disc-reading limits.
- Names: the English release of the 2005 TV anime (Keiichi Morisato, Belldandy, Urd, Skuld, Peorth, Hild, Lind,
  Mara ...); one name per thing everywhere, in docs/GLOSSARY.md; ask the user before settling an unclear one.
- Subtitle all voiced speech that has no on-screen text (not songs); no theme-song title card. Don't move
  subtitles; black box behind ours if they overlap the game's text. Staff credits burned into the movie:
  English on a black box. Subtitles inside the TV-safe area.
- Title screen: keep the logo art; add "Translation by shadwolf-labs" (user, 2026-12-20). Reviews: at most two
  scenes per viewing, a group's pending fixes reviewed together, jumps/states per scene, cutscenes first,
  feedback in REVIEW_LOG.md.
- Whole script in script/OMG_script.xlsx (Japanese, English, where used) - not in git (game text).
- PCSX2 automation stays invisible: hidden desktop "omg_capture", screenshots of the emulator window only,
  never take focus. Use only the private copy in captures\pcsx2 (PINE port 28133). Never touch
  D:\pcsx2-v2.0.2-windows-x64-Qt, the user's PCSX2 settings in Documents, or other projects' PCSX2 copies.
- Speech recognition: at most ONE Whisper model running for this project at a time (another project may run
  its own meanwhile). Lines we're unsure of: run several models one after another, incl. an anime-trained one.
- Git: NOT used until the translation is finished; then init, commit and push as shadwolf-labs,
  344594856+shadwolf-labs@users.noreply.github.com. Never commit game data or anything extracted.
- Release: xdelta patch against the Redump image (SLPS-25743, CRC32 E3CC3D61; the reprint SLPS-25894 is the same
  image; the Limited Edition SLPS-25742 is a different image), repo https://github.com/shadwolf-labs/ohmygoddess-ps2-en,
  README with title-screen screenshots, v1.0 - only when the user says the game is done.

## Every task
- At the end of every task, update docs/progress.md (finished, learned, didn't work, next step) without being asked.
- Working unattended: don't stop to ask. Take the option most consistent with docs/PLAN.md and the user's
  decisions (earlier projects' carry over unless they say otherwise), log it in docs/DECISIONS.md with how to
  reverse it, note anything only the user can decide in docs/progress.md, and move on.

## Folder layout
- `NOTES.md` technical findings (formats, addresses). Read first. `docs/PLAN.md` milestones + open decisions;
  `docs/progress.md`; `docs/DECISIONS.md`; `docs/GLOSSARY.md`; `docs/translation_brief.md`; `REVIEW_LOG.md`.
- `tools/` our tools (Python 3): game.py (names the disc), pk.py (compression), archive.py, unpack.py, cache.py
  (CACHE0/1), dattext.py / elftext.py (text), export.py, fit.py, texttable.py, font.py, elfpatch.py, build.py,
  run.py (invisible PCSX2 runs). `tools/ps2/` game-independent PS2 tools, `tools/capture/` hidden desktop,
  `tools/re/` Ghidra scripts (Ghidra + JDK from D:\claude\Headhunter\headhunter-enhanced\devtools, read-only).
- Not in git: `work/` (disc files, unpacked archives, builds), `captures/` (PCSX2 copy, screenshots, states),
  `out/` (Ghidra), test discs.
- Python: `python -X utf8 -I tools/X.py`; tools that need Pillow or numpy run without `-I`.
