---
name: firefox-addon-amo-submission
description: Drafts and reviews the non-code parts of an addons.mozilla.org (AMO) submission for a Firefox extension -- the listing name/summary/description (checked against Mozilla's "No Surprises" and Content policy clauses), and the "Notes for Reviewers" text (testing instructions/credentials, source-code build-reproduction steps, and a third-party library source-link table). Can also submit via `submit_to_amo.py` after showing a preview and receiving explicit confirmation. Use this whenever someone is about to submit or resubmit a Firefox extension to AMO, needs to write or fix their extension's store listing, is being asked by a reviewer for testing steps/source code/library links, or wants help with "notes for reviewers." Part of a Firefox add-on suite alongside firefox-addon-policy-check (code-level policy scan), firefox-addon-manifest-scaffold (manifest.json), and firefox-addon-data-taxonomy (data collection consent). UNOFFICIAL, not built or endorsed by Mozilla, and drafting clean submission paperwork here is no guarantee AMO will accept the add-on.
---

# Firefox AMO Submission Helper (unofficial)

## Say this up front

This drafts the paperwork around a submission — the listing copy and the
reviewer notes — based on Mozilla's published policies. It can file the
submission with AMO using `submit_to_amo.py`, but only after showing a full
preview and receiving your explicit "yes". It doesn't see the actual review
queue, and can't guarantee acceptance; only Mozilla's review process decides
that. Say this before drafting and repeat it when handing over the final draft.

## What this skill produces

Two deliverables, usually both:

1. **Listing text review/draft** — name, summary, description.
2. **Notes for Reviewers draft** — testing steps, source/build instructions,
   and a third-party library table.

## Listing text

Get (or write, if the user wants a first draft) the add-on's name, summary,
and description, then check it against `references/submission-checklist.md`
§"Listing text": does it name every feature that isn't obviously implied by
the description (per "No Surprises"), does "Firefox" in the name follow the
`<Add-on name> for Firefox` pattern, is any required payment disclosed, is a
fork clearly distinguished from its original, does the add-on do more than
just point at some other site/app/add-on. Flag gaps concretely — "the
description doesn't mention the new-tab override" is useful, "make sure it's
compliant" is not.

If this add-on has already been through `firefox-addon-policy-check`, reuse
its findings rather than re-deriving them — e.g. a flagged
`chrome_settings_overrides` change needs to show up in the listing text, not
just get fixed in code.

## Notes for Reviewers

1. **Testing info.** Ask whether any feature needs an account/login. If yes,
   the notes need working test credentials — a reviewer who can't log in
   generally means a rejection, not a benefit of the doubt.
2. **Source & build.** If the shipped code is minified/bundled/transpiled at
   all, draft the human-readable-source + build-reproduction section: exact
   tool versions, the build command, where the output lands, and confirmation
   that dependencies come from official registries or are included in the
   submitted package. See `references/submission-checklist.md` for what
   reviewers specifically check for here.

   If the project uses npm, also check `package.json` for a `build-for-amo`
   script (Firefox 153+), which lets AMO build the submitted source itself.
   If it's missing, offer to add one that goes from a clean checkout to the
   uploaded package, and test it: run it from a fresh copy of the source and
   compare the output with the package being submitted. Keep the written
   steps in the notes either way.
3. **Third-party libraries.** Run:
   ```bash
   python3 <skill_dir>/scripts/scan_third_party_libs.py <extension_root> --json
   ```
   This surfaces npm dependencies and vendored files that look like known
   libraries, with a guessed version where detectable. It does **not**
   produce the actual release-tag source link Mozilla requires — that needs
   a human to go find the real tagged file on the library's official repo
   (never a CDN link, never `master`/`main`). Turn the script's output into a
   table with columns: Library | Version | Where bundled | Source link
   (`TODO: fill in` for anything the script couldn't nail down), and be
   explicit with the user about which rows still need their input.
4. **If this is a correction/resubmission**, remind the user (per the
   checklist) to keep the diff scoped to what was actually requested.

## AMO.md project file

The extension project should have an `AMO.md` at its root — the living
document that tracks the submission. If it doesn't exist yet, offer to create
one by copying the template from the suite root:

```bash
cp <suite_dir>/AMO.md <extension_root>/AMO.md
```

As you draft listing text and reviewer notes, write the results directly into
the matching sections of `AMO.md`:
- Listing Name/Summary/Description → `## Listing`
- Notes for Reviewers → `## Notes for Reviewers`

The other specialist skills write their own sections:
- `firefox-addon-policy-check` → `## Permissions`
- `firefox-addon-data-taxonomy` → `## Data collection`

When all sections are filled and the pre-submission checklist in `AMO.md` is
checked off, the file is ready for `submit_to_amo.py`.

## Final check before handing off

Run `web-ext lint --source-dir <extension_root> --output json --boring` on
the package that will be uploaded. If it reports errors, say the add-on
isn't ready to submit (AMO rejects uploads with linter errors) and list
them. If `web-ext` isn't installed, ask before running it through `npx`,
and say plainly that the check wasn't run.

## Submitting

Once `AMO.md` is complete and `web-ext lint` is clean, offer to run
`submit_to_amo.py` with `--dry-run` first so the user can review the full
preview. Only proceed to a live submission after the user has seen the
preview and explicitly said to go ahead.

**Never pipe automatic confirmation to the script** (e.g. `echo "yes" | python3 submit_to_amo.py …`). The confirmation gate exists for the user, not the assistant. AMO submissions — even to staging — are actions visible to Mozilla's review queue and cannot be trivially undone. Always show the dry-run output, wait for the user's explicit go-ahead, and only then run the live submission.

```bash
# Step 1 — show the user the full preview
python3 <skill_dir>/firefox-addon-amo-submission/scripts/submit_to_amo.py \
    <extension_root> --dry-run

# Step 2 — only after the user confirms, run for real
python3 <skill_dir>/firefox-addon-amo-submission/scripts/submit_to_amo.py \
    <extension_root> [--attribution]
```

The script:
1. Reads `AMO.md` and builds the reviewer notes and listing metadata.
2. Prints a full preview of everything that will be submitted.
3. Pauses and asks for explicit confirmation before doing anything.
4. Only then calls `web-ext sign --channel listed` with the metadata.

It reads credentials and target server from the environment only — never from
files. Required:
```
export WEB_EXT_API_KEY=…
export WEB_EXT_API_SECRET=…
```
Optional (defaults to production if unset):
```
export AMO_BASE_URL=https://addons.allizom.org/api/v5/   # staging
export AMO_BASE_URL=https://addons.mozilla.org/api/v5/   # production (default)
```
**Important:** the URL must include `/api/v5/`. web-ext appends `addons/` to
whatever you provide, so omitting `/api/v5/` resolves to the HTML site rather
than the API and the submission fails immediately with a JSON parse error.

Get API credentials at https://addons.mozilla.org/en-US/developers/addon/api/key/
(staging credentials are separate — get them from https://addons.allizom.org/en-US/developers/addon/api/key/)

The preview always prints the target URL so it's clear before you confirm
whether you're hitting staging or production.

The `--attribution` flag appends "Prepared with the firefox-extensions skill
(unofficial)" to the reviewer notes — opt-in, never default.

Use `--dry-run` to show the preview without submitting:
```bash
python3 submit_to_amo.py <extension_root> --dry-run
```

## Handing off

Close with the disclaimer again, and mention: this doesn't replace actually
reading review feedback if/when it comes back, and the third-party-library
table specifically still needs the user's own verification before it's
submitted — don't let a mostly-filled-in table read as fully done.
