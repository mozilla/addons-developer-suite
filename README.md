# Addons Developer Suite

A set of [Claude Skills](https://docs.claude.com) for Firefox add-on
development: an entry skill that layers Firefox and AMO rules on top of
[Modern Web Guidance](https://github.com/GoogleChrome/modern-web-guidance),
plus four specialist skills for policy compliance, manifest.json correctness,
data-collection taxonomy, and AMO submission — including automated signing
via `web-ext sign`.

> [!IMPORTANT]
> **This suite is unofficial.** It is not built, reviewed, or endorsed by
> Mozilla, and nothing in it is affiliated with the Mozilla add-ons team or
> addons.mozilla.org (AMO). Every skill here is a heuristic aid grounded in
> Mozilla's *published* documentation at the time it was written — it is not
> a substitute for reading the actual policies, running Mozilla's own
> tooling (`web-ext lint`), or going through AMO's real review process. **A
> clean result from any skill in this suite is not a guarantee that Mozilla
> will approve an add-on** — only Mozilla's own reviewers can determine that.

## Skills

| Skill | What it does |
|---|---|
| [`firefox-extensions`](./skills/firefox-extensions) | Entry point. Holds only what differs in Firefox (both background keys, `gecko.id`, `data_collection_permissions`, `browser.*`, Chrome-only APIs and their Firefox replacements, `web-ext lint`) and routes to the four skills below. Defers to Modern Web Guidance for general web and extension patterns, overrides its `chrome-extensions` pack where Firefox or AMO differ. |
| [`firefox-addon-policy-check`](./skills/firefox-addon-policy-check) | Scans an extension's source for patterns that commonly violate Mozilla's [Add-on Policies](https://extensionworkshop.com/documentation/publish/add-on-policies/) — permission scope, remote code loading, CSP relaxation, data collection & consent, monetization rules, source/obfuscation requirements, and "No Surprises" feature disclosure. Also flags Chrome-only APIs. Offers to populate the Permissions table in `AMO.md`. |
| [`firefox-addon-manifest-scaffold`](./skills/firefox-addon-manifest-scaffold) | Scaffolds a new `manifest.json`, or lints an existing one for schema problems — MV2/MV3 shape mismatches, missing `gecko.id`, invalid CSP/`web_accessible_resources`, `action` vs. `browser_action` mistakes. |
| [`firefox-addon-data-taxonomy`](./skills/firefox-addon-data-taxonomy) | Classifies what data an add-on collects into Mozilla's `data_collection_permissions` taxonomy, decides required vs. optional, drafts the manifest snippet and a compliant consent page. Offers to populate the Data collection section in `AMO.md`. |
| [`firefox-addon-amo-submission`](./skills/firefox-addon-amo-submission) | Drafts the AMO listing (name, summary, description) and Notes for Reviewers (testing credentials, source/build steps, third-party library table). Runs `submit_to_amo.py` to sign and submit after showing a full preview and receiving explicit confirmation. |

The skills hand off to each other: policy-check findings feed the taxonomy
helper, taxonomy output feeds the manifest scaffolder, and the submission
helper reuses findings from all three. Everything flows into `AMO.md` — a
single project file that tracks the submission from first draft to signing.

## Installing

### On another machine (recommended)

```bash
npx github:mozilla/addons-developer-suite
```

This auto-detects Claude Code and/or Cursor and copies the skills into the
right directories. No global install needed.

```bash
npx addons-developer-suite --claude   # Claude Code only  (~/.claude/skills/)
npx addons-developer-suite --cursor   # Cursor only       (~/.cursor/rules/)
npx addons-developer-suite --list     # show detected tools and target paths
```

### Manual

Copy any skill directory (the one containing `SKILL.md`) into wherever your
tool loads skills from:

- **Claude Code:** `~/.claude/skills/<skill-name>/`
- **Cursor:** `~/.cursor/rules/<skill-name>.md` (paste the `SKILL.md` content)

## Submitting to AMO

The suite includes `skills/firefox-addon-amo-submission/scripts/submit_to_amo.py`
— a Python script that turns a filled-in `AMO.md` into a `web-ext sign`
call.

```bash
# Always preview first
python3 skills/firefox-addon-amo-submission/scripts/submit_to_amo.py \
    <extension-root> --dry-run

# Submit only after reviewing the preview
python3 skills/firefox-addon-amo-submission/scripts/submit_to_amo.py \
    <extension-root>
```

The script reads credentials from the environment — never from files:

```bash
export WEB_EXT_API_KEY=…
export WEB_EXT_API_SECRET=…
export AMO_BASE_URL=https://addons.allizom.org/api/v5/   # staging
# export AMO_BASE_URL=https://addons.mozilla.org/api/v5/ # production (default)
```

> **Important:** `AMO_BASE_URL` must include `/api/v5/`. Without it, web-ext
> hits the HTML site instead of the API and fails immediately with a JSON
> parse error.

Get API credentials at:
- Production: https://addons.mozilla.org/en-US/developers/addon/api/key/
- Staging: https://addons.allizom.org/en-US/developers/addon/api/key/

### AMO.md

Each extension project should have an `AMO.md` at its root — the living
document that tracks the submission. Copy the template from the suite root:

```bash
cp <suite-root>/AMO.md <extension-root>/AMO.md
```

The skills fill in `AMO.md` incrementally as you work:

| Section | Written by |
|---|---|
| Listing (name, summary, description, license, categories) | `firefox-addon-amo-submission` |
| Permissions table | `firefox-addon-policy-check` |
| Data collection | `firefox-addon-data-taxonomy` |
| Notes for Reviewers | `firefox-addon-amo-submission` |

When all sections are filled and the pre-submission checklist is checked off,
`submit_to_amo.py` reads `AMO.md` and builds the submission metadata automatically.

## Repo layout

```
addons-developer-suite/
├── skills/
│   ├── firefox-extensions/
│   │   └── SKILL.md
│   ├── firefox-addon-policy-check/
│   │   ├── SKILL.md
│   │   ├── references/policy-checklist.md
│   │   └── scripts/scan_addon.py
│   ├── firefox-addon-manifest-scaffold/
│   │   ├── SKILL.md
│   │   ├── references/manifest-schema-notes.md
│   │   └── scripts/lint_manifest.py
│   ├── firefox-addon-data-taxonomy/
│   │   ├── SKILL.md
│   │   ├── references/taxonomy.md
│   │   └── references/consent-page-requirements.md
│   └── firefox-addon-amo-submission/
│       ├── SKILL.md
│       ├── references/submission-checklist.md
│       └── scripts/
│           ├── submit_to_amo.py      — signs and submits via web-ext
│           └── scan_third_party_libs.py
├── *.skill         — packaged copy of each skills/<name>/ (built, see below)
├── AMO.md          — submission project file template
├── bin/
│   └── install.js  — npx installer for Claude Code / Cursor
├── tools/
│   └── package-skills.mjs — rebuilds the *.skill archives
└── package.json
```

The `*.skill` files at the root are generated from `skills/`. After changing
anything under `skills/`, rebuild and commit them together:

```bash
npm run package-skills   # rebuild every <name>.skill
npm run check-skills     # exit 1 if any archive is stale, missing or orphaned
```

The archives are built deterministically, so an unchanged skill produces
byte-identical output and `check-skills` is safe to run in CI.

Each skill is self-contained: `SKILL.md` contains the triggering description
and instructions; `scripts/` holds the scanners and submission tooling (Python,
no dependencies beyond the standard library); `references/` holds the policy,
schema, and taxonomy text the skill cites from so it quotes Mozilla's actual
wording instead of paraphrasing from memory.

## Keeping this current

Mozilla revises the Add-on Policies, the manifest.json schema, and the data
collection taxonomy over time. The `references/` files in each skill were
accurate as of when they were written, sourced directly from
[extensionworkshop.com](https://extensionworkshop.com/documentation/publish/add-on-policies/)
and [MDN](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json).
If Mozilla changes something these skills check for, update the relevant
`references/*.md` file (and, if the check itself changed shape, the matching
script) — don't trust the skills over the live documentation.

## License

MPL-2.0 — see [`LICENSE`](./LICENSE).
