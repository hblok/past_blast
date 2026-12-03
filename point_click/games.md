# Interface families and games

Tags: `[web]` read in a source below, `[mem]` from memory, not verified, `[seen]` observed by us (none yet).

## Families

| Family | Games | Idea | Tag |
|---|---|---|---|
| Typed parser | King's Quest 1-4, early Sierra, Maniac Mansion (C64 keeps hidden parser) | Type commands; vocabulary guessing is part of the game | [web] |
| Verb list, click-built sentence | Maniac Mansion (15 verbs), Zak, Monkey Island 1 (9 verbs + icon inventory), Fate of Atlantis, Day of the Tentacle | Pick verb, then object(s); a sentence line shows it | [web] + our MI1 study |
| Icon bar with cursor modes | King's Quest V (first, 1990); then SCI1 games: Quest for Glory 1 VGA (1992), QfG3 (1992), QfG4 (1994), Space Quest 4/5, Gabriel Knight 1 | The action is a mode: pick walk / look / hand / talk, the cursor keeps it. Icon set varies per game (Larry zipper, SQ smell and taste) | KQ5, icon examples [web]; the other titles [mem] |
| Icon actions in a panel | Amiga titles (Das Erbe, BiFi Roll Action in Hollywood), Monkey Island SE on iPad | Verbs shown as pictures | [web] |
| Body-part cursor | Full Throttle, Curse of Monkey Island, Gemini Rue | Eye, hand, mouth chosen on a click or hold | [web] |
| Two actions | Secret Files, Lost Horizon, Deponia | Look and Interact only | [web] |
| One context-sensitive cursor | Broken Sword 1, Legend of Kyrandia, Space Quest V (page's grouping) | Cursor shape shows what a click does; no verb choice | [web] |
| No verbs | Machinarium, Samorost, Botanicula, Myst, Putt-Putt, Pajama Sam | Click it and see | [mem] |

Trend: 15 verbs, then 9, then 3, then 1-2; one designer argues the simpler interfaces remove "mouth puzzles" (picking the right verb) [web]. No source says which interface suits children best: our own question.

## Study order (user's choice, 2026-12-03)
1. **Quest for Glory 3** (user owns a copy, not found on this machine yet; the icon bar plus a character-class game). Also QfG4 as the later refinement. Keep in mind QfG1 and 2 had a parser as well [web: PC Gamer].
2. **King's Quest V**: the origin of the icon bar.
3. One single-cursor game (Kyrandia or Broken Sword; both run in ScummVM).
4. A children's game: Pajama Sam (or Putt-Putt).
5. Back to the verb list for comparison: Monkey Island 1 (done), DOTT.

## Screenshots gathered (2026-12-03, Wikipedia, local only)
12 of 22 games had a screenshot file on the page: kq5, qfg1vga, qfg3, qfg4, gk1, atlantis, dott, fullthrottle, mi3, bs1, simon, myst (the Myst one is realMyst, not the original). No file found for: kq1, sq4, maniac, mi1, kyrandia, pajamasam, puttputt, machinarium, samorost, botanicula (the script only matches names containing screen/gameplay/interface/shot; may need other files or sources).
- [seen] The Wikipedia shots show **little of the interface**. KQ5 shows the icon bar (always visible at the top: walk, eye, hand, talk, item, ...). The QfG3 shot has no icon bar at all (it is hidden until the cursor goes to the top edge [mem]); QfG4 shows a dialogue box only; the Broken Sword shot shows no cursor.
- So for the UX study we need **our own screenshots** with the interface in view (icon bar shown, cursor in each mode, inventory, dialogue choices). That means running the games, starting with QfG3 once the data is found.

## Cut-outs gathered (2026-12-03, local only, `screenshots/cutouts/`; sources in `../cutouts_sources.tsv`)
Private study copies: the repo is public, so images and `sources_raw/` (manual PDFs, fan-page files) stay untracked. Publication question is open.
- **KQ5 manual** (pp. 20-25): the full icon bar (walk, travel, look, action, talk, item, inventory, save/restore, stop, speed slider, help) and the five cursor shapes (walk, travel, look, action hand, talk mouth). The bar opens at the top of the screen; Tab cycles icons in keyboard mode [web: manual].
- **QfG3**: the day and night icon bar (walk, eye, hand, mouth, special action, magic, item, inventory, system, help), the Special Action bar (run, sneak, sleep, character, hourglass, ?). Hidden until the cursor reaches the top edge. The "?" icon explains the others when passed over them [web: manual].
- **QfG5 (1998)**: the icons are down to **Eye and Hand** in a border, plus a belt of items (keys 1-9) and a pop-up label on hover [web: manual]. The Sierra line goes: 6+ icons in 1990 to two in 1998.
- **Our own** verb-panel captures of MI1 and Zak (V2, a different verb set: Push Pull Give Open Close Read Walk to Pick up What is Use Put on Take off Turn on Turn off).
- Manuals for QfG1, QfG4, SQ4, KQ6 and LSL6 are downloaded in `sources_raw/` but not yet mined (QfG1 p. 6 has its own special-action bar).
- **Steam store screenshots** (145 downloaded for 18 games, `screenshots/steam/`, local; crops in `cutouts/steam_*.png`). Only some show the interface:
  - Verb list: Fate of Atlantis (nine verbs + inventory, status line on top), Simon the Sorcerer 25th (twelve verbs: Walk to, Look at, Open, Move, Consume, Pick up, Close, Use, Talk to, Remove, Wear, Give), DOTT classic mode.
  - Icon bars: Gabriel Knight 1 (top bar always shown, inventory icons inside), KQ6 (bottom bar: inventory window, eye icon, ruby gem), Broken Sword 2 (inventory icons along the bottom edge), QfG5 (portrait, health/stamina/mana, belt 1-9, hand and latch icons; the compass, clock and speaking NPC's portrait on screen; the Eye shows up as a cursor over a looked-at object).
  - **Child game: Putt-Putt** keeps its inventory in a car dashboard along the bottom (gauges, horn, a pocket shows the dog): the interface is part of the character's world.
  - **Wordless: Machinarium** shows hints and wishes as picture thought bubbles over the scene; its other screenshots show no interface at all. Same for Samorost 1, Botanicula, Myst, Grim Fandango, Full Throttle Remastered, MI1 SE, Curse of Monkey Island and Pajama Sam (a store screenshot shows no UI, which is itself a note: the UI is hidden until needed).
  - No QfG3 or QfG4 in-game bar in the store shots.
- **YouTube longplay frames** (12-minute clips of six longplays, one frame per 10 s, `sources_raw/yt/<game>/frames/`; crops `cutouts/yt_*.png`; local only). Videos: QfG3 `cypkqZqvp3M` (DOS, Thief), QfG4 `AnoPmPxfXio`, Full Throttle `TsmLPns7KqE`, Broken Sword 1 `FoxJYK7vGpw`, Kyrandia 1 `qtdTvIPQSVA`, Pajama Sam 1 `T_nwZ2LduE4`.
  - **QfG3**: the real icon bar at the top (walk, eye, hand, mouth, special action, magic (star), inventory, ...). Conversation: "Ask About:" menu with a topic list; speech in a framed box with the speaker's portrait. All text.
  - **QfG4**: stone-tablet look: icon bar in stone, dialogue choices as a text list on a stone slab ("Greet Burgomeister / Tell About Yourself / Say Goodbye / Make Thief Sign / Enough Already"), all narration in stone boxes. The most text-heavy of the set.
  - **Full Throttle**: the verb coin appears over the thing you click on: skull (look/talk), fist, boot, with a ribbon naming the object ("Bartender"). A big skull holds the inventory in its mouth. No words except the object name. [seen; which icon is which verb: [mem]]
  - **Broken Sword 1**: conversation topics are **pictures** (a thumbs-up, a face) in a strip with left/right arrows and a counter ("1 of 2", "1 of 5"). The nearest thing to a wordless dialogue menu in the set.
  - **Kyrandia 1**: no verbs at all. A bottom panel with a one-line status text that names what the cursor is over ("Brandon's home", "Apple placed."), an OPTIONS button, and a grid of ten inventory slots. The options screen has Voice / Text toggles.
  - **Pajama Sam**: no persistent interface at all. The cursor does the work: a yellow starburst over a hotspot you can act on, arrows (with an object) at an edge that leads to another screen.
- Gaps now: the Broken Sword and Full Throttle cursor shapes in the world, Machinarium's inventory and hint button, Putt-Putt and Pajama Sam menus, a single-cursor game's cursor states (Kyrandia, BS1 pointer changes), and verb-coin close-ups. Longplay clips at other time ranges will have them.

## Questions per game (the UX template)
- What are the actions and how many; is the choice visible, or hidden (right-click, cycling)?
- How many clicks for pick up, use on, give, talk; what does the player see while it is pending?
- What does the interface say without words (icon shapes, cursor change, highlight)?
- How are inventory, dialogue and saving shown?
- Where could a child get stuck (wrong verb, pixel hunt, dead ends)?

## Sources
- [A look at Adventure Game GUIs (stum.de, 2013)](https://stum.de/2013/01/30/a-look-at-adventure-game-guis/): per-game interface types, no years.
- [What's the best user interface for adventure games? (Adventure Game Hotspot)](https://adventuregamehotspot.com/feature/2003/whats-the-best-user-interface-for-adventure-games): Sierra icon bar by Roberta Williams for King's Quest V; LucasArts 15 to 9 verbs.
- [SCI wiki](https://sciwiki.sierrahelp.com/index.php/SCI): SCI1 dropped the parser and introduced the icon system; the interface is implemented in each game's scripts, not in the interpreter.
- Further reading found but not opened: PC Gamer on Maniac Mansion's verb interface, Strange Horizons "Searching under the rug", Game Developer "Pointing and clicking in the age of touching".
