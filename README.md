# Ah! My Goddess (PlayStation 2): English Translation

This is an English fan translation of *Aa Megami-sama* (ああっ女神さまっ, Marvelous Interactive 2007, developer
SHADE, SLPS-25743) for the Sony PlayStation 2, by **shadwolf-labs**. The game is an original puzzle adventure
with the *Ah! My Goddess* cast. Keiichi, Belldandy, Urd and Skuld are drawn to a mysterious island where time
has gone wrong. They travel the Guiding Path through its realms, using machines and goddess magic to solve
puzzles, while Hild and Mara scheme in the background.

**Also known as:** Oh My Goddess!, Aa! Megami-sama. **Platform:** PlayStation 2 (PS2).

**Current version: 1.0** (20 December 2026). Download it from [Releases](../../releases/latest).

## Screenshots

![Title screen](screenshots/title.png)
![Main menu](screenshots/menu.png)
![Dialogue](screenshots/dialogue.png)
![Dialogue with Skuld and Urd](screenshots/dialogue2.png)
![A subtitled voice line on a stage](screenshots/voice_subtitle.png)
![Pause menu and notes](screenshots/pause.png)
![Encyclopedia](screenshots/encyclopedia.png)
![Ending staff roll](screenshots/credits.png)

## Translated

- All story dialogue: about 2,100 scene lines.
- All game text, about 1,000 more strings:
  - names and menus, options and the help bars
  - save and load messages, memory card messages
  - stage hints and tutorials
  - the encyclopedia: characters, machines and memories
  - costumes and object names
- Pictures: the title screen, all menus, the pause menu and notes, Config, Stage Select, the map legend,
  STAGE CLEAR, and the stage and realm banners and captions.
- Voice lines that play with no text on screen are subtitled while they play, on a black box: the remarks
  your companions make on the stages, and the reactions when you pause, change costume or give up.
- Ending staff roll: English job titles, companies and cast names on black boxes over the Japanese, moving
  with the roll, and the copyright card.
- "Translation by shadwolf-labs" on the title screen.

Names follow the English release of the 2005 TV anime *Ah! My Goddess*: Keiichi Morisato, Belldandy, Urd,
Skuld, Peorth, Hild, Mara, Lind, Chihiro Fujimi, Toraichi Tamiya, Hikozaemon Otaki, Sora Hasegawa, Megumi
Morisato and Banpei, as well as Nekomi Tech and the Auto Club.

## Patching

The patch applies to the Redump image of the game. The reprint (SLPS-25894) is the same image, so it works
for that too.

| Your copy (Redump) | Patch |
|---|---|
| `Aa Megami-sama (Japan).iso` | `Aa.Megami-sama.English.v1.0.xdelta` |

Apply it to the `.iso` with [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher) or another xdelta
patcher. The patcher refuses a file that is not the right image.

Checksums of the `.iso` before patching (Redump):

| Size | CRC32 | MD5 | SHA-1 |
|---|---|---|---|
| 1,372,618,752 | E3CC3D61 | c31ea4946dc857b1c86378df29578de0 | cd80a83d6af3a4de5ac806c96511431f8634d8c0 |

The patched image is about 100 MB bigger than the original, because some files grew and were moved to the
end of the disc. It still fits a single-layer DVD. For the checksums of the patched image, see the release's
`README.txt`.

The Limited Edition (SLPS-25742) is a different image, and this patch does not apply to it.

The patched game is meant to run on a real PlayStation 2, burned to a disc or through the usual loaders. It was
tested in PCSX2.

## Known limitations

- The *Aa Megami-sama* logo on the title screen is left as it is, as in the original artwork. The English
  title "Ah! My Goddess" is already printed under it.
- Songs, grunts and the characters calling out the game's title are not subtitled.
- Some voice lines were transcribed by speech recognition and then checked by hand, with several models,
  including one trained on anime. A few short or noisy clips are best readings.
- When a character walks to the very bottom of the screen, their 3D model can cover part of a voice subtitle.
  The game draws 3D models after all 2D text.

Reports are welcome in [Issues](../../issues).

## Building from source

The tools in [`tools/`](tools/) rebuild the translation from your own copy of the game. They need Python 3,
Pillow and numpy, on Windows (the picture lettering uses the Windows fonts Bahnschrift and Segoe UI). This
repository contains no game data.

1. Put the Redump `.iso` in the project folder under the name given in [`tools/game.py`](tools/game.py).
2. Extract the disc files to `work/disc` with
   `python -I tools/ps2/disc_extract.py "Aa Megami-sama (Japan).iso" work/disc`.
3. Unpack the archives with `python -X utf8 -I tools/unpack.py`.
4. Run `python -X utf8 tools/build.py`. It builds `test_j.iso`.
5. Run `python -X utf8 tools/release.py v1.0`. It makes the patch in `work/release/`.

[`NOTES.md`](NOTES.md) lists this game's formats and addresses.

## Credits

- Translation and hacking: shadwolf-labs.
- Staff-roll font: DejaVu (see `tools/from_ps1/fonts/LICENSE_DEJAVU`).
- *Aa Megami-sama* © Kosuke Fujishima / Kodansha / "Goddess Relief Office" Branch; game © 2007 Marvelous
  Interactive Inc.

This is an unofficial fan project, not affiliated with the rights holders. Please own the original game.

## Version history

- **1.0** (2026-12-20): first release.
