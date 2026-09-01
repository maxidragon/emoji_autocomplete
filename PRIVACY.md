# Privacy Policy — Emoji Autocomplete

_Last updated: 1 September 2026_

Emoji Autocomplete does not collect, transmit, sell or share any user data. There is no
server, no account, no analytics and no advertising. The extension makes no network
requests of any kind — the full emoji table is bundled inside the package.

## What the extension reads

To turn `:fire:` into 🔥 the content script has to look at what you are typing. When you
type in a text field, it reads **only the text immediately before the caret** in the
focused `<input>`, `<textarea>` or `contenteditable` element, and only to test it against
the bundled shortcode list. That text is examined in the page, in memory, and is never
stored or sent anywhere.

It deliberately ignores password fields, `<input>` types such as `number` and `date`,
read-only and disabled fields, and anything inside an element marked
`data-emoji-autocomplete="off"`.

The rest of the page — its content, its other form fields, its URL, your browsing history
— is never read.

## What the extension stores

Everything is stored by Chrome in your own browser profile. None of it is sent to the
developer or to any third party.

| Where | What | Why |
| --- | --- | --- |
| `chrome.storage.sync` | Your settings: the on/off switches, "Popup after" character count, and the list of hostnames you have turned the extension off for | So your preferences survive restarts |
| `chrome.storage.local` | A count of how many times you have picked each shortcode | So your frequently used emoji move up the suggestion list |

Because settings use `chrome.storage.sync`, Chrome may sync them between your own devices
through your Google account, in the same way it syncs your bookmarks. That is a Chrome
feature governed by Google's privacy policy; the data still never reaches the developer.

Uninstalling the extension removes all of it. You can also clear it at any time from
`chrome://extensions`.

## Permissions

- **`storage`** — to save the settings and usage counts described above.
- **`activeTab`** — when you click the toolbar icon, the popup reads the hostname of the
  current tab so it can offer the "Enabled on `<site>`" switch. Only a hostname you
  explicitly switch off is saved.
- **Host access (`<all_urls>`)** — the content script must run wherever you type for the
  shortcodes to work. You can switch it off per site, or entirely, from the popup.

## Remote code

None. All JavaScript is contained in the published package. The extension does not use
`eval()`, `new Function()`, remotely hosted scripts or WebAssembly.

## Changes

Any change to this policy will be published in this file, in the extension's public
repository at <https://github.com/maxidragon/emoji_autocomplete>.

## Contact

Open an issue at <https://github.com/maxidragon/emoji_autocomplete/issues>.
