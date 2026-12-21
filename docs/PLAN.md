# Plan - Oh My Goddess PS2 English translation

Same way as the finished projects (Gunbuster, Yamato PS2, Harlock, Gatchaman): xdelta patch against the Redump
image, English text in the game's own font, subtitles for voiced speech without on-screen text.

## Milestones
1. Set-up and survey - DONE (2026-12-20): disc checked against Redump, compression cracked, archives and cache
   bundles read and rebuilt identically, text survey, PCSX2 private copy (boots, invisible), Ghidra export.
2. English in game - DONE (2026-12-20): English letters in the dialogue box, proportional widths (program
   patch), '!' and "'" through spare glyphs.
3. Text tools - DONE: export (script/ids.json, batches), fit check (box sizes measured), build for EVT + DAT +
   program strings + font + program patch + cache bundles.
4. Translation of all text - IN PROGRESS (helpers in 19 batches, docs/translation_brief.md); then a speaker /
   consistency pass.
5. Whole-game test: build test_j.iso, scene jumps, check every window type (event box, 'w01 window, tutorials,
   notes, encyclopedia, memory card), fix overflow. Script spreadsheet script/OMG_script.xlsx.
6. Pictures: title credit "Translation by shadwolf-labs", menus (はじめから / コンフィグ, pause menu), area names,
   map legend, other Japanese textures (survey all ~1,300 SGTX).
7. Voices without text: 83 clips (VS / AN / DL ...) - find where they play; subtitle where needed (Whisper,
   one model at a time; unsure lines through several models incl. an anime-trained one).
8. Ending movie: English job titles on black boxes over the staff roll (names already in romaji).
9. Review with the user (REVIEW_LOG.md), fixes, real-PS2 check, release (only when the user says done).

## Open decisions (for the user)
- (later) Limited Edition SLPS-25742: a second patch if the user finds that image.
