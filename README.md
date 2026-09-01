# Emoji Autocomplete

A Chrome extension that turns `:sob:` into 😭 anywhere you type — like Discord, but on every site.

Two behaviours:

1. **Auto-replace** — finish a shortcode with the closing colon (`:fire:`) and it becomes 🔥 immediately.
2. **Suggestion popup** — after `:fi` a Discord-style list appears; `↑`/`↓` to navigate, `Enter` or `Tab` to insert, `Esc` to dismiss.

2122 shortcodes are bundled (no network calls, nothing leaves the browser — see [PRIVACY.md](PRIVACY.md)): the popular Discord/GitHub aliases (`:sob:`, `:joy:`, `:+1:`, `:100:`, `:shrug:`, `:flag_pl:`) plus every emoji's Unicode name (`:loudly_crying_face:`, `:rolling_on_the_floor_laughing:`).

## Install

1. Open `chrome://extensions`.
2. Turn on **Developer mode** (top right).
3. Click **Load unpacked** and pick this folder.

## Where it works

`<input>`, `<textarea>` and `contenteditable` editors, in every frame of every page. Text is inserted through `execCommand('insertText')`, so React/Draft.js/ProseMirror-style editors register the change and `Cmd+Z` still undoes it.

Deliberately skipped: password fields, `<input type=number|date|...>`, read-only fields, and anything inside `[data-emoji-autocomplete="off"]`.

## What won't be replaced

The shortcode has to start at a non-word character, so ordinary text survives:

| You type | Result |
| --- | --- |
| `hello :sob:` | `hello 😭` |
| `12:30:` | unchanged (preceded by a digit) |
| `http://x.com` | unchanged |
| `a:b:` | unchanged (preceded by a letter) |
| `::` | unchanged (empty code) |
| `:notacode:` | unchanged (unknown code) |

## Settings

Click the toolbar icon:

- **Enabled** — master switch.
- **Replace `:code:`** — auto-replace on the closing colon.
- **Suggestion popup** — the as-you-type list.
- **Enter inserts** — off if you'd rather `Enter` always sends your message and only `Tab` inserts.
- **Popup after** — how many characters after the colon before suggesting (default 2).
- **Enabled on `<site>`** — per-site off switch, e.g. for a web IDE where `:foo:` means something else.

There's also a search box for browsing the whole set; clicking a result copies the emoji.

Suggestions are ranked by a curated popularity order, and emoji you pick often float to the top (usage counts live in `chrome.storage.local`, on your machine only).

## Layout

```
manifest.json              MV3 manifest
src/emoji-data.js          generated shortcode → emoji table
src/content.js             matching, replacement, popup
src/popup.html/.js         toolbar settings UI
icons/                     generated smiley icons
store/                     Chrome Web Store listing art (not packaged)
tools/gen_emoji.py         regenerates src/emoji-data.js
tools/gen_icons.py         regenerates icons/ and store/
tools/shoot_screenshot.mjs re-shoots store/screenshot-1280x800.png
test/testpage.html         scratch page with each field type, for manual checks
```

Both generators are stdlib-only Python:

```sh
python3 tools/gen_emoji.py > src/emoji-data.js   # uses the stdlib Unicode tables
python3 tools/gen_icons.py icons store
```

To add or rename a shortcode, edit the `CURATED` block in `tools/gen_emoji.py` (its order doubles as the ranking) and re-run it.

The listing screenshot is a real capture, not a mockup: `store/screenshot.html` stages a mock
chat app and loads `src/content.js` into it, and `tools/shoot_screenshot.mjs` drives Chrome
through Playwright to type `:part` and shoot the result at 1280x800. It needs `playwright-core`
on `NODE_PATH` and uses the installed Chrome, so nothing is downloaded.

## Status

Chrome 151 blocks `--load-extension` under automation, so the extension itself hasn't been exercised as an installed extension. `content.js` guards every `chrome.*` call, though, so it can be injected into a plain page for testing — that pass confirmed auto-replace in `<input>`, `<textarea>`, contenteditable, a React-style controlled input and a normalising editor, plus the must-not-trigger cases.

Shooting the store screenshot drove the popup for real, which confirmed that the suggestion list renders against a contenteditable composer and that `↑`/`↓` moves the selection. The `Enter`/`Tab` accept still hasn't been verified since it was last fixed. `test/testpage.html` has one of each field type side by side.
