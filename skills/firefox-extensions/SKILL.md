---
name: firefox-extensions
description: Entry point for building, porting or publishing a Firefox extension (WebExtension / add-on) and getting it ready for addons.mozilla.org (AMO). Use whenever a request mentions Firefox, Gecko, AMO, addons.mozilla.org, web-ext, or making a browser extension work in Firefox or in "all browsers" / "cross-browser", including porting an existing Chrome Web Store extension to Firefox. When the chrome-extensions skill from Modern Web Guidance is also loaded, the Firefox rules here take precedence for anything that has to run in Firefox or be submitted to AMO; keep using Modern Web Guidance for general web, UI and extension patterns. Routes to firefox-addon-manifest-scaffold, firefox-addon-data-taxonomy, firefox-addon-policy-check and firefox-addon-amo-submission. UNOFFICIAL, not built or endorsed by Mozilla; a clean result is never a guarantee AMO will approve the add-on.
---

# Firefox extensions (unofficial)

## Say this up front

Tell the user once, in your own words: this is an unofficial helper built
from Mozilla's published docs. It is not a Mozilla tool, and nothing it
checks or produces guarantees AMO approval; only Mozilla's reviewers decide
that. Repeat it when you hand over a submission-ready result.

## How this fits with Modern Web Guidance

This skill holds only what is different in Firefox, plus AMO review
readiness. Don't duplicate general guidance:

- For HTML, CSS, accessibility, performance and security in popups,
  options pages and sidebars, use the `modern-web-guidance` skill if it is
  installed. Its Baseline data already covers Firefox.
- For general extension architecture, the `chrome-extensions` skill is fine
  **except** where it conflicts with the rules below. Where it does, follow
  this skill. Never create a `CHROMEWEBSTORE.md` as the only store file for
  a Firefox target, and don't follow its Chrome Web Store publishing steps
  for AMO.

## Firefox rules (override Chrome-only guidance)

1. **Background: declare both keys.** Firefox doesn't support
   `background.service_worker`; it runs `background.scripts` as an event
   page. For one codebase that works in both browsers:
   ```json
   "background": { "scripts": ["background.js"], "service_worker": "background.js" }
   ```
   Write background code that works in both: no `importScripts()` (list
   every file in `scripts` instead, or bundle), no service-worker-only
   lifecycle events, keep state in `storage` because either can be
   unloaded.
2. **`browser_specific_settings.gecko.id` is mandatory for MV3** signing
   on AMO. Add it from the start (`name@example.com` or a `{GUID}`).
3. **`gecko.data_collection_permissions` is required for new add-ons**
   (since Nov 3, 2025). Use `"required": ["none"]` if nothing leaves the
   device. Classify real data with `firefox-addon-data-taxonomy`.
4. **MV2 is still supported in Firefox.** Default to MV3 for new work,
   but don't refuse or rewrite a working MV2 Firefox add-on just because
   Chrome dropped it.
5. **Host permissions are revocable.** In MV3, users can revoke host
   permissions at any time, so check with `permissions.contains()` and
   ask with `permissions.request()` from a user action instead of
   assuming they're granted.
6. **Use `browser.*` with promises** for new code. Firefox and current
   Chrome (148+) both support it. Firefox also accepts `chrome.*`, so
   don't churn existing code; just pick one style per project.
7. **APIs Firefox doesn't have.** Don't pick these for a Firefox target
   without a fallback:

   | Chrome API | In Firefox |
   |---|---|
   | `offscreen` | None needed: the event-page background has DOM access |
   | `sidePanel` / `side_panel` | `sidebar_action` key + `browser.sidebarAction` (declare both keys) |
   | `identity.getAuthToken` | `identity.launchWebAuthFlow` + `identity.getRedirectURL` |
   | `desktopCapture`, `tabCapture` | `navigator.mediaDevices.getDisplayMedia()` from an extension page |
   | Prompt API (`LanguageModel`) | None: feature-detect and degrade |

   Check MDN's API list before using anything else that isn't in it.
8. **Minified code needs source.** Bundling and minifying are allowed,
   but reviewers need the original source and exact build steps
   (policy 3.1). For npm projects, add a `build-for-amo` script so AMO can
   build it (Firefox 153+). Obfuscation is never allowed.
9. **Test in Firefox.** Run `web-ext lint --source-dir <root> --output json`
   yourself (it's the validator AMO runs on upload); if `web-ext` isn't
   installed, ask before using `npx`, which downloads it. Details are in
   `firefox-addon-manifest-scaffold`'s "Run web-ext lint" section. Then
   load the add-on through `about:debugging` or `web-ext run`. "Load
   unpacked in Chrome" doesn't count as testing it for Firefox.

## Workflows

The sibling skills are installed next to this one. Use their scripts at
`<skills_dir>/<skill>/scripts/`. If a sibling is missing, say so and point
the user to this suite's README rather than improvising its checks.

**New extension.** Scaffold `manifest.json` from
`firefox-addon-manifest-scaffold`'s default cross-browser template (both
background keys, `gecko.id`, `data_collection_permissions`). Then build features
following Modern Web Guidance for the UI.

**Porting from Chrome.** In this order:
1. Run `firefox-addon-policy-check`'s `scan_addon.py`. Its
   "Firefox compatibility" findings list the Chrome-only APIs to replace
   (rule 7); its policy findings show what AMO will ask about.
2. Lint the manifest with `firefox-addon-manifest-scaffold`'s
   `lint_manifest.py` and add the `background.scripts`, `gecko.id` and
   `sidebar_action` keys.
3. Map the Chrome Web Store data-use disclosure onto
   `data_collection_permissions` with `firefox-addon-data-taxonomy`. The
   CWS form is not a substitute.
4. Run `web-ext lint` and load it in Firefox.

**Before submitting to AMO.** Run `firefox-addon-policy-check`, then
`firefox-addon-amo-submission` for the listing text, Notes for Reviewers,
source and build steps, and third-party library links.

Always run `submit_to_amo.py --dry-run` and show the user the full preview
before doing a live submission. Never auto-confirm the script's confirmation
prompt (e.g. by piping `echo "yes"`). The user must review the preview and
explicitly say to proceed — AMO submissions are visible to Mozilla's review
queue and cannot be trivially undone.

## Keep it current

Firefox API support and AMO policy change. If something here conflicts with
MDN or the live Add-on Policies
(https://extensionworkshop.com/documentation/publish/add-on-policies/),
trust the live docs and tell the user this skill may be out of date.
