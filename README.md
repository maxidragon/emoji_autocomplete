# Emoji Autocomplete

A Chrome extension that turns `:sob:` into 😭 anywhere you type — like Discord, but on every site.

Two behaviours:

1. **Auto-replace** — finish a shortcode with the closing colon (`:fire:`) and it becomes 🔥 immediately.
2. **Suggestion popup** — after `:fi` a Discord-style list appears; `↑`/`↓` to navigate, `Enter` or `Tab` to insert, `Esc` to dismiss.

2122 shortcodes are bundled (no network calls, nothing leaves the browser): the popular Discord/GitHub aliases (`:sob:`, `:joy:`, `:+1:`, `:100:`, `:shrug:`, `:flag_pl:`) plus every emoji's Unicode name (`:loudly_crying_face:`, `:rolling_on_the_floor_laughing:`).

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
manifest.json         MV3 manifest
src/emoji-data.js     generated shortcode → emoji table
src/content.js        matching, replacement, popup
src/popup.html/.js    toolbar settings UI
icons/                generated smiley icons
tools/gen_emoji.py    regenerates src/emoji-data.js
tools/gen_icons.py    regenerates icons/
test/testpage.html    scratch page with each field type, for manual checks
```

Both generators are stdlib-only Python:

```sh
python3 tools/gen_emoji.py > src/emoji-data.js   # uses the stdlib Unicode tables
python3 tools/gen_icons.py icons
```

To add or rename a shortcode, edit the `CURATED` block in `tools/gen_emoji.py` (its order doubles as the ranking) and re-run it.

## Releasing

`.github/workflows/publish.yml` packages the extension and ships it to the Chrome Web Store when you publish a GitHub release. Pre-releases are uploaded but left as a draft in the dashboard; full releases go to review. The tag must match `manifest.json` (`v1.1.0` ↔ `"version": "1.1.0"`) or the run fails early — the store rejects a version it already has.

It talks to the [Chrome Web Store API v2](https://developer.chrome.com/docs/webstore/using-api) directly with `curl`, so there are no third-party actions in the release path. (The v1.1 API most tutorials show is deprecated and stops working on 15 October 2026.)

### One-time setup

The store API can only update an item that already exists, so **upload the first version by hand** at the [Developer Dashboard](https://chrome.google.com/webstore/devconsole) (needs the one-off $5 developer registration). After that:

1. In Google Cloud, create a project and enable the **Chrome Web Store API**.
2. Create a **service account** and download a JSON key.
3. In the Developer Dashboard, grant that service account's email access to the item (**Account → API access**).
4. Add these repository secrets (Settings → Secrets and variables → Actions):

   | Secret | Where it comes from |
   | --- | --- |
   | `CWS_SERVICE_ACCOUNT_KEY` | the whole service-account JSON key file |
   | `CWS_PUBLISHER_ID` | Developer Dashboard → Publisher → Settings |
   | `CWS_EXTENSION_ID` | the item's ID (in its dashboard URL) |

Service accounts are the least fragile option — no expiring tokens. If you'd rather use a classic OAuth client, the workflow falls back to `CWS_CLIENT_ID` + `CWS_CLIENT_SECRET` + `CWS_REFRESH_TOKEN`; in that case set the OAuth consent screen to **In production**, or the refresh token silently dies after seven days.

### Cutting a release

```sh
# bump "version" in manifest.json first
git commit -am "release: 1.1.0" && git tag v1.1.0 && git push --tags
gh release create v1.1.0 --generate-notes
```

`workflow_dispatch` runs the same job on demand, defaulting to upload-without-publish so you can rehearse it.

## Status

Chrome 151 blocks `--load-extension` under automation, so the extension itself hasn't been exercised as an installed extension. `content.js` guards every `chrome.*` call, though, so it can be injected into a plain page for testing — that pass confirmed auto-replace in `<input>`, `<textarea>`, contenteditable, a React-style controlled input and a normalising editor, plus the must-not-trigger cases.

The suggestion popup's `Enter`/`Tab` accept has not been verified since it was last fixed. `test/testpage.html` has one of each field type side by side.
