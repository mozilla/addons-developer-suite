# AMO submission checklist — the paperwork, not the code

Source: https://extensionworkshop.com/documentation/publish/add-on-policies/
(sections 1-3) and https://extensionworkshop.com/documentation/publish/third-party-library-usage/.
This skill focuses on what goes *around* the code at submission time — the
listing text and the reviewer notes — not the code itself. For code-level
policy risks, that's `firefox-addon-policy-check`; for manifest schema,
`firefox-addon-manifest-scaffold`; for data collection taxonomy,
`firefox-addon-data-taxonomy`.

## Required metadata for listed add-ons

The AMO submission API enforces these fields for `--channel listed` submissions.
Missing either causes a 400 Bad Request and aborts `web-ext sign`.

- **`version.license`** — SPDX license slug (e.g. `MIT`, `GPL-3.0-only`,
  `MPL-2.0`, `all-rights-reserved`). Case-sensitive; use the exact SPDX
  identifier from https://spdx.org/licenses/ — `mit` (lowercase) is rejected.
- **`categories`** — at least one AMO category slug (e.g. `feeds-news-blogging`,
  `other`). Must be a top-level key in the `--amo-metadata` JSON, not nested
  under an `"addon"` wrapper.

**`AMO_BASE_URL` must include `/api/v5/`** — web-ext appends `addons/` to the
base URL you supply. Without the path suffix, it hits the HTML site and dies
with `Unexpected token '<'` before any real API call is made.
Correct: `https://addons.allizom.org/api/v5/` (staging) or
`https://addons.mozilla.org/api/v5/` (production).

## Listing text (name + summary + description)

Check the draft against these before anything else:

- **No Surprises**: does the description actually explain what the add-on
  does, in terms a non-expert user would understand? Any feature that isn't
  the obviously-implied primary function (changing the homepage/new tab/
  search engine, injecting content, background data collection) must be
  named explicitly — not just implied by the permissions list.
- **Trademark**: if "Firefox" appears in the name, it should read
  "`<Add-on name> for Firefox`", not "Firefox <Add-on name>" or a bare
  "Firefox" prefix/suffix in another order.
- **Payment disclosure**: if any functionality requires payment, the listing
  must say so plainly, not bury it in an in-app upsell the user only finds
  after installing.
- **Forks**: if this is a fork of another add-on, the name must clearly
  distinguish it, and the fork needs to add meaningfully different
  functionality or code — "same thing, renamed" is not acceptable.
- **Not just a launcher**: an add-on whose sole purpose is promoting,
  installing, or launching some other website/app/add-on isn't permitted —
  if that's arguably what this looks like, the listing needs to make the
  *actual* independent functionality clear, and there needs to actually be
  some.
- **Testing information**: if any part of the add-on requires an account or
  login, the reviewer needs working test credentials — flag this as missing
  if the notes don't include it.

## Source code & build reproduction

If the shipped code is minified/transpiled/bundled in any way, reviewers need
the original, human-readable source *and* the exact steps to reproduce the
build from it — not "npm install && build," but pinned tool versions, any
config that affects output, and where the build artifact ends up. All
dependencies must come from the official package manager registry at
build time, or be included directly in the submitted source package — no
"trust me, it's on my machine."

**`build-for-amo` script (Firefox 153+).** If the project uses npm, add a
`build-for-amo` script to `package.json` that turns a clean checkout of the
submitted source into the exact package that was uploaded, e.g.:

```json
"scripts": {
  "build-for-amo": "npm ci && npm run build && web-ext build --source-dir dist --overwrite-dest"
}
```

With it, AMO can build the source itself instead of a reviewer following
written steps. It doesn't replace uploading the source archive, and the
written steps still belong in Notes for Reviewers (tool versions, Node/npm
versions, where the output lands) as a fallback. The details of how AMO
runs it can change; check Extension Workshop's source code submission page
before relying on it.

Obfuscated code — code deliberately written to hide what it does, as
distinct from ordinary minification for file size — is never acceptable
regardless of what's disclosed in the notes.

## Third-party libraries

For every bundled third-party library (vendored file or npm dependency that
ends up in the shipped bundle), reviewers need a link to the *exact released
file*, tied to a version tag — not the project homepage (shows latest only),
not a `master`/`main` branch link (can change), not a CDN link (reviewers
verify by checksum against the official distribution, and CDN copies
sometimes differ in whitespace or minification even when "the same
version"). `scripts/scan_third_party_libs.py` finds candidates; a human still
has to produce the actual tag-pinned link for each one.

## Update submissions

If this submission is a response to review feedback, the new version should
contain *only* the requested fix plus what's strictly necessary — bundling
unrelated feature changes into a correction submission is itself flagged as
a problem and can cause further delay.
