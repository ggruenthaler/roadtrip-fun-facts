# Roadtrip-Karten — brief for the next Claude

You are picking up a finished, loved, working thing. Your job is to keep it that way while changing as little as the request needs. Read this once, then read `src/template.html`.

## What it is

A gift. One phone web page for an older German couple driving Seattle → British Columbia → Alaska Highway → Alaska → Yukon, 17 May – 20 June 2027, 21 driving legs, ~6,400 km. The passenger reads a short curious fact aloud every 5–10 km. 984 cards. GPS finds the card for where they are. Works without signal. English (default) or German, switchable in the settings and on the start screen. Sibling project in the same style: `ggruenthaler/klassik-hitster`.

The owner (their son, German, writes short messages, often several in a row, decides fast) cares about three things: the **facts**, the **art**, and that it is **simple**. He is not a developer by trade but reads code-adjacent explanations happily.

## The vibe (this is the part to protect)

- **A handmade postcard, not an app.** Paper background, handwriting font (Caveat) for everything, watercolour landscape on top, one thing per screen. No chrome, no menus, no badges, no emojis (inline stroke SVG icons only).
- **Quiet and dry.** Like a well-travelled friend in the passenger seat. Never quiz-show, never cute.
- **One screen, no scrolling to read a card.** `fit()` enforces this. The buttons never move.
- **The art is alive but calm.** One motif per leg; mountains, trees and clouds vary slightly per card; mood follows the real sun (morning / day / evening / night).

Things the owner has explicitly said — treat as law:
- "Mir gefällt die Schrift, das grundsätzliche Feeling" → do not swap the font or centred text by default.
- "I don't want a generally new layout, I just don't want to scroll" → fix problems inside the existing layout. A redesign was tried and rejected within minutes.
- He picked palette "A · Gletscherblau" from three options. He likes being shown 2–3 options for visual decisions, then choosing.
- He chose the round icon.

## Card voice (for writing or editing facts)

Reader: the father. Widely travelled, ran businesses, has lived a lot. He likes real stories: founders, deals, flops, odd decisions, personalities, niche knowledge about places and brands. Little science, few animals (currently ~5%).

- German, "ihr" form where address is needed. 2–4 short sentences, ≤ ~260 characters. Title 2–6 words, unique.
- Dry, concrete, one surprising turn. End on the fact, not on a comment about it. No exclamation marks, no puns, no questions to the reader.
- German/Swiss/Austrian links are gold (Weyerhäuser, Astor, Steller, Shopify's founder, the Swiss bush pilot at Muncho Lake).
- Legends are marked with „soll" / „angeblich". No politics verdicts, no national clichés, nothing grim.
- **Accuracy.** Cards were written from model knowledge. In December 2026 all 984 had a fact check: 36 in depth against sources, 948 in a quick "generally true" pass; 29 + 15 were corrected. The quick pass is not proof, so a single year or figure can still be off. If asked to add cards: verify, or leave out. Never invent a year or a figure.

English versions: same voice, "you" where address is needed, same length limits.

Categories: `b` Geschäft & Geld, `k` Köpfe, `o` Orte, `a` Land & Leute, `g` Goldrausch, `s` Die Straße, `n` Tierwelt, `c` Kaffeepause (Tim Hortons).

## How it is built

The repo root is what GitHub Pages serves (under `/roadtrip-fun-facts/`, so every URL is relative): `index.html` (everything in one file, ~610 KB, font embedded), `sw.js` and `manifest.webmanifest` (both generated), `icon.png` (180, apple-touch-icon), `icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `README.md`.

**Never edit `index.html` by hand. It is generated.**

```
src/template.html   CSS + HTML + JS, with placeholders /*CARDS*/ /*LEGS*/ /*FONT*/ /*CAT*/ /*N*/
src/build.py        merges cards, places unpinned ones, fills the template → ../index.html, ../sw.js, ../manifest.webmanifest
src/cards/*.txt     one card per line:  km|category|Titel|Text|Title|Text     ("L<n>" opens leg n)
                    German title/text, then English; without the last two fields English falls back to German
                    km = integer from leg start, or "~" = put me in the biggest gap of this leg
src/caveat.woff2    embedded font (SIL OFL)
src/icon.svg        source of icon.png / icon-192 / icon-512 (round, transparent corners)
src/icon-maskable.svg  full-bleed variant with safe-zone padding → icon-maskable-512.png
                    (rendered once with: rsvg-convert -w 512 -h 512 src/icon-maskable.svg -o icon-maskable-512.png)
src/tests/          shot.py (smoke + screenshots), swipetest.py (gestures, fit, frame times), langtest.py (language toggle), sheettest.py (bottom sheets, incl. swipe-down to close with real CDP touches),
                    offlinetest.py (service worker, offline, updates, slow network; local server under /roadtrip-fun-facts/),
                    followtest.py (alert toggle, following across reloads and page visibility, GPS errors; geolocation mocked),
                    darktest.py (dark appearance: night/day via Playwright clock, setting, reload, auto switch, contrast, blocked storage),
                    fonttest.py (font choice applies everywhere, preview buttons, first paint after reload, no horizontal overflow incl. a wide Georgia stand-in for Android's serif),
                    linkstest.py ("Where are we?" and the links row never half under the bar: sample of cards, all sizes/fonts/languages, following, resize, dark; reachable by scrolling),
                    sharetest.py (sharing: stubbed navigator.share gets exact title/text/url en+de, abort silent, fallback sheet links decoded, copy, four ways to close,
                    deep links #k=… incl. unknown/hashchange/offline/file://, button visible + contrast over every mood, swipe from the button; local server),
                    fontaudit.py (~4 min, run before a release, not on every change: every text node in 37 states × both fonts × en/de × light/dark has the chosen font,
                    and no visible text takes a glyph from a fallback font; every non-ASCII character of TX, place names, categories and all cards probed in both fonts)
```

Build: `python3 src/build.py` (prints card count and, per leg, count / biggest gap / average spacing; lists duplicate titles and longest texts per language, and the number of cards without English). Tests need Playwright with Chromium: `python3 src/tests/shot.py` must print `errors []`; `swipetest.py`, `langtest.py`, `sheettest.py`, `offlinetest.py`, `followtest.py`, `darktest.py`, `fonttest.py`, `linkstest.py` and `sharetest.py` must print `FAILS []`; before a release also `fontaudit.py` (`errors []` / `FAILS []`). Tests that check "pictures untouched" fix the clock (`pg.clock.set_fixed_time`): with the real clock the mood can step mid-test and a tap's `pointerdown` → `prep()` legitimately repaints the hidden neighbours. Run them from a scratch directory: they write screenshots into the current directory.

`build.py` also holds `LEGS` (date, km, waypoints `[name, lat, lon, km, englishName?]` — hand-placed, so along-route position can be off by a few km; the 5th element only where the English name differs) and `CAT` (category names, `de` and `en`).

**Language:** every visible string lives in `TX` (`de` and `en`) in `src/template.html`; elements with `data-t` get their text from it. A new string needs both. Stored as `roadtrip-sprache`, default `en`. `setLang()` re-renders in place (texts, leg list, current card, notice pill, status line, neighbour panes) and calls `fit()`; it never touches the pictures.

**Sheets:** "Choose a leg" and "Settings" are quiet text links under the card; "Settings" also sits on the start screen under the language line (`#optsHome`). Each opens a `<dialog class="sheet">` with `showModal()` as a bottom sheet (`openSheet(id, from)` / `closeSheet`; `SH` = the open one). The dialogs are body children right after `#card`, not inside it (`#card` is `display:none` on the start screen). While open: page scroll locked (`html.lock`), swipes and arrow keys ignored, focus inside, returns to the opening link (`shFrom`) on close. Without `showModal` the content opens inline below (under the card, or under the start screen) as before. Opening/closing must not call `fit()` or repaint pictures — `sheettest.py` checks that. **Swipe down to close** (all three sheets, incl. "Share"): a decorative grab handle (`.sheetGrab`, aria-hidden, absolute, pushes nothing) sits at the top; × stays the accessible close. Pointer Events on each dialog: from the header always, from `.sheetBody` only when it is at scrollTop 0; the sheet takes over only after 10 px, mostly downward (dy > 1.2·|dx|), so taps stay taps (`dragEnd` swallows the click after a real drag). It follows 1:1 (`translate3d` only, clamped at 0), backdrop opacity via `--shO`. Release: close if dragged > 28 % of the sheet height (unless flicked back up) or flicked down (> 0.5 px/ms) → `.flick` + the normal `closeSheet()`; else spring back (`.snap`). Scroll vs. dismiss is left to the browser via `touch-action`: header `none`, `.sheetBody.top` (toggled on scroll) `pan-down` = only finger-up scrolls; where `pan-down` is unsupported (Safari) a non-passive `touchmove` holds the gesture instead. `html.lock` has `overscroll-behavior:none` (no Chrome pull-to-refresh). Mouse: header only. `openSheet`/`sheetClosed` reset everything (`shRest`); no swipe in the inline fallback.

**Offline:** `sw.js` caches `index.html`, manifest and icons in `roadtrip-<hash>`, where the hash is the first 16 hex of SHA-256 of the built `index.html` (so every build changes `sw.js`). Cache-first: the page always opens from the cache at once and never waits on the network (weak signal used to hang the old network-first worker). Updates: the browser re-checks `sw.js` on each online navigation; a new one installs in the background (`cache:'reload'`, and only if the fetched `index.html` matches the hash, else the install fails and the old copy stays), then activates and deletes the other `roadtrip-*` caches. The open page is never reloaded; the new version shows on the next open. The page registers the worker on `https:`, `localhost` and `127.0.0.1` only; the quiet line `TX.ready` (`#readyHome` on the start screen, `#optReady` at the bottom of the settings sheet) is un-hidden only when a worker is active and a `roadtrip-*` cache really holds `index.html`; then it calls `navigator.storage.persist()`. On `file://` nothing of this runs. Not tested on real hardware: Android install/offline, anything on iPhone (home-screen web apps there have their own storage, separate from Safari).

**Following:** "Where are we?" sets `roadtrip-mitfahren`=1; only tapping the active button off or a permission-denied error clears it. On every load and on `visibilitychange` to visible, `resume()` restarts following if the flag is set and the Permissions API says geolocation is already `granted` (never a prompt without a tap); if already following it restarts the watch (browsers drop it while hidden) and the wake lock. The first fix after a tap, auto start or resume is a silent sync (`watch(true)` sets `cuePos=false`), so cards passed while hidden are not counted as missed. The missed-cards pill only ever refers to the current leg: `arrive()` clears the list on a leg change, an off-route fix clears it, and `noticeKey()` shows it only on a card of the same leg. Flipping by hand sets `paused` for the session only. Errors code 2/3 keep following, show `TX.still` and restart the watch after 5 s. Following only works while the page is visible: no background, no system notifications (a web page cannot do that reliably while locked).
**Dark appearance:** `html.dark` switches every UI colour via CSS variables (light values in `:root`, dark in `html.dark`, both in the first `<style>`); nothing else changes, so `fit()` and the pictures are untouched. `theme()` hangs on the same decision as the night picture: dark when `paint()` finds PH 3 (sun more than 6° below the horizon), so it re-evaluates wherever `paint()` runs (load, card change, GPS fix, page visible again, 10-minute timer). Setting "Appearance" (`roadtrip-darstellung` = `auto` default / `hell` / `dunkel`) forces only the UI, never the picture. A switch fades (registered `@property` colours, class `fade` for 0.8 s) and waits while a card moves (`body.swp`). The title on the sky follows the picture (`.night`), not the theme; with forced dark by day each picture layer keeps a paper backing (`.art[data-ph]`). Theme-color/color-scheme metas are updated; `dunkel` is applied by a tiny script in `<head>`. The manifest colours stay light.
**Font:** one inherited mechanism. `:root` holds `--hand` (Caveat), `--print` (Iowan/Palatino/Georgia/serif), `--font` and `--k`; `data-schrift="druck"` on `<html>` switches `--font` to `--print` and `--k` to .75. `body` uses `var(--font)`, everything inherits (buttons have `font:inherit`). Every UI `font-size` is `calc(Npx*var(--k))`, because Caveat has a much smaller x-height and width (x-height .37 em vs .48 for Iowan); the card text keeps its own rule (`--fs*.74`, line-height 1.4). Multi-line elements get line-height 1.22 in print. `fitCore` scales the title floor (30px) by `--k`. Exceptions: the two font buttons always preview their own font. The bottom bar is 74px in both fonts (buttons at `min-height:48px`). `roadtrip-schrift` and `roadtrip-groesse` are applied by the `<head>` script, so the first paint is right. The print stack has no web font: on Android it falls back to Noto Serif (wider than Iowan) — `fonttest.py` checks with Georgia as stand-in. A new UI text size must use `calc(…*var(--k))`. Neither font has "→": every "A → B" goes through `route(L)` (HTML), which draws the arrow (`ARW`, inline SVG, 1em wide like the old fallback glyph, so widths, wraps and `fit()` are unchanged) and keeps an invisible "→" (`.arw>.sr`) for screen readers and copying. A new UI character must exist in Caveat (`fc-query --format '%{charset}' src/caveat.woff2`); `fontaudit.py` fails otherwise. Card texts contain two letters Caveat lacks (ġ in Utqiaġvik, Ł in Łù’àn Män): left as they are, they come from a system font.
**Sharing:** a small round icon `#shareBtn` sits top right on the sky, level with the title (absolute, body child after `<h1>`, so it pushes nothing and `fit()` is unchanged; it stays put while cards swipe, like the title). Colour follows the picture like the title (`.night`), on a half-transparent disc so it stays readable over the moon; hidden on the start screen. Icon: box-with-arrow on iPhone/iPad/Mac, three dots elsewhere (userAgent). The start screen has "Settings · Share" (`#shareHome`, shares the page link). `share()` calls `navigator.share({title,text,url})` from the tap only; `AbortError`/`InvalidStateError` are silent. Without it, or on any other error, `shareSheet()` opens the third sheet `#share` (same machinery as the other two: `openSheet`, swipe down, focus back, inline fallback) with WhatsApp (`https://wa.me/?text=`), E-mail (`mailto:`) and "Copy text" (Clipboard API, else `execCommand`; "Copied" in `#shDone`). These are plain links the user taps; the page itself still loads nothing. Card text = title, blank line, text, blank line, "Roadtrip Cards · Leg 6: A → B, km 37" (plain text with a real "→"; `shCtx` in `TX` gets the route passed in, so `TX` itself has no "→"), link separately (in the sheet: appended on its own line). The link is `location.origin+pathname` (never hard-coded) plus `#k=<leg>-<FNV-1a of the German title, base 36>` (`cardKey()`); on `file://` there is no link, only text. **Deep link:** on load `#k=…` opens that card directly (no start screen, stored language), sets `paused` (no GPS start; `resume()` works again on the next load) and is then removed with `history.replaceState`; unknown key = start screen; `hashchange` does the same (closes an open sheet, unknown = stay). Fragments never reach the service worker, so the cache is unaffected. The key survives new cards and re-ordering, **not a change of the German title** (old links then show the start screen); `build.py` asserts every key is unique. `offlinetest.py` allows exactly these two link targets in the built page.
**Alerts:** one toggle `#optSound` = chime + vibration on arrival, stored `roadtrip-ton`, on only when "1" (default off). Audio unlocks on the GPS buttons and on the first touch/key after a load. Read-aloud was removed at the owner's request.

## Things that are fragile — read before touching

1. **The watercolour filter is expensive.** Every picture is SVG shapes inside one `<g filter>` (feTurbulence + displacement). Rasterising it mid-animation caused a visible stutter on a Pixel 8a. The fix: three stacked picture layers (previous / current / next), each its own compositor layer with its own filter id, pre-rendered at idle; during motion only `transform` and `opacity` change. Do not animate anything that forces a repaint of a picture. `paint()` rewrites a picture only when its content changed.
2. **`fit()` / `fitCore()`** make each card fit above the fixed bottom bar: text −3px → picture height 290→150 (crops sky, keeps sun/moon whole) → title → text floor 20px. It runs on the hidden neighbour panes too, so an incoming card lands at its final size. Anything that changes heights (new label line, pill, setting) must call `fit()`. `fit()` protects only the card text; below it, `tail()` (end of `fit()` and in `stat()`) snaps "Where are we?" and then the links row so that in the unscrolled view each is either fully above the bar or fully under it (never cut): a small overlap is closed by moving it up (gap above never under 10px), otherwise it is pushed just under the bar and reached by scrolling, the links always directly under "Where are we?". It changes only those two margins, never text, picture or the neighbour panes.
3. **Mood = real sun height**, from device clock + date + location (`sunAt`, `dayPhase`). Without a location younger than 12 h it uses the *card's* place and the *leg's* date with the device's clock time as local time there. In June in the Yukon it never becomes "night" — that is correct, not a bug. At night the moon stays out of the middle (`sun()`, PH 3: x 49–83 in the first half of the night, 303–337 in the second), because the light title on the sky would sit on it; the day sun still passes behind the dark title, which stays readable.
4. **GPS → card**: position is projected onto every leg; stretches driven more than once (Whitehorse–Jake's Corner, Tok–Tetlin Junction, the Skagway road) are disambiguated by date during the trip, otherwise by the leg currently open. Off-route beyond 80 km shows a message.
5. **Everything may be blocked** (sandboxed preview, old browser): geolocation, audio, vibration, wake lock, localStorage, service worker. Every use is wrapped and fails silently. Keep it that way.
6. **No external requests. One file.** That is what makes it work on the Alaska Highway.
7. Swipe uses Pointer Events with `touch-action: pan-y`; `manual()` = user moved (pauses GPS following); `arrive()` = GPS moved (chime and vibration if switched on, missed-card pill).

## Known open ends

- UX items raised but not built: one sentence before the location prompt; hint that an overnight stop has many cards; first-use swipe hint; favourites/search; battery note for the always-on screen; landscape.
- Untested on real hardware: iPhone/Safari entirely; chime loudness; real GPS arrival in a car; resuming after unlocking a real phone; whether iOS Safari reports geolocation as `granted` across visits (if not, following resumes only after a tap). Tested by the owner: Chrome on Pixel 8a.
- The parents' phone models are unknown (all cards fit at 412×915 and 360×640, every text size, both fonts).
- Route assumptions: Prince George → Fort St. John via Hudson's Hope (Highway 29), so Dawson Creek's "Mile 0" is not on the route; day 1 crosses the border at Sumas.

## Working with the owner

- Answer in German unless he writes English. Lead with the result. Say plainly what was tested and what was not — he noticed and valued that.
- Show, don't describe: a screenshot or the live page beats a paragraph.
- Small, reversible steps. If a change alters the look, say so and offer the way back.
- He likes delegating bulk work to sub-agents and having you plan and check. When several agents touch `src/template.html`, give each a clearly separate region and tell them to re-read before every edit.
