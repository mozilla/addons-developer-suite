# AMO Submission — {extension name}

Tracks submission metadata for addons.mozilla.org. Each section is maintained by
the matching skill in the [firefox-extensions suite](https://github.com/mozilla/addons-developer-suite).

> **Copy this file into your extension project root and fill it in.**
> It is not submitted automatically — the `submit_to_amo.py` script reads it,
> shows you a preview, and waits for your explicit confirmation before calling
> `web-ext sign`.
>
> **This file is unofficial.** The skills that write to it are not built,
> reviewed, or endorsed by Mozilla. A complete, clean file is not a guarantee
> of AMO approval — only Mozilla's reviewers decide that.
>
> **Never commit real user passwords or private API keys to version control.**
> The testing-credentials field is for the AMO reviewer's use; treat it like
> any secret and use a dedicated test account, not a personal one.

---

## Listing

<!-- Written by: firefox-addon-amo-submission -->

### Name
<!-- AMO listing name. If "Firefox" appears here, format it as
     "<Name> for Firefox", not "Firefox <Name>". -->
TODO

### Summary
<!-- One sentence, shown in AMO search results. Max ~250 characters. -->
TODO

### Description
<!-- Full listing description.
     Policy 1.1 (No Surprises): name every feature that isn't obviously the
     add-on's primary function — new-tab overrides, homepage changes,
     background data collection, search-provider changes, sidebar injection, etc.
     A reviewer who finds an undisclosed feature can reject the add-on outright. -->
TODO

### License
<!-- SPDX license slug — required for listed add-ons.
     Examples: MIT, GPL-3.0-only, MPL-2.0, all-rights-reserved
     Full list: https://spdx.org/licenses/
     AMO accepts the SPDX identifier directly (e.g. "MIT", not "mit"). -->
TODO

### Categories
<!-- Comma-separated AMO category slugs — required for listed add-ons.
     Use one of: alerts-updates, appearance, bookmarks, download-management,
     feeds-news-blogging, games-entertainment, language-support, other,
     photos-music-videos, privacy-security, search-tools, shopping,
     social-communication, tabs, web-development -->
TODO

---

## Permissions

<!-- Written by: firefox-addon-policy-check
     One row per manifest permission (API and host). Explain *why* the extension
     needs each one — reviewers flag broad permissions with no stated justification. -->

| Permission | Why it is needed |
|---|---|
| TODO | TODO |

---

## Data collection

<!-- Written by: firefox-addon-data-taxonomy -->

### Manifest snippet
<!-- Paste the data_collection_permissions snippet produced by
     firefox-addon-data-taxonomy here. If nothing leaves the browser, the
     correct value is {"required": ["none"]} — not an omitted key. -->

```json
{
  "browser_specific_settings": {
    "gecko": {
      "data_collection_permissions": {
        "required": ["none"]
      }
    }
  }
}
```

### Classification rationale
<!-- Briefly explain what leaves the browser, which taxonomy category it maps
     to (see firefox-addon-data-taxonomy's references/taxonomy.md), and
     whether it is required or optional for the add-on's primary function. -->
TODO

---

## Notes for Reviewers

<!-- Written by: firefox-addon-amo-submission + submit_to_amo.py
     This section becomes the approval_notes field in the AMO submission. -->

### Testing credentials
<!-- Replace the TODO below with ONE of the two options.
     ⚠ Use a dedicated test account — do NOT commit personal credentials. -->
TODO
<!-- Option A — no login needed:
No account needed. All features are visible immediately on clicking the toolbar button.
-->
<!-- Option B — login required:
Test account (dedicated, not personal):
  Username: reviewer-test@example.com
  Password: (use a throwaway password)
Steps: install → click toolbar icon → sign in with the credentials above.
-->


### Source and build
<!-- Complete this section only if the shipped code is minified, bundled,
     or transpiled in any way. If not, write "No build step — files are
     shipped as-is." Reviewers who cannot reproduce the build from your source
     archive will generally reject the add-on. -->

<!-- Replace the TODO block below with ONE of the two options. -->
TODO
<!-- Option A — no build step (plain JS/HTML/CSS shipped as-is):
No build step — all files are shipped as-is. No minification, bundling, or transpilation.
-->
<!-- Option B — bundled/minified/transpiled:
**Node version:** 22.x  ← fill in exact version
**npm version:** 10.x   ← fill in exact version
**Build command:** npm ci && npm run build
**Build output directory:** dist/
-->

```json
"build-for-amo": "npm ci && npm run build && web-ext build --source-dir dist --overwrite-dest"
```

*(The `build-for-amo` script lets AMO build the submitted source itself
(Firefox 153+). It does not replace uploading the source archive.)*

### Third-party libraries
<!-- Run:
       python3 <skill_dir>/firefox-addon-amo-submission/scripts/scan_third_party_libs.py \
           <ext-root> --json
     to auto-detect candidates. Every bundled library needs an exact
     release-tag link — not a CDN link, not a link to main/master. -->

| Library | Version | Where bundled | Source link |
|---|---|---|---|
| TODO | TODO | TODO | ⚠ REQUIRED: https://github.com/owner/repo/releases/tag/vX.Y.Z (exact tag — no CDN, no main/master) |

<!-- If there are no third-party libraries, replace the table with:
None. No npm dependencies and no vendored library files.
(Confirmed by: python3 scan_third_party_libs.py <ext-root> --json)
-->

---

## Pre-submission checklist

<!-- Check every item before clicking Submit on AMO. -->

- [ ] `web-ext lint` runs clean (no errors; warnings reviewed)
- [ ] `manifest.json` has `browser_specific_settings.gecko.id`
- [ ] `manifest.json` has `browser_specific_settings.gecko.data_collection_permissions`
- [ ] Background script uses both `scripts` and `service_worker` (or Firefox-only uses just `scripts`)
- [ ] Every manifest permission has a one-line justification in the Permissions table above
- [ ] Listing description names every non-obvious feature (§ No Surprises)
- [ ] Listing > License filled in with a valid SPDX slug (required for listed add-ons)
- [ ] Listing > Categories filled in (required for listed add-ons)
- [ ] `AMO_BASE_URL` ends with `/api/v5/` (e.g. `https://addons.allizom.org/api/v5/`) — without it web-ext hits the HTML site and fails with a JSON parse error
- [ ] Testing credentials filled in above (or confirmed "No account needed")
- [ ] Source and build section complete (tool versions, command, output path)
- [ ] `build-for-amo` script added to `package.json` (npm projects with a build step)
- [ ] Third-party library table filled in with release-tag links (no CDN, no main/master)
- [ ] Source archive prepared for upload alongside the signed .xpi
- [ ] If this is a resubmission: diff scoped to exactly what the reviewer requested
