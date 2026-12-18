#!/usr/bin/env python3
"""
submit_to_amo.py — turns AMO.md into a web-ext sign submission.

NOT AN OFFICIAL MOZILLA TOOL. Not affiliated with or endorsed by Mozilla.

Reads AMO.md (the project file written by the firefox-extensions skill suite),
builds the approval_notes for the AMO reviewer, shows you exactly what will be
submitted, and — only after your explicit "yes" — runs:

    web-ext sign --channel listed \\
        --source-dir <ext-root> \\
        --api-key $WEB_EXT_API_KEY \\
        --api-secret $WEB_EXT_API_SECRET \\
        --amo-metadata <tmp-metadata.json>

API keys are read from the environment only (WEB_EXT_API_KEY and
WEB_EXT_API_SECRET). They are NEVER written to disk.

NOTE — open question: the AMO submission API v5 supports setting
approval_notes through the version endpoint, but whether web-ext's
--amo-metadata flag actually passes them to that endpoint depends on
the installed web-ext version.  As of this writing (web-ext 8.x) the
flag is documented for name/summary/description; check
https://extensionworkshop.com/documentation/develop/web-ext-command-reference/
before relying on this. Reviewer notes that don't reach AMO will need
to be pasted into the submission form by hand.

Usage:
    python3 submit_to_amo.py <extension-root> [options]

    --amo-md PATH       Path to AMO.md (default: <extension-root>/AMO.md)
    --dry-run           Show what would be submitted; skip the actual call
    --attribution       Append "Prepared with the firefox-extensions skill
                        (unofficial)" to Notes for Reviewers (opt-in)

Environment variables required (unless --dry-run):
    WEB_EXT_API_KEY     AMO API key (JWT issuer)
    WEB_EXT_API_SECRET  AMO API secret (JWT secret)
    AMO_BASE_URL        AMO base URL (optional; defaults to production
                        https://addons.mozilla.org/api/v5/ — set to
                        https://addons.allizom.org/api/v5/ for staging.
                        IMPORTANT: include the /api/v5/ path suffix.
                        web-ext appends "addons/" to whatever you give it,
                        so https://addons.allizom.org (without /api/v5/)
                        resolves to the HTML site, not the API, and the
                        submission fails with a JSON parse error.)
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile


# ---------------------------------------------------------------------------
# AMO.md parser
# ---------------------------------------------------------------------------

def _strip_html_comment(text):
    """Remove <!-- … --> comment blocks (used for instructions in template)."""
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def _extract_section(md, heading):
    """
    Return the text under a ## heading (stops at the next ## or end of file).
    Heading match is case-insensitive, strips leading/trailing whitespace.
    Returns "" if the heading isn't found.
    """
    # Match "## heading" with optional trailing whitespace, then capture until next ##
    pattern = re.compile(
        r"^##\s+" + re.escape(heading) + r"\s*$(.+?)(?=^##\s|\Z)",
        re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )
    m = pattern.search(md)
    if not m:
        return ""
    # Drop the "---" rule that separates sections in the AMO.md template, so
    # it doesn't leak into the last field (e.g. categories, approval_notes).
    return re.sub(r"(?:\n\s*-{3,}\s*)+\Z", "", m.group(1).strip()).strip()


def _extract_subsection(section_text, heading):
    """
    Return the text under a ### heading within a section block.
    """
    pattern = re.compile(
        r"^###\s+" + re.escape(heading) + r"\s*$(.+?)(?=^###\s|\Z)",
        re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )
    m = pattern.search(section_text)
    return m.group(1).strip() if m else ""


def _is_todo(text):
    """True if a field still contains a TODO placeholder."""
    return bool(re.search(r"\bTODO\b", text, re.IGNORECASE))


class AMODocument:
    """Parsed representation of an AMO.md file."""

    def __init__(self, path):
        self.path = path
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
        md = _strip_html_comment(raw)

        listing = _extract_section(md, "Listing")
        self.name = _extract_subsection(listing, "Name")
        self.summary = _extract_subsection(listing, "Summary")
        self.description = _extract_subsection(listing, "Description")
        # SPDX license slug, e.g. "MIT" or "GPL-3.0-only"
        self.license = _extract_subsection(listing, "License")
        # Comma-separated AMO category slugs, e.g. "feeds-news-blogging, other"
        raw_cats = _extract_subsection(listing, "Categories")
        self.categories = [c.strip() for c in raw_cats.split(",") if c.strip()] if raw_cats else []

        self.permissions_table = _extract_section(md, "Permissions")

        data = _extract_section(md, "Data collection")
        self.data_snippet = _extract_subsection(data, "Manifest snippet")
        self.data_rationale = _extract_subsection(data, "Classification rationale")

        notes = _extract_section(md, "Notes for Reviewers")
        self.testing_creds = _extract_subsection(notes, "Testing credentials")
        self.source_and_build = _extract_subsection(notes, "Source and build")
        self.third_party_libs = _extract_subsection(notes, "Third-party libraries")

    def build_approval_notes(self, attribution=False):
        """
        Concatenate the reviewer-facing sections into a single approval_notes
        string for the AMO submission.
        """
        parts = []

        if self.testing_creds:
            parts.append("## Testing credentials\n\n" + self.testing_creds)

        if self.source_and_build:
            parts.append("## Source and build\n\n" + self.source_and_build)

        if self.third_party_libs:
            parts.append("## Third-party libraries\n\n" + self.third_party_libs)

        if attribution:
            parts.append(
                "_Prepared with the [firefox-extensions skill suite]"
                "(https://github.com/mozilla/addons-developer-suite) (unofficial)._"
            )

        return "\n\n---\n\n".join(parts)

    def missing_fields(self):
        """Return a list of field names that still contain TODO placeholders or are empty."""
        checks = {
            "Listing > Name": self.name,
            "Listing > Summary": self.summary,
            "Listing > Description": self.description,
            # Required by the AMO API for listed add-ons — web-ext sign returns
            # a 400 Bad Request if either is absent.
            "Listing > License (required for listed — SPDX slug, e.g. MIT, GPL-3.0-only)": self.license,
            "Listing > Categories (required for listed — e.g. feeds-news-blogging, other)": (
                ", ".join(self.categories) if self.categories else ""
            ),
            "Permissions table": self.permissions_table,
            "Notes > Testing credentials": self.testing_creds,
        }
        return [k for k, v in checks.items() if _is_todo(v) or not v]

    def third_party_todo_rows(self):
        """Return True if the third-party library table still has TODO rows."""
        return _is_todo(self.third_party_libs)


# ---------------------------------------------------------------------------
# Metadata JSON builder
# ---------------------------------------------------------------------------

def build_metadata(doc, attribution):
    """
    Build the JSON object passed to web-ext sign --amo-metadata.

    web-ext spreads this object as:
        { ...metaDataJson, version: { upload: uuid, ...metaDataJson.version } }
    before POSTing/PUTting to the AMO API.  Therefore addon-level fields
    (name, summary, description, categories, license) must be TOP-LEVEL keys —
    NOT wrapped under an "addon" key — or the API will never see them.

    Listing-text fields are included only when they don't contain TODO
    placeholders, so a partial AMO.md won't overwrite a live listing with
    placeholder text.

    Required fields for listed add-ons (staging enforces these):
      - version.license  (SPDX slug, e.g. "MIT", "GPL-3.0-only")
      - categories       (list of AMO category slugs, e.g. ["other"])
    Add a "### License" and "### Categories" subsection to AMO.md's Listing
    section and this builder will pick them up.
    """
    version_meta = {}
    approval = doc.build_approval_notes(attribution)
    if approval:
        version_meta["approval_notes"] = approval
    if doc.license and not _is_todo(doc.license):
        version_meta["license"] = doc.license.strip()

    # Addon-level fields must be top-level (not under an "addon" key)
    result = {}
    if doc.name and not _is_todo(doc.name):
        result["name"] = {"en-US": doc.name}
    if doc.summary and not _is_todo(doc.summary):
        result["summary"] = {"en-US": doc.summary}
    if doc.description and not _is_todo(doc.description):
        result["description"] = {"en-US": doc.description}
    if doc.categories:
        result["categories"] = [c.strip() for c in doc.categories if c.strip()]
    if version_meta:
        result["version"] = version_meta
    return result


# ---------------------------------------------------------------------------
# Preview printer
# ---------------------------------------------------------------------------

def print_preview(doc, metadata, attribution):
    bar = "=" * 70
    print(bar)
    print("AMO SUBMISSION PREVIEW — read carefully before confirming")
    print(bar)
    amo_base_url = os.environ.get("AMO_BASE_URL", "https://addons.mozilla.org")
    print(f"\nTarget:  {amo_base_url}")
    print(f"Source:  {doc.path}\n")

    print("--- Listing text ---")
    print(f"Name:       {doc.name or '(not set)'}")
    print(f"Summary:    {doc.summary or '(not set)'}")
    # License and categories are required by the AMO API for listed add-ons.
    # Showing them here lets the user catch missing values before confirming.
    lic = doc.license.strip() if doc.license and not _is_todo(doc.license) else "⚠ NOT SET"
    cats = ", ".join(doc.categories) if doc.categories else "⚠ NOT SET"
    print(f"License:    {lic}  (SPDX slug — required for listed)")
    print(f"Categories: {cats}  (required for listed)")
    desc_preview = (doc.description or "(not set)")[:200]
    if len(doc.description or "") > 200:
        desc_preview += "…"
    print(f"Description (first 200 chars):\n  {desc_preview}\n")

    print("--- Notes for Reviewers (approval_notes) ---")
    approval = metadata.get("version", {}).get("approval_notes", "")
    if approval:
        # Show first 600 chars
        preview = approval[:600]
        if len(approval) > 600:
            preview += f"\n  … ({len(approval) - 600} more characters)"
        print(preview)
    else:
        print("  (empty)")

    if attribution:
        print("\n  [Attribution line will be appended to Notes for Reviewers]")

    missing = doc.missing_fields()
    if missing:
        print("\n⚠ WARNING — these fields still contain TODO placeholders:")
        for f in missing:
            print(f"    • {f}")
        print("  Submitting with TODO fields may cause confusion or rejection.")

    if doc.third_party_todo_rows():
        print("\n⚠ WARNING — the third-party library table has TODO rows.")
        print("  Reviewers need release-tag links for every bundled library.")

    print(f"\n--- Metadata JSON (sent as --amo-metadata) ---")
    print(json.dumps(metadata, indent=2))
    print()


# ---------------------------------------------------------------------------
# Submission runner
# ---------------------------------------------------------------------------

def find_web_ext():
    """
    Return the path to web-ext if it is installed; None otherwise.
    Checks PATH first, then node_modules/.bin.
    """
    import shutil
    found = shutil.which("web-ext")
    if found:
        return found
    local = os.path.join("node_modules", ".bin", "web-ext")
    if os.path.isfile(local):
        return local
    return None


def run_submission(ext_root, metadata, dry_run):
    api_key = os.environ.get("WEB_EXT_API_KEY")
    api_secret = os.environ.get("WEB_EXT_API_SECRET")
    amo_base_url = os.environ.get("AMO_BASE_URL", "https://addons.mozilla.org")

    if not dry_run and (not api_key or not api_secret):
        print(
            "ERROR: WEB_EXT_API_KEY and WEB_EXT_API_SECRET must be set in the "
            "environment.\nGet them from https://addons.mozilla.org/en-US/developers/"
            "addon/api/key/\nThen run:\n"
            "  export WEB_EXT_API_KEY=…\n"
            "  export WEB_EXT_API_SECRET=…",
            file=sys.stderr,
        )
        sys.exit(1)

    web_ext = find_web_ext()
    if web_ext is None:
        print(
            "ERROR: web-ext is not installed.\n"
            "Install it with:  npm install --save-dev web-ext\n"
            "Or globally with: npm install --global web-ext",
            file=sys.stderr,
        )
        sys.exit(1)

    if not metadata:
        print(
            "WARNING: AMO.md produced no metadata to pass to web-ext.  "
            "The extension will be signed with no listing updates or reviewer notes.",
        )

    if dry_run:
        print(
            "[DRY RUN] Would run:\n  web-ext sign --channel listed "
            "--source-dir <ext-root> --amo-metadata <tmp>.json\n"
            "(no changes made)"
        )
        return

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False
    ) as tmp:
        json.dump(metadata, tmp, indent=2)
        tmp_path = tmp.name

    cmd = [
        web_ext, "sign",
        "--channel", "listed",
        "--source-dir", ext_root,
        "--api-key", api_key,
        "--api-secret", api_secret,
        "--amo-base-url", amo_base_url,
        "--amo-metadata", tmp_path,
    ]

    print("Running:", " ".join(
        # Redact the secret in the printed command
        c if c not in (api_key, api_secret) else "***" for c in cmd
    ))

    try:
        result = subprocess.run(cmd, check=False)
        exit_code = result.returncode
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    if exit_code != 0:
        print(f"\nweb-ext sign exited with code {exit_code}.", file=sys.stderr)
        sys.exit(exit_code)
    else:
        print(
            "\nSubmission complete.\n\n"
            "UNOFFICIAL REMINDER: a submitted extension is queued for Mozilla's "
            "review process, not automatically approved.  Check your email and "
            "https://addons.mozilla.org/en-US/developers/ for review status.\n"
            "If you receive review feedback, read it carefully before making "
            "changes — resubmissions should contain only what was requested."
        )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("ext_root", metavar="extension-root",
                    help="Path to the extension source directory")
    ap.add_argument("--amo-md", metavar="PATH",
                    help="Path to AMO.md (default: <extension-root>/AMO.md)")
    ap.add_argument("--dry-run", action="store_true",
                    help="Show what would be submitted; skip the actual call")
    ap.add_argument("--attribution", action="store_true",
                    help="Append 'Prepared with the firefox-extensions skill "
                         "(unofficial)' to Notes for Reviewers")
    args = ap.parse_args()

    ext_root = os.path.abspath(args.ext_root)
    if not os.path.isdir(ext_root):
        print(f"Not a directory: {ext_root}", file=sys.stderr)
        sys.exit(1)

    amo_md_path = args.amo_md or os.path.join(ext_root, "AMO.md")
    if not os.path.isfile(amo_md_path):
        print(
            f"AMO.md not found at: {amo_md_path}\n\n"
            "Create one by copying the template from the firefox-extensions suite:\n"
            "  cp <suite_dir>/AMO.md <extension-root>/AMO.md\n"
            "Then fill in each section with the help of the suite's skills.",
            file=sys.stderr,
        )
        sys.exit(1)

    print(
        "UNOFFICIAL — this script is not built, reviewed, or endorsed by Mozilla.\n"
        "It calls web-ext sign on your behalf after showing you a preview.\n"
        "Only Mozilla's review process decides whether the add-on is approved.\n"
    )

    # Fail fast: check credentials and web-ext *before* the preview so the
    # user doesn't read through a full preview only to hit a credential error.
    if not args.dry_run:
        api_key = os.environ.get("WEB_EXT_API_KEY")
        api_secret = os.environ.get("WEB_EXT_API_SECRET")
        if not api_key or not api_secret:
            print(
                "ERROR: WEB_EXT_API_KEY and WEB_EXT_API_SECRET must be set.\n"
                "  export WEB_EXT_API_KEY=…\n"
                "  export WEB_EXT_API_SECRET=…\n"
                "Get keys from: https://addons.mozilla.org/en-US/developers/addon/api/key/\n"
                "(staging keys are separate: https://addons.allizom.org/en-US/developers/addon/api/key/)",
                file=sys.stderr,
            )
            sys.exit(1)
        if find_web_ext() is None:
            print(
                "ERROR: web-ext is not installed.\n"
                "Install globally: npm install --global web-ext",
                file=sys.stderr,
            )
            sys.exit(1)

    doc = AMODocument(amo_md_path)
    metadata = build_metadata(doc, args.attribution)

    print_preview(doc, metadata, args.attribution)

    if args.dry_run:
        run_submission(ext_root, metadata, dry_run=True)
        return

    answer = input("Submit now? [yes/no]: ").strip().lower()
    if answer not in ("yes", "y"):
        print("Submission cancelled.")
        sys.exit(0)

    run_submission(ext_root, metadata, dry_run=False)


if __name__ == "__main__":
    main()
