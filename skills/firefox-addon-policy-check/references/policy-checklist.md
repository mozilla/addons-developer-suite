# Mozilla Add-on Policies — checklist for the scanner

Source: https://extensionworkshop.com/documentation/publish/add-on-policies/
(fetched from the canonical repo, dated 2026-04-30 — the live version at the time this
skill was written). Section numbers below match the official page's numbering, so
findings can cite the exact clause.

This file exists so the report can quote the real policy text instead of a
paraphrase. If the user wants certainty about the current wording, tell them to
re-check the live page — Mozilla can and does revise this document.

## 1. No Surprises

Users must be able to tell what the add-on does from its listing, with no
unexpected behavior after install.

- **1.1 Unexpected features** — any feature unrelated to the add-on's stated
  primary function (especially one that changes the homepage, new tab page,
  search engine, or otherwise touches privacy/security) must be: (a) disclosed
  in the description, (b) opt-in (not on by default — a permissions prompt at
  install does not count as opt-in), (c) clearly attributed to the add-on by
  name in the opt-in UI.
  - *What the scanner can check*: `chrome_settings_overrides` (homepage,
    search provider, new tab) in manifest.json; whether any code path flips
    such a setting without a visible, dedicated user action.
  - *What needs a human*: whether the listing description actually mentions it.

## 2. Content

- Trademark: "Firefox" in the add-on name must follow "`<Add-on name> for
  Firefox`".
- Must comply with Mozilla's Acceptable Use Policy.
- Must disclose when payment is required for functionality.
- Forks must be clearly distinguished from the original (name + meaningful
  difference).
- An add-on whose *sole* purpose is to promote/install/launch an outside
  website, app, or add-on is not permitted.
- Themes: no low-quality/stretched/blank/misaligned images, no duplicates.
  - *What the scanner can check*: name pattern, presence of a description
    file. Most of this section needs a human.

## 3. Submission Guidelines

- Must function only as described; testing instructions/credentials must be
  provided if login is required.
- Update submissions addressing review feedback must not bundle unrelated
  changes.
- **3.1 Source Code Submission** — transpiled/minified/machine-generated code
  is allowed, but Mozilla must be able to review the pre-transform source, plus
  build instructions. Obfuscated code, or code that hides what it does, is
  never allowed — even minification for size is fine, obfuscation to hide
  intent is not.
  - For npm projects, a `build-for-amo` script in `package.json` (Firefox
    153+) lets AMO build the submitted source itself; it complements the
    source archive and written build steps rather than replacing them.
  - *What the scanner can check*: whether an npm project with a build step
    has a `build-for-amo` script; heuristics for obfuscated-looking code
    outside of clearly-marked vendor/lib directories (single huge line,
    unusual identifier entropy, `eval`/`Function` construction from encoded
    strings). This is a heuristic, not proof of obfuscation — plenty of
    legitimate minified code will look similar, and it can't see whether the
    developer actually provided source to Mozilla during submission.

## 4. Development Practices

- **4.1** Only request permissions actually needed.
- **4.2** Must be self-contained; must not load remote code for execution.
- **4.3** Must not load/redirect to a remote new-tab page.
- **4.4** Must not relax web page security headers (e.g. CSP).
- **4.5** Must encrypt data in transit.
- **4.6** Avoid redundant code/files.
- **4.7** Must not harm Firefox performance/stability.
- **4.8** Only release versions of third-party libraries, unmodified. See the
  Third Party Library Usage guide — reviewers need a link to the exact
  released file (tag, not `master`/CDN) for every bundled third-party library.
  - *What the scanner can check*: `content_security_policy` values that add
    `unsafe-eval`/`unsafe-inline`/remote hosts; `<script src="http...">`
    pointing off-origin; `eval`/`new Function`/string-based `setTimeout`;
    fetching remote script and `eval`-ing the response; presence of bundled
    library files/`package.json` deps (flagged as a reminder to supply
    version-tagged source links, not proof of a violation).

## 5. User Scripts

`userScripts` API is only for user-script-manager extensions, and only to run
*user-installed* scripts — never to extend the manager's own functionality.
Users must explicitly install each script and be able to see/remove them.

- *What the scanner can check*: presence of `userScripts` permission/API
  usage — flagged for a human to confirm the extension actually is a script
  manager with an explicit per-script install action.

## 6. Data Collection and Transmission Disclosure and Control

"Data transmission" = any data collected/used/transferred/shared/handled
*outside* the add-on or local browser (native messaging included).

- **6.1 Prohibited**: transmitting/intercepting search terms bound for a
  third-party search provider; transmitting any "ancillary" data not required
  for the stated functionality; transmitting browsing activity except as the
  add-on's actual primary function.
- **6.2 User consent and control**: the user needs a clear way to control data
  transmission — either a custom consent flow, or Firefox's built-in consent
  UI via `browser_specific_settings.gecko.data_collection_permissions` in
  manifest.json (required for Firefox 140+/Android 142+ as of Nov 3, 2025 for
  new extensions).
  - Manifest declares `data_collection_permissions.required` / `.optional`,
    using the taxonomy keys: `personallyIdentifyingInfo`, `healthInfo`,
    `financialAndPaymentInfo`, `authenticationInfo`, `personalCommunications`,
    `locationInfo`, `browsingActivity`, `websiteContent`, `websiteActivity`,
    `searchTerms`, `bookmarksInfo`, `technicalAndInteraction`, or `"none"`.
  - `technicalAndInteraction` may only ever be optional, never required.
  - If the add-on collects/transmits nothing, manifest should declare
    `required: ["none"]`.
  - **6.2.1 Personal data is opt-in**: explicit affirmative consent required
    before transmission; if the core feature can't work without it, the user
    must be offered "consent or uninstall", not a degraded silent mode.
  - **Implicit consent exception**: only for AMO-hosted add-ons where the
    transmission is a direct one-off result of a single explicit user action
    (e.g. a button click), the listing/UI already make the data flow obvious,
    the data sent is limited to exactly what the user acted on, and it excludes
    persistent identifiers/analytics/ads IDs.
  - **Technical & interaction data is opt-out**: must be toggleable during the
    initial consent experience; declining must not break functionality.
- **6.3 Additional privacy protocols**: no leaking local/user-specific info to
  sites or other apps (e.g. via native messaging); nothing from private
  browsing may be persisted; nothing that lets a site correlate a user across
  sessions/containers.
  - *What the scanner can check*: whether `data_collection_permissions` exists
    at all and what it declares; code patterns that read `document.cookie`,
    history/bookmarks/tabs APIs, form/keystroke data, geolocation, etc. and
    then send it over `fetch`/`XHR`/`WebSocket`/`native messaging` to a
    non-local destination; whether search-related APIs/interception combine
    with outbound network calls; storage writes inside
    `browser.extension.inIncognitoContext`/private-browsing checks. All of
    this is "here's a data flow that touches something sensitive, go look" —
    the scanner has no way to know if consent UI exists or what the listing
    says.

## 7. Monetization

- **7.1** Ads injected into page content must be clearly labeled as coming
  from the add-on.
- **7.2** Cryptocurrency miners are prohibited outright.
- **7.3** Rewriting page content/redirects to insert affiliate tags is not
  permitted; affiliate links inside the add-on's *own* UI, clearly labeled as
  the add-on's, are fine.
  - *What the scanner can check*: known miner library/keyword signatures;
    DOM-injection of ad-like elements into arbitrary page content; regex/URL
    rewriting that inserts affiliate/tracking params via `webRequest`/content
    scripts.

## 8. Security, Compliance and Blocking

Add-ons (AMO-hosted or not) must be secure and well-maintained, and manage all
interactions with the web/browser/OS safely. Non-compliance can lead to
rejection or blocking, with or without advance notice depending on severity/
intent. Mozilla can also suspend developer accounts.

- *What the scanner can check*: nothing specific beyond what's already flagged
  under sections 3, 4, 6 and 7 — this section is really "the sum of the
  others, enforced."

---

**Reminder for whoever is writing the report**: every clause above that says
"needs a human" or "reviewers need X" is not something pattern-matching over a
codebase can resolve. Say so plainly in the report rather than implying the
scan covered it.
