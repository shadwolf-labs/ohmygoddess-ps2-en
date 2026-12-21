# Translation brief - for helpers and for reference

Game: *Aa Megami-sama* (Ah! My Goddess, PS2, Marvelous Interactive 2007, developer SHADE): an original story
with the anime's cast. Hild (in a child's body) and Mara trick Keiichi, Belldandy, Urd and Skuld into a trip to
a forgotten island, whose lady, the Spirit of the Silver Watch, is breaking down. The island steals people's
memories; Keiichi uses his "Mechanism Circle" to swap the "mechanism elements" (Conditions and Actions) of
the island's living gadgets, the Machines, and the goddesses help with their magic (Belldandy: whirlwind,
Urd: lightning, Skuld: water). A light, warm comedy with some drama, like the TV series.
Work folder: the project folder (this repository).

**Only write your own `script\en\NNN.json` file(s)** (NNN = your batch numbers). No emulators, no disc builds,
don't edit tools, the glossary or any other file. Don't touch other project folders.

## Input
`script\batches\NNN.tsv`: id, context, max, Japanese (" / " = a line break in the Japanese; you don't keep it,
except after a header, see below).
- S ids = scene dialogue, in story order. Context "A00M MA00010HI voice A00010HI": scene file, message id
  (the last two letters are the SPEAKER code: docs\GLOSSARY.md "People"), voice clip.
- D ids = data text: tutorials (DATCNSTS), hint notes (STR_NOTES), system / help bars (STR_SYSS, STR_HLPS),
  memory card messages (MCARDS).
- F ids = names in fixed fields: object names (PCHRS), save descriptions (STR_MCSVS).
- P ids = text inside the program: the encyclopedia (Machines, characters), chapter captions, memory names,
  short labels. "max" = the most BYTES (= letters, spaces and punctuation) your English may have.

## Output
`script\en\NNN.json`, UTF-8 JSON object: `"_notes": "one line: what this batch covers"`, then
`"ID": "English"` for **every** id of the batch. Escape `"` as `\"`. If the file exists, keep its entries.
- Do NOT write line breaks: the game's box is wrapped by our build. Exceptions: keep a break right after a
  header such as `#8558[Moving]#8888\n` (write `\n` in the JSON string there), and in F/P texts whose Japanese
  has breaks you may leave them out too (the build wraps).
- Song lyrics (if any): write `null` and say so in your report.

## Codes: copy them exactly, in the same order (the checker compares them)
- `#8558` ... `#8888`, `#8585`, `#8855` colour on / back to normal: keep each, translate the text between.
  【#8855ひらく#8888】 -> `[#8855Open#8888]`.
- `\t00` ... `\t16` (written `\t` + 2 digits in the TSV) = a controller button icon. Keep it exactly and write it
  where the button is named: "\t15を動かして歩いてみよう" -> "Move \t15 to walk around." In the JSON write it
  as `\t15` (backslash t, the JSON tab escape).
- `^1` and similar (rare): keep.

## Fit (checked by `python -X utf8 -I tools\fit.py script\en\NNN.json`; run it and fix every problem)
- Plain ASCII only: A-Z a-z 0-9 space . , ' " ! ? - : ( ) [ ] & / *. No curly quotes, no em dash, no "…"
  character (write "..."), no accents, no full-width characters. 「」『』 = " ", 【】 = [ ], ～ drop.
- Never use these (the game reads them as codes): # (except in the colour codes) < > ; | ^ ` ~ { } \ @ $ % _
- Dialogue (S): most scenes use the event box, which shows only 2 rows (about 45 + 40 letters, ~85 in all);
  some lines (Keiichi's thoughts / hints) use a window with 3 rows. fit.py knows which: if it says
  "too long: 3 rows (max 2)", rephrase shorter. Keep the English about as long as needed, not longer.
- D: about as many rows as the Japanese (one more at most).
- F/P with a "max": count bytes; abbreviate if needed (Machine names in object fields: 15 letters).

## Style
- Natural, lively English like a good anime subtitle track (the TV series' English). Keep each voice:
  Keiichi kind, a bit hapless; Belldandy gentle and polite ("Keiichi", never "Keiichi-san"); Urd teasing,
  worldly; Skuld bratty, proud of her inventions, adores her sister ("Big Sis" = お姉さま for Belldandy);
  Peorth haughty and flirty; Hild playful and sly (calls Mara "Mara-chan"); Mara blustering, easily cowed;
  the Spirit of the Silver Watch elegant, old-fashioned ("my dear", "I daresay").
- ！！ = "!!", ！？ = "!?", …… = "...", ー stretched words = "Ahhh", "Nooo". Keep stammers ("W-what?").
- -さん -くん -ちゃん: drop, except "Mara-chan". Machine names with くん/さん: English names (see glossary or make
  a short, cute English name; list new ones in your report).
- Names and terms: docs\GLOSSARY.md. A name not in the glossary: romanize simply and list it in your report.
- The tutorials talk to the player ("Try ..."): short imperatives. Notes start with "・" = write "- ".

## When done
Run fit.py until it reports 0 problems. Report briefly: batches done, ids translated, new names, lines you
were unsure of (id, Japanese, your choice), and anything odd.
