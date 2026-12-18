# manifest.json schema notes (Firefox-focused)

Sourced from MDN's `manifest.json` documentation and Mozilla's
`browser_specific_settings` docs. This is a reference for scaffolding and
linting — not the Add-on Policies (that's the `firefox-addon-policy-check`
skill) and not the data-collection taxonomy (that's `firefox-addon-data-taxonomy`).

## Default template (cross-browser MV3)

Start every new extension from this shape unless the user says otherwise.
It loads in Firefox and in Chrome from the same files, and already has the
three keys AMO blocks on (`gecko.id`, `data_collection_permissions`, and a
background Firefox can run). Drop the keys the extension doesn't need
(`background`, `action`, `options_ui`, the sidebar keys) rather than leaving
empty ones.

```json
{
  "manifest_version": 3,
  "name": "My Extension",
  "version": "1.0.0",
  "description": "One line that says what it does.",
  "icons": { "48": "icons/icon-48.png", "96": "icons/icon-96.png" },
  "background": {
    "scripts": ["background.js"],
    "service_worker": "background.js"
  },
  "action": {
    "default_title": "My Extension",
    "default_popup": "popup/popup.html"
  },
  "options_ui": { "page": "options/options.html", "open_in_tab": false },
  "permissions": ["storage"],
  "host_permissions": [],
  "browser_specific_settings": {
    "gecko": {
      "id": "my-extension@example.org",
      "strict_min_version": "140.0",
      "data_collection_permissions": { "required": ["none"] }
    },
    "gecko_android": { "strict_min_version": "142.0" }
  }
}
```

Notes on the defaults:

- **Both background keys.** Firefox runs `scripts` (as an event page) and
  ignores `service_worker`; Chrome does the opposite. Pointing both at the
  same file means the background code must work in both: no
  `importScripts()` (list extra files in `scripts`, or bundle), no
  service-worker lifecycle events, state kept in `storage`.
- **`strict_min_version` 140 / 142.** That is where Firefox's built-in
  data-collection consent starts, so no custom consent page is needed. If
  the user must support older Firefox (e.g. 128 ESR), lower it and build
  the consent page with `firefox-addon-data-taxonomy`.
- **`"required": ["none"]`** is only correct if nothing leaves the device.
  If anything is sent anywhere, classify it with `firefox-addon-data-taxonomy`
  before writing this key.
- **A sidebar** needs both keys, pointing at the same page, because Firefox
  has no `side_panel`:
  ```json
  "side_panel": { "default_path": "sidebar/sidebar.html" },
  "sidebar_action": { "default_panel": "sidebar/sidebar.html", "default_title": "My Extension" }
  ```
  Add the `sidePanel` permission only for Chrome; Firefox ignores it.
- **Firefox-only extension?** Drop `service_worker` and `side_panel`. Keep
  everything else.

## Mandatory keys, always

`manifest_version` (2 or 3), `name`, `version`. `default_locale` must be
present if and only if a `_locales` directory exists next to manifest.json.

## Choosing MV2 vs MV3

Firefox still supports both. MV3 is where Firefox (and every other browser)
is investing going forward, and `browser_specific_settings.gecko.id` becomes
mandatory under MV3 for signing. Default to MV3 for a new extension unless
the user has a specific reason to target MV2 (e.g. an existing MV2 codebase
they're not ready to port, or a dependency on an MV2-only key like
`browser_action`, `page_action`, or the old flat `web_accessible_resources`
array).

## browser_specific_settings.gecko

```json
"browser_specific_settings": {
  "gecko": {
    "id": "@your-extension-name",
    "strict_min_version": "115.0",
    "data_collection_permissions": { "required": ["none"] }
  }
}
```

- `id`: either `name@example.org`-shaped (recommended, doesn't have to be a
  real email) or a `{GUID}`. Optional for MV2 (but recommended — otherwise
  AMO assigns a random one on first signing, complicating future updates).
  **Mandatory for MV3** signing.
- `strict_min_version`: Firefox versions before 115 (or 128 if not counting
  ESR) can't verify current extension signatures at all (root cert expired
  March 2025) — don't set anything below that unless there's a specific
  reason to. If the extension uses Firefox's built-in data-collection consent
  UI, `strict_min_version` needs to be 140+ (and `gecko_android.strict_min_version`
  142+) for that feature to be available; see `firefox-addon-data-taxonomy`.
- `data_collection_permissions`: mandatory for new extensions submitted to
  AMO from Nov 3, 2025 — even `{"required": ["none"]}` if nothing is
  collected. Get the right keys from `firefox-addon-data-taxonomy` rather than
  guessing; this scaffolder just checks the key names are spelled right and
  that `technicalAndInteraction` isn't marked required.

## background

```json
// MV2
"background": { "scripts": ["background.js"] }

// MV3 — Firefox doesn't support extension service workers, so give it a
// scripts fallback even if you also add a service_worker for other browsers
"background": {
  "scripts": ["background.js"],
  "service_worker": "background.js"
}
```

`persistent: true` is a hard error under MV3 (event pages only). Firefox
picks `scripts`/`page` over `service_worker` regardless of manifest version,
because it doesn't implement extension service workers at all — this isn't a
bug in your manifest, just a Firefox limitation worth knowing about if you're
also targeting Chrome.

## action (MV3) vs browser_action/page_action (MV2)

MV3 uses `action`. MV2 uses `browser_action` (or the rarer `page_action`).
Using the wrong one for the declared `manifest_version` is a hard error, not
just a style issue — Firefox will reject the key.

```json
// MV3
"action": {
  "default_icon": { "16": "icons/icon16.png", "32": "icons/icon32.png" },
  "default_title": "My Extension",
  "default_popup": "popup/popup.html"
}
```

## permissions vs host_permissions

MV2 puts everything — API permissions and host match patterns alike — in one
`permissions` array. MV3 splits them: `permissions` for API permissions
(`storage`, `tabs`, `cookies`, ...), `host_permissions` for URL match
patterns (`"*://*.example.com/*"`, `"<all_urls>"`). Putting a host pattern
in MV3's `permissions` array instead of `host_permissions` won't error, but
it's not how MV3 is meant to be structured and can confuse reviewers reading
the manifest — keep them separated.

Only request what the extension actually uses (`<all_urls>` is a magnet for
extra review scrutiny — see the policy checker's permissions finding).

## content_security_policy

```json
// MV2 — a plain string
"content_security_policy": "script-src 'self'; object-src 'self'"

// MV3 — an object; only extension_pages and sandbox keys exist
"content_security_policy": {
  "extension_pages": "script-src 'self'; object-src 'self'"
}
```

MV3's `extension_pages.script-src` may only contain `'self'`, `'none'`, or
`'wasm-unsafe-eval'` — no remote hosts, no `'unsafe-eval'`, no `'unsafe-inline'`,
no hashes. MV2 allows more (remote `https://` sources, `'unsafe-eval'`) but
the *Add-on Policies* prohibit relying on that latitude to load remote code —
schema-legal isn't the same as policy-compliant. Always include `object-src`
under MV2; from Firefox 106 it's optional, but omitting it makes Firefox
ignore your entire custom CSP on older versions and fall back to the default.

## web_accessible_resources

```json
// MV2 — flat array of paths
"web_accessible_resources": ["images/icon.png"]

// MV3 — array of {resources, matches|extension_ids, use_dynamic_url?}
"web_accessible_resources": [
  { "resources": ["images/icon.png"], "matches": ["https://example.com/*"] }
]
```

Using the MV2 shape under `manifest_version: 3` (or vice versa) is a hard
error, not a warning.

## Quick scaffold checklist

Start from the default template above; this list is for checking it.

1. Pick MV2 or MV3.
2. `name`, `version`, `description`.
3. `browser_specific_settings.gecko.id` (+ `strict_min_version` if relevant)
   and, per the Nov 2025 requirement, `data_collection_permissions`.
4. `permissions` / `host_permissions` (MV3) — only what's actually used.
5. `background` if the extension needs long-lived logic, in the shape that
   matches the manifest version.
6. `action` (MV3) or `browser_action`/`page_action` (MV2) if there's a
   toolbar UI.
7. `icons`, `default_locale` (+ `_locales/` if localizing).
8. `content_security_policy` only if the default policy is insufficient —
   and only in ways the Add-on Policies actually allow.
9. `web_accessible_resources` only for files a web page or other extension
   genuinely needs to load directly.

After scaffolding or editing, run `web-ext lint` (the actual
Mozilla-maintained linter; see the skill's "Run web-ext lint" section) and
tell the user to load the extension temporarily in Firefox
(`about:debugging`) — this reference file is a heuristic aid, not a
substitute for either.
