# Releasing

Maintainer notes for shipping a new version to the Chrome Web Store. Everything here needs the publisher credentials held as repository secrets, so it only applies to this repository's own store listing.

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
