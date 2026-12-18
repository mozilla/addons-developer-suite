---
name: firefox-addon-manifest-scaffold
description: Scaffolds a new manifest.json for a Firefox WebExtension, or lints an existing one for technical/schema problems (wrong shape for Manifest V2 vs V3, missing browser_specific_settings.gecko.id, invalid content_security_policy or web_accessible_resources shape, action/browser_action mismatches, etc.). Use whenever someone is starting a new Firefox extension, asks to generate or fix a manifest.json, wants to migrate MV2 to MV3, or their extension fails to load with a manifest-related error — even without saying "manifest," e.g. "set up a new Firefox extension," "why won't my extension load," "convert this to manifest v3." Part of a Firefox add-on suite with firefox-addon-policy-check, firefox-addon-data-taxonomy, and firefox-addon-amo-submission. UNOFFICIAL, not built or endorsed by Mozilla — schema facts come from docs that can change, and this isn't a substitute for `web-ext lint` or loading the extension in Firefox.
---

# Firefox Add-on Manifest Scaffold/Lint (unofficial)

## Say this up front

This is an unofficial helper for manifest.json *schema* correctness — not a
Mozilla tool, and not a check of Mozilla's Add-on Policies (that's a
different skill in this suite: `firefox-addon-policy-check`). A manifest that
passes every check here can still be rejected on policy grounds, and facts
about the schema can drift as Firefox evolves — always also run `web-ext
lint` and load the extension via `about:debugging` before trusting it's
submission-ready.

## Two modes

### Mode A: scaffolding a new manifest.json

Ask (conversationally, not necessarily all at once) whatever of this you
don't already know from context:

- Extension name and one-line description.
- Manifest V2 or V3? Default to recommending V3 unless they have a concrete
  reason to want V2 (existing MV2 codebase, a dependency on an MV2-only key).
  Explain briefly why if they don't specify: MV3 is where Firefox and every
  other browser are investing, but Firefox doesn't implement extension
  service workers regardless of version, so `background.scripts` still works
  fine under MV3.
- What permissions/host access does it actually need? Push back gently on
  `<all_urls>` if they haven't said why they need it — ask what URLs or APIs
  are actually involved.
- Does it need a background script, a toolbar button/popup, an options page?
- Will it collect or transmit any data leaving the browser? If yes, don't
  guess at `data_collection_permissions` here — point them at the
  `firefox-addon-data-taxonomy` skill for that specific piece, then fold the
  result back into the manifest you're building.

Start from the **default template** in `references/manifest-schema-notes.md`
(cross-browser MV3). It already has both background keys, `gecko.id`,
`data_collection_permissions` and `strict_min_version` 140, so the result
loads in Firefox and Chrome and doesn't hit AMO's signing blockers. Remove
the keys the extension doesn't use, and adjust from there:

- Fill in a real `gecko.id` (`name@example.org`-shaped or a `{GUID}`). It's
  mandatory for MV3 signing, and worth setting for MV2 too so AMO doesn't
  hand out a random GUID on first signing.
- Replace `"required": ["none"]` with the taxonomy result if any data leaves
  the device.
- If the user only targets Firefox, drop `service_worker` (and `side_panel`).
- If they need MV2, use the MV2 shapes from the same file.

The same file has the exact shape of every key under MV2 vs MV3.

After writing it, run the linter on your own output (Mode B), and then
`web-ext lint` (below), before handing it to the user — cheap insurance
against a copy-paste mistake.

### Mode B: linting an existing manifest.json

```bash
python3 <skill_dir>/scripts/lint_manifest.py <path-to-manifest-or-extension-root> --json
```

This checks things like: mandatory keys present; `default_locale`/`_locales`
pairing; `content_security_policy` and `web_accessible_resources` shaped
correctly for the declared `manifest_version` (these are two of the most
common "why won't Firefox load my extension" bugs when porting between MV2
and MV3); `action` vs `browser_action` matching the manifest version;
`background.persistent: true` under MV3 (hard error); `gecko.id` format and
presence; `data_collection_permissions` key names being valid taxonomy
values (not their business logic — that's `firefox-addon-data-taxonomy`).

Findings come with a severity: `error` (Firefox will refuse to load this or
AMO's validator will reject it), `warn` (works, but likely friction), `info`.
Report all three, but lead with the errors — those are the ones actually
blocking the user, not just stylistic.

If the user is migrating MV2 → MV3, run the linter, then walk through each
error explaining the MV2 shape they have versus the MV3 shape they need,
using `references/manifest-schema-notes.md` as the source of truth for both.

## Run web-ext lint

`web-ext lint` runs addons-linter, the same validator AMO runs on every
upload, so it's the closest you can get to AMO's verdict on the package
before submitting. Run it yourself; don't just tell the user to.

1. **Find it.** Use `web-ext` if it's on the PATH, or
   `<project>/node_modules/.bin/web-ext` if the project has it installed.
2. **Run it** on the directory that holds the `manifest.json` that will be
   shipped (the build output, if the project has a build step):
   ```bash
   web-ext lint --source-dir <extension_root> --output json --boring
   ```
   The JSON has `summary` (`errors`, `warnings`, `notices` counts) and an
   array for each, with `code`, `message`, `description` and `file`/`line`
   where known.
3. **If it isn't installed**, don't skip it silently. Ask the user whether
   to run `npx web-ext lint ...` (which downloads web-ext from npm) or to
   add it with `npm install --save-dev web-ext`, and say the check wasn't
   run until one of those happens.
4. **Report errors first.** AMO rejects an upload that has linter errors.
   Warnings often matter for review too (e.g. `UNSUPPORTED_API`,
   `MISSING_DATA_COLLECTION_PERMISSIONS`).
5. **Expected warning:** a cross-browser manifest with both
   `background.scripts` and `background.service_worker` gets
   `MANIFEST_FIELD_UNSUPPORTED` for `service_worker` as a *warning*. That's
   fine; Firefox just ignores the key. Without `scripts` it's an *error*.
6. **When web-ext and this suite's scripts disagree, web-ext wins.** Say so
   rather than defending the heuristic.

## When you're not sure

Firefox's actual behavior is the real spec; MDN and this reference file are
both just documentation of it, and documentation can lag behind reality or
be wrong. If a finding here contradicts what the user is actually observing
in Firefox, trust Firefox and say so rather than insisting the lint is right.
