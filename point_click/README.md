# Point-and-click interface studies

Started 2026-12-03. Purpose: understand how classic adventure games let the player act (verb lists, icon bars, cursor modes, one context cursor, no verbs) and what that means for `/repos/runes_in_the_snow` (no text, ages 7-12). Possibly becomes a public article later. Engine-level work on individual games lives in their own repos (`/repos/monkey_island_1`, `/repos/day_of_the_tentacle`, `/repos/zak_mckracken`); this directory is about the UX.

| File | What |
|---|---|
| [games.md](games.md) | Interface families, the games to study per family, study order, sources |
| [screenshots/](screenshots/) | Existing screenshots per game (`<id>_<n>.<ext>`); [sources.tsv](screenshots/sources.tsv) records family, file title, page, license |
| [fetch_wikipedia_screens.py](fetch_wikipedia_screens.py) | Fetches the Wikipedia screenshots listed in the script (standard thumbnail width, throttle-safe) |
| [../plans/next_games.md](../plans/next_games.md) | Where this track is announced (update 2026-12-03) |
| [../plans/scumm_games.md](../plans/scumm_games.md) | SCUMM engine lessons, incl. MI1 verb panel details |
| [/repos/monkey_island_1/plans/ui_layout.md](/repos/monkey_island_1/plans/ui_layout.md) | The MI1 verb panel read from scripts |

## Rules
- **`hblok/past_blast` is a public repo.** The downloaded screenshots in `screenshots/` are fair-use files and stay **untracked** (local only; `sources.tsv` and the script are committed so they can be re-fetched). Do not `git add` the images. Our own screenshots for a public article need the user's decision on where they live.
- Screenshots from Wikipedia are non-free (fair use) files: fine for this private study, **not** for a public article. For a publication, take our own screenshots from owned copies (ScummVM, `--screenshot` or the F-key) and credit the games.
- Game data files go in `vendor/` of whichever repo runs them, never committed.
- Mark each claim `[web: source]`, `[mem]` (from memory, unverified) or `[seen]` (observed in a screenshot or by playing).
