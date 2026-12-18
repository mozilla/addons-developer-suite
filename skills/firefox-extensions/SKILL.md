---
name: firefox-extensions
description: Entry point for building, porting or publishing a Firefox extension (WebExtension / add-on) and getting it ready for addons.mozilla.org (AMO). Use whenever a request mentions Firefox, Gecko, AMO, addons.mozilla.org, web-ext, or making a browser extension work in Firefox or in "all browsers" / "cross-browser", including porting an existing Chrome Web Store extension to Firefox. When the chrome-extensions skill from Modern Web Guidance is also loaded, the Firefox rules here take precedence for anything that has to run in Firefox or be submitted to AMO. Explicitly invokes the modern-web-guidance skill (Modern Web Guidance) for all extension UI pages (popup, options, sidebar) before applying Firefox-specific rules. Routes to firefox-addon-manifest-scaffold, firefox-addon-data-taxonomy, firefox-addon-policy-check and firefox-addon-amo-submission. UNOFFICIAL, not built or endorsed by Mozilla; a clean result is never a guarantee AMO will approve the add-on.
---

# Firefox extensions (unofficial)

## Check skill dependencies first

Before doing anything else, check whether the `modern-web-guidance` skill
(Modern Web Guidance, from `GoogleChrome/modern-web-guidance`) is available.
It is installed under that name, and there is no skill called
`web-developer`. It counts as installed if **any** of these hold:

- It already appears in your list of available skills.
- **Claude Code:** one of these exists:
  `~/.claude/skills/modern-web-guidance/SKILL.md`,
  `./.claude/skills/modern-web-guidance/SKILL.md` (project-local), or
  `~/.claude/plugins/cache/*/modern-web-guidance/*/skills/modern-web-guidance/SKILL.md`
  (installed as a plugin).
- **Cursor:** `~/.cursor/rules/modern-web-guidance.md` or
  `./.agents/skills/modern-web-guidance/SKILL.md` exists.

Check with the shell, for example:

```bash
ls ~/.claude/skills/modern-web-guidance/SKILL.md \
   .claude/skills/modern-web-guidance/SKILL.md \
   .agents/skills/modern-web-guidance/SKILL.md \
   ~/.cursor/rules/modern-web-guidance.md \
   ~/.claude/plugins/cache/*/modern-web-guidance/*/skills/modern-web-guidance/SKILL.md 2>/dev/null
```

If it is installed, use it and don't mention installing. If none of these
hold, ask the user for permission before installing:

> The `modern-web-guidance` skill (Modern Web Guidance) is not installed. It
> provides accessibility, CSS, security, and performance best practices for
> popup, options, and sidebar pages — things this skill deliberately
> doesn't duplicate. Install it now?
>
> ```bash
> npx modern-web-guidance@latest install
> ```

If the user says yes, run that command. It installs the skill into the
directory Claude Code or Cursor loads skills from.
If the user says no, continue but note that web platform checks will not be
applied to extension UI pages.

## Say this up front

Tell the user once, in your own words: this is an unofficial helper built
from Mozilla's published docs. It is not a Mozilla tool, and nothing it
checks or produces guarantees AMO approval; only Mozilla's reviewers decide
that. Repeat it when you hand over a submission-ready result.

## How this fits with Modern Web Guidance

This skill holds only what is different in Firefox, plus AMO review
readiness. For everything else, delegate explicitly:

**Invoke the `modern-web-guidance` skill** whenever
you are about to write or review HTML, CSS, or JavaScript for an extension
page — popup, options page, sidebar, devtools panel, or any page loaded
from `web_accessible_resources`. Do this *before* applying the
Firefox-specific rules below, not instead of them. The
`modern-web-guidance` skill covers semantic HTML, accessibility (ARIA, focus management, colour
contrast), CSS layout, performance, and security (CSP, XSS prevention)
for the web platform; this skill adds only the Firefox/AMO-specific layer
on top.

If `modern-web-guidance` is not installed, say so and point the user to
`https://github.com/GoogleChrome/modern-web-guidance` to install it.
Don't silently skip the web platform checks.

**`chrome-extensions` from Modern Web Guidance** covers general extension
architecture and is fine to follow *except* where it conflicts with the
rules below. Where it does, follow this skill. Never create a
`CHROMEWEBSTORE.md` as the only store file for a Firefox target, and
don't follow its Chrome Web Store publishing steps for AMO.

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

**New extension.** In this order:
1. Scaffold `manifest.json` from `firefox-addon-manifest-scaffold`'s
   default cross-browser template (both background keys, `gecko.id`,
   `data_collection_permissions`).
2. **Invoke `modern-web-guidance`** before writing any popup/options/sidebar
   HTML, CSS, or JS. Apply its guidance for semantic markup, accessible
   interactive controls (buttons not divs, focus trapping in modals,
   sufficient colour contrast), security (never `innerHTML` with
   untrusted input, set a strict CSP), and performance (don't block the
   main thread, lazy-load what isn't needed on open). Then layer the
   Firefox rules from this skill on top.
3. For the background script, follow rule 1 (both keys) and keep state
   in `storage`.

**Porting from Chrome.** In this order:
1. Run `firefox-addon-policy-check`'s `scan_addon.py`. Its
   "Firefox compatibility" findings list the Chrome-only APIs to replace
   (rule 7); its policy findings show what AMO will ask about.
2. Lint the manifest with `firefox-addon-manifest-scaffold`'s
   `lint_manifest.py` and add the `background.scripts`, `gecko.id` and
   `sidebar_action` keys.
3. **Invoke `modern-web-guidance`** to review the existing popup/options/sidebar
   code for web platform issues (accessibility, security, layout) that
   Chrome may have tolerated but should be fixed before an AMO submission.
4. Map the Chrome Web Store data-use disclosure onto
   `data_collection_permissions` with `firefox-addon-data-taxonomy`. The
   CWS form is not a substitute.
5. Run `web-ext lint` and load it in Firefox.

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
