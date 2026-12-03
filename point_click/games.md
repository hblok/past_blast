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
