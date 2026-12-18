#!/usr/bin/env python3
"""
lint_manifest.py — checks a Firefox WebExtension manifest.json for
*technical/schema* problems (wrong shape for its manifest_version, keys that
don't exist in Firefox, missing mandatory keys). This is NOT a policy
compliance checker — see the firefox-addon-policy-check skill for that, and
firefox-addon-data-taxonomy for the data_collection_permissions taxonomy.

Facts here come from MDN's manifest.json documentation and Mozilla's
browser_specific_settings docs as of when this script was written. Firefox's
actual implementation is the ground truth — this script (and `web-ext lint`,
which you should also run) are both just approximations of it.

Usage:
    python3 lint_manifest.py <path-to-manifest.json-or-extension-root> [--json]
"""
import argparse
import json
import os
import re
import sys

FINDINGS = []


def add(severity, message):
    # severity: "error" (will not load / will be rejected by AMO's validator)
    #           "warn"  (works, but likely to cause review friction or bugs)
    #           "info"  (worth knowing)
    FINDINGS.append({"severity": severity, "message": message})


def load_manifest(path):
    if os.path.isdir(path):
        candidate = os.path.join(path, "manifest.json")
        if not os.path.isfile(candidate):
            # look one level down too
            for entry in os.listdir(path):
                sub = os.path.join(path, entry, "manifest.json")
                if os.path.isfile(sub):
                    candidate = sub
                    break
        path = candidate
    if not os.path.isfile(path):
        print(f"Could not find manifest.json at or under: {path}", file=sys.stderr)
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    # manifest.json is allowed to contain // comments, which json.loads
    # chokes on. Strip full-line and trailing // comments naively — good
    # enough for linting, not a general-purpose JSONC parser.
    stripped = re.sub(r"(?m)^\s*//.*$", "", raw)
    stripped = re.sub(r"(?<!:)//.*$", "", stripped, flags=re.M)
    try:
        return json.loads(stripped), path
    except json.JSONDecodeError as e:
        print(f"manifest.json is not valid JSON: {e}", file=sys.stderr)
        sys.exit(1)


GECKO_ID_EMAIL_RE = re.compile(r"^[a-zA-Z0-9\-._]{0,80}@[a-zA-Z0-9\-._]+$")
GECKO_ID_GUID_RE = re.compile(
    r"^\{[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\}$"
)
DATA_TAXONOMY_KEYS = {
    "none", "authenticationInfo", "bookmarksInfo", "browsingActivity",
    "financialAndPaymentInfo", "healthInfo", "locationInfo",
    "personalCommunications", "personallyIdentifyingInfo", "searchTerms",
    "technicalAndInteraction", "websiteActivity", "websiteContent",
}


def lint(manifest):
    mv = manifest.get("manifest_version")
    if mv is None:
        add("error", "`manifest_version` is missing — it's mandatory (must be 2 or 3).")
    elif mv not in (2, 3):
        add("error", f"`manifest_version` is {mv!r} — Firefox only supports 2 or 3.")

    for key in ("name", "version"):
        if key not in manifest:
            add("error", f"`{key}` is missing — it's mandatory in every manifest.json.")

    has_locales_dir = os.path.isdir(
        os.path.join(os.path.dirname(manifest.get("__path__", "")), "_locales")
    ) if manifest.get("__path__") else None
    default_locale = manifest.get("default_locale")
    if has_locales_dir is True and not default_locale:
        add("error", "A `_locales` directory exists but `default_locale` is not set — "
                      "it's mandatory whenever `_locales` is present.")
    if has_locales_dir is False and default_locale:
        add("error", f"`default_locale` is set to {default_locale!r} but no `_locales` "
                      "directory exists next to manifest.json — it must be absent otherwise.")

    # background shape
    bg = manifest.get("background")
    if bg is not None:
        has_fallback = "scripts" in bg or "page" in bg
        if "service_worker" in bg and not has_fallback:
            add("error", "`background.service_worker` is set with no `background.scripts` or "
                        "`background.page`. Firefox doesn't support extension background "
                        "service workers (Firefox bug 1573659), so in Firefox this extension "
                        "runs no background code at all. Add `\"scripts\": [\"<same file>\"]` "
                        "next to `service_worker`: Firefox uses `scripts`, Chrome uses "
                        "`service_worker`, and the same manifest works in both. (`web-ext "
                        "lint` reports this as MANIFEST_FIELD_UNSUPPORTED, an error.)")
        if mv == 3 and has_fallback and "service_worker" not in bg:
            add("info", "MV3 `background` has `scripts`/`page` but no `service_worker`. Fine "
                        "for Firefox; if this extension should also run in Chrome, add "
                        "`\"service_worker\"` pointing at the same file (Chrome needs it and "
                        "ignores `scripts`).")
        if mv == 3 and bg.get("persistent") is True:
            add("error", "`background.persistent: true` is not allowed in Manifest V3 — "
                          "MV3 background pages default to non-persistent (event pages) and "
                          "setting this explicitly to true is an error.")
        if "page" in bg and "scripts" in bg:
            add("error", "`background` has both `page` and `scripts` — only one may be used.")

    # action vs browser_action
    if mv == 3 and "browser_action" in manifest:
        add("error", "`browser_action` is present but this is a Manifest V3 manifest — "
                      "MV3 uses `action` instead.")
    if mv == 2 and "action" in manifest:
        add("error", "`action` is present but this is a Manifest V2 manifest — "
                      "MV2 uses `browser_action` (or `page_action`) instead.")

    if "side_panel" in manifest and "sidebar_action" not in manifest:
        add("warn", "`side_panel` is Chrome-only; Firefox ignores it, so this extension has no "
                     "sidebar in Firefox. Add `sidebar_action` with `default_panel` pointing at "
                     "the same page.")

    # host_permissions only valid in MV3
    if "host_permissions" in manifest and mv == 2:
        add("warn", "`host_permissions` is set, but it's an MV3-and-above key — in Manifest "
                     "V2, host match patterns belong in `permissions` instead.")

    # content_security_policy shape must match manifest_version
    csp = manifest.get("content_security_policy")
    if csp is not None:
        if mv == 3 and isinstance(csp, str):
            add("error", "`content_security_policy` is a string, but Manifest V3 requires an "
                          "object, e.g. `{\"extension_pages\": \"...\"}`.")
        if mv == 2 and isinstance(csp, dict):
            add("error", "`content_security_policy` is an object, but Manifest V2 requires a "
                          "plain string.")
        csp_str = json.dumps(csp)
        if "unsafe-eval" in csp_str and mv == 3:
            add("error", "`'unsafe-eval'` in an MV3 CSP is not allowed — MV3 `script-src` may "
                          "only contain `'self'`, `'none'`, or `'wasm-unsafe-eval'`.")
        if "unsafe-inline" in csp_str:
            add("error", "`'unsafe-inline'` is not a supported CSP keyword for extensions in "
                          "either manifest version — it will be rejected.")
        if re.search(r"script-src[^;]*https?://", csp_str) and mv == 3:
            add("error", "MV3's `extension_pages` CSP can't allow a remote https:// source in "
                          "script-src — only `'self'`, `'none'`, `'wasm-unsafe-eval'` (plus a "
                          "localhost allowance during development) are permitted.")
        if not re.search(r"object-src", csp_str) and mv == 2:
            add("info", "No `object-src` directive — optional from Firefox 106, but omitting "
                         "it causes the whole custom CSP to be ignored in older Firefox "
                         "versions. Consider adding `object-src 'self'` for compatibility.")

    # web_accessible_resources shape must match manifest_version
    war = manifest.get("web_accessible_resources")
    if war is not None:
        if mv == 3 and war and not isinstance(war[0], dict):
            add("error", "`web_accessible_resources` looks like the Manifest V2 shape (a flat "
                          "array of paths). MV3 requires an array of objects, each with "
                          "`resources` and either `matches` or `extension_ids`.")
        if mv == 2 and war and isinstance(war[0], dict):
            add("error", "`web_accessible_resources` looks like the Manifest V3 shape (array "
                          "of objects). MV2 requires a flat array of resource path strings.")

    # browser_specific_settings / gecko
    bss = manifest.get("browser_specific_settings", {}) or {}
    gecko = bss.get("gecko", {}) or {}
    gecko_id = gecko.get("id")
    if mv == 3 and not gecko_id:
        add("error", "No `browser_specific_settings.gecko.id` set. An explicit extension ID "
                      "is mandatory for signing Manifest V3 extensions on addons.mozilla.org — "
                      "AMO does not assign one automatically the way it does for MV2.")
    if gecko_id and not (GECKO_ID_EMAIL_RE.match(gecko_id) or GECKO_ID_GUID_RE.match(gecko_id)):
        add("error", f"`browser_specific_settings.gecko.id` = {gecko_id!r} doesn't match either "
                      "accepted format: an email-like string (`name@example.org`) or a "
                      "{GUID} in braces.")
    if mv == 2 and not gecko_id:
        add("info", "No `browser_specific_settings.gecko.id` set. Optional for Manifest V2, "
                     "but recommended — without it AMO assigns a random GUID on first signing, "
                     "which makes it harder to manage updates/storage across reinstalls.")

    data_perms = gecko.get("data_collection_permissions")
    if data_perms is None:
        add("warn", "No `browser_specific_settings.gecko.data_collection_permissions` set. "
                     "Firefox requires this for new extensions submitted to AMO from Nov 3, "
                     "2025 — even to declare that the extension collects nothing "
                     "(`\"required\": [\"none\"]`). Use the firefox-addon-data-taxonomy skill "
                     "to work out what belongs here.")
    else:
        for bucket in ("required", "optional"):
            for key in data_perms.get(bucket, []) or []:
                if key not in DATA_TAXONOMY_KEYS:
                    add("error", f"`data_collection_permissions.{bucket}` contains {key!r}, "
                                  "which isn't one of Firefox's taxonomy keys.")
        if "technicalAndInteraction" in (data_perms.get("required") or []):
            add("error", "`technicalAndInteraction` is in `required`, but this data type must "
                          "always be optional/opt-out, never required.")
        if "none" in (data_perms.get("required") or []) and len(data_perms.get("required") or []) > 1:
            add("error", "`data_collection_permissions.required` mixes `\"none\"` with other "
                          "data types — `none` must be the only value if used.")

    # dangling default_locale info already covered; sanity-check icons format
    icons = manifest.get("icons")
    if icons is not None and not isinstance(icons, dict):
        add("error", "`icons` should be an object mapping pixel sizes (as strings) to image "
                      "paths, e.g. `{\"48\": \"icon.png\"}`.")

    return FINDINGS


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", help="Path to manifest.json, or the extension root containing it")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    manifest, resolved_path = load_manifest(args.path)
    manifest["__path__"] = resolved_path
    findings = lint(manifest)
    manifest.pop("__path__", None)

    counts = {sev: sum(1 for f in findings if f["severity"] == sev) for sev in ("error", "warn", "info")}
    result = {
        "disclaimer": (
            "UNOFFICIAL schema linter, not a Mozilla tool and not a policy compliance check. "
            "It approximates Firefox's manifest.json requirements based on MDN/Extension "
            "Workshop documentation, which can change. Always also run `web-ext lint` and, "
            "ideally, load the extension temporarily in Firefox before submitting."
        ),
        "manifest_path": resolved_path,
        "manifest_version_detected": manifest.get("manifest_version"),
        "findings": findings,
        "counts": counts,
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(result["disclaimer"])
        print(f"\nLinting: {resolved_path}  (manifest_version={result['manifest_version_detected']})")
        print(f"{counts['error']} error(s), {counts['warn']} warning(s), {counts['info']} info note(s).\n")
        for f in findings:
            print(f"[{f['severity'].upper()}] {f['message']}\n")


if __name__ == "__main__":
    main()
