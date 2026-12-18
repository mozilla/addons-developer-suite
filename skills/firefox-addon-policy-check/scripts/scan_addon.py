#!/usr/bin/env python3
"""
scan_addon.py — heuristic pattern-matcher for Mozilla add-on policy risks.

NOT AN OFFICIAL MOZILLA TOOL. Not affiliated with or endorsed by Mozilla.
This is a plain regex/heuristic scanner, not a policy compliance checker.
A clean run means "nothing obvious tripped the heuristics" — it does NOT
mean the extension complies with Mozilla's Add-on Policies, and it does NOT
predict what an AMO reviewer will decide. Only Mozilla's actual review
process can determine that. See references/policy-checklist.md for what
each check does and doesn't cover.

Usage:
    python3 scan_addon.py <path-to-extension-root> [--json]

Exits 0 always (findings are informational, not pass/fail).
"""
import argparse
import json
import os
import re
import sys

SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", ".cache", "__pycache__",
    "coverage", ".venv", "venv",
}
CODE_EXTS = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".html", ".htm"}
VENDOR_HINTS = re.compile(
    r"(^|/)(vendor|third[-_]?party|lib|libs|dist|min)(/|$)", re.I
)

MINER_SIGNATURES = [
    "coinhive", "cryptonight", "authedmine", "webminepool", "coin-hive",
    "crypto-loot", "stratum+tcp", "monero", "minergate",
]

FINDINGS = []

# Firefox compatibility, not policy: APIs that Chrome-oriented guidance (and
# the agents that follow it) reach for, but that Firefox does not implement.
# Firefox reads `chrome.*` as an alias, so code using these loads fine and
# then fails at runtime. Sourced from MDN's WebExtensions API list; re-check
# there if Firefox adds any of them.
COMPAT_SECTION = "Firefox compatibility (not a policy clause)"
CHROME_ONLY_APIS = [
    (
        re.compile(r"\b(?:chrome|browser)\.offscreen\b"),
        "`offscreen` API",
        "Firefox has no offscreen documents. Its MV3 background runs as an "
        "event page with full DOM access, so DOM, audio or clipboard work can "
        "run in the background script itself. Feature-detect "
        "(`if (browser.offscreen)`) and fall back.",
    ),
    (
        re.compile(r"\b(?:chrome|browser)\.sidePanel\b"),
        "`sidePanel` API",
        "Firefox uses the `sidebar_action` manifest key and "
        "`browser.sidebarAction` instead. Declare both `side_panel` and "
        "`sidebar_action` for a cross-browser sidebar, and feature-detect "
        "which API to call.",
    ),
    (
        re.compile(r"\b(?:chrome|browser)\.tabCapture\b"),
        "`tabCapture` API",
        "Firefox has no `tabCapture`. The closest option is "
        "`navigator.mediaDevices.getDisplayMedia()` from an extension page, "
        "where the user picks the tab. Feature-detect and fall back.",
    ),
    (
        re.compile(r"\b(?:chrome|browser)\.desktopCapture\b"),
        "`desktopCapture` API",
        "Firefox has no `desktopCapture`. Use "
        "`navigator.mediaDevices.getDisplayMedia()` from an extension page.",
    ),
    (
        re.compile(r"\bidentity\.getAuthToken\b"),
        "`identity.getAuthToken()`",
        "Firefox does not implement `getAuthToken` (it is tied to the signed-in "
        "Chrome account). Use `identity.launchWebAuthFlow()` with "
        "`identity.getRedirectURL()`, which works in both browsers.",
    ),
    (
        re.compile(r"\bLanguageModel\s*\.\s*(?:create|availability|params)\b"
                   r"|\bai\.languageModel\b"),
        "Prompt API (`LanguageModel`)",
        "Firefox has no Prompt API. Feature-detect "
        "(`'LanguageModel' in self`) and give the feature a fallback or hide "
        "it, and say in the listing that it needs Chrome's built-in AI if "
        "there is no fallback.",
    ),
]
CHROME_ONLY_PERMISSIONS = {
    "offscreen": "offscreen documents",
    "sidePanel": "the side panel (use `sidebar_action` in Firefox)",
    "tabCapture": "tab capture",
    "desktopCapture": "desktop capture",
}
# Counts chrome.* call sites so we can suggest browser.* once, not per line.
CHROME_NAMESPACE_RE = re.compile(r"\bchrome\.(?!google|com\b)[a-z][A-Za-z]*\.")
CHROME_NAMESPACE_HITS = []  # (relpath, lineno)


def add_finding(policy, severity, path, line, message, snippet=""):
    FINDINGS.append(
        {
            "policy_section": policy,
            "severity": severity,  # "review" | "info"
            "file": path,
            "line": line,
            "message": message,
            "snippet": snippet.strip()[:200],
        }
    )


def iter_files(root, exts=None):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            if exts is None or os.path.splitext(fname)[1].lower() in exts:
                yield os.path.join(dirpath, fname)


def rel(root, path):
    return os.path.relpath(path, root)


def find_manifest(root):
    # Most extensions keep manifest.json at the root; some nest it one level
    # deep (e.g. src/). Search shallowly rather than assume root.
    candidates = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        depth = os.path.relpath(dirpath, root).count(os.sep)
        if depth > 2:
            continue
        if "manifest.json" in filenames:
            candidates.append(os.path.join(dirpath, "manifest.json"))
    return candidates


def check_manifest(root, manifest_path):
    path = rel(root, manifest_path)
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            raw = f.read()
        # manifest.json sometimes has trailing content Firefox tolerates less
        # strictly than JSON spec; try a straight parse first.
        manifest = json.loads(raw)
    except Exception as e:
        add_finding(
            "n/a", "info", path, None,
            f"Could not parse manifest.json as JSON ({e}). Skipping manifest checks.",
        )
        return

    bss = manifest.get("browser_specific_settings", {}) or {}
    gecko = bss.get("gecko", {}) or {}
    strict_min = gecko.get("strict_min_version")
    data_perms = gecko.get("data_collection_permissions")

    if data_perms is None:
        add_finding(
            "6.2 (User Consent and Control)", "review", path, None,
            "No `browser_specific_settings.gecko.data_collection_permissions` "
            "found. As of Nov 3, 2025, new extensions must declare their data "
            "collection via Firefox's built-in consent system (or implement a "
            "compliant custom consent flow for older Firefox versions). If this "
            "add-on transmits no data at all, declare `\"required\": [\"none\"]` "
            "explicitly rather than omitting the key.",
        )
    else:
        required = data_perms.get("required", [])
        optional = data_perms.get("optional", [])
        if "technicalAndInteraction" in required:
            add_finding(
                "6.2.2.3 (Technical & User Interaction Data)", "review", path, None,
                "`technicalAndInteraction` is listed under `required`, but the "
                "policy says this data type can only ever be optional/opt-out.",
            )
        add_finding(
            "6.2 (informational)", "info", path, None,
            f"Declared data_collection_permissions — required: {required or 'none'}, "
            f"optional: {optional or 'none'}. Verify this actually matches what the "
            "code transmits (see the network/data findings below) and that a "
            "human reviewer would agree the description covers it.",
        )

    permissions = list(manifest.get("permissions", []) or [])
    optional_permissions = list(manifest.get("optional_permissions", []) or [])
    host_perms = list(manifest.get("host_permissions", []) or []) + [
        p for p in permissions if "://" in p or p == "<all_urls>"
    ]
    broad = [p for p in host_perms if p in ("<all_urls>", "*://*/*")]
    if broad:
        add_finding(
            "4.1 (Development Practices — minimal permissions)", "review", path, None,
            f"Broad host permission(s) requested: {broad}. Policy 4.1 requires "
            "only requesting permissions the add-on actually needs — reviewers "
            "look for a clear functional reason for `<all_urls>`-style access.",
        )
    risky_perms = {"nativeMessaging", "management", "proxy", "debugger"}
    hit = sorted(set(permissions + optional_permissions) & risky_perms)
    if hit:
        add_finding(
            "4.1 (Development Practices — minimal permissions)", "info", path, None,
            f"Sensitive permission(s) present: {hit}. Not a violation by itself — "
            "just confirm each is necessary and disclosed, and re-check policy "
            "6.3 if `nativeMessaging` is used (its data flows are in-scope too).",
        )

    if "chrome_settings_overrides" in manifest:
        overrides = list(manifest["chrome_settings_overrides"].keys())
        add_finding(
            "1.1 (No Surprises — unexpected features)", "review", path, None,
            f"`chrome_settings_overrides` changes: {overrides}. Per policy 1.1, "
            "changes like these must be disclosed in the listing description AND "
            "opt-in via a dedicated in-add-on action — the install-time permission "
            "prompt does not count as opt-in.",
        )

    csp = manifest.get("content_security_policy")
    if csp:
        csp_str = json.dumps(csp)
        if re.search(r"unsafe-eval|unsafe-inline", csp_str):
            add_finding(
                "4.4 (must not relax CSP)", "review", path, None,
                "content_security_policy includes 'unsafe-eval' or "
                "'unsafe-inline', which relaxes the default protections the "
                "policy says add-ons must not weaken.",
                csp_str,
            )
        if re.search(r"https?://", csp_str):
            add_finding(
                "4.2 / 4.4 (remote code / CSP)", "review", path, None,
                "content_security_policy allows a remote (non-local) source — "
                "check this isn't being used to load remote code for execution.",
                csp_str,
            )

    chrome_only = sorted(
        set(permissions + optional_permissions) & set(CHROME_ONLY_PERMISSIONS)
    )
    for perm in chrome_only:
        add_finding(
            COMPAT_SECTION, "review", path, None,
            f"Permission `{perm}` is Chrome-only: Firefox has no API for "
            f"{CHROME_ONLY_PERMISSIONS[perm]}. Firefox ignores the unknown "
            "permission with a warning, but any code that relies on it will "
            "fail there. Feature-detect the API and provide a Firefox path.",
        )
    if "side_panel" in manifest and "sidebar_action" not in manifest:
        add_finding(
            COMPAT_SECTION, "review", path, None,
            "`side_panel` is declared without `sidebar_action`, so the "
            "extension has no sidebar in Firefox. Add a `sidebar_action` key "
            "pointing at the same page.",
        )

    user_scripts_perm = "userScripts" in permissions or "userScripts" in optional_permissions
    if user_scripts_perm:
        add_finding(
            "5 (User Scripts)", "review", path, None,
            "`userScripts` permission is present. This API is only for user "
            "script managers, only to run scripts the user explicitly installs — "
            "confirm that's what this extension does and that installed scripts "
            "are visible/removable by the user.",
        )


BUILD_TOOLS = {
    "webpack", "vite", "rollup", "esbuild", "parcel", "typescript", "tsup",
    "@babel/core", "terser", "wxt", "plasmo", "@crxjs/vite-plugin",
}


def check_build_for_amo(root):
    """3.1: an npm project with a build step should ship a build-for-amo script."""
    pkg_path = os.path.join(root, "package.json")
    if not os.path.isfile(pkg_path):
        return
    try:
        with open(pkg_path, "r", encoding="utf-8") as f:
            pkg = json.load(f)
    except Exception:
        return
    scripts = pkg.get("scripts", {}) or {}
    deps = set((pkg.get("devDependencies") or {})) | set((pkg.get("dependencies") or {}))
    has_build = "build" in scripts or bool(deps & BUILD_TOOLS)
    if not has_build or "build-for-amo" in scripts:
        return
    add_finding(
        "3.1 (source code submission)", "info", "package.json", None,
        "This npm project has a build step but no `build-for-amo` script. "
        "Adding one (Firefox 153+) lets AMO build the submitted source "
        "itself: it should go from a clean checkout to the exact uploaded "
        "package, e.g. `npm ci && npm run build && web-ext build ...`. "
        "Reviewers still need the source archive and written build steps.",
    )


REMOTE_URL_RE = re.compile(r"""["'`]https?://[^"'`\s]+["'`]""")
LOCALHOST_RE = re.compile(r"://(localhost|127\.0\.0\.1|0\.0\.0\.0)")


def scan_line_patterns(root, path, lineno, line):
    rp = rel(root, path)
    vendor = bool(VENDOR_HINTS.search(rp))

    if re.search(r"\beval\s*\(", line) or re.search(r"new\s+Function\s*\(", line):
        add_finding(
            "3.1 / 4.2 (remote/obscured code execution)",
            "info" if vendor else "review",
            rp, lineno,
            "Use of eval()/new Function() — legitimate uses exist, but Mozilla "
            "reviewers scrutinize dynamic code execution closely since it can "
            "hide what code actually does or execute remote code.",
            line,
        )

    m = re.search(r"""<script[^>]+src\s*=\s*["'](https?://[^"']+)["']""", line, re.I)
    if m and not LOCALHOST_RE.search(m.group(1)):
        add_finding(
            "4.2 (must not load remote code for execution)", "review", rp, lineno,
            f"Inline HTML loads a remote <script src=\"{m.group(1)}\">. Add-ons "
            "must be self-contained and must not load remote code.",
            line,
        )

    for pattern, api_name, advice in CHROME_ONLY_APIS:
        if pattern.search(line):
            add_finding(
                COMPAT_SECTION, "review", rp, lineno,
                f"Uses {api_name}, which Firefox does not support. The "
                f"extension still installs, but this code fails at runtime in "
                f"Firefox. {advice}",
                line,
            )

    if CHROME_NAMESPACE_RE.search(line):
        CHROME_NAMESPACE_HITS.append((rp, lineno))

    for sig in MINER_SIGNATURES:
        if sig in line.lower():
            add_finding(
                "7.2 (cryptocurrency miners prohibited)", "review", rp, lineno,
                f"String matching known cryptomining signature '{sig}'.",
                line,
            )
            break

    net_call = re.search(r"\b(fetch|XMLHttpRequest|axios(?:\.\w+)?|WebSocket)\s*\(", line)
    urls = REMOTE_URL_RE.findall(line)
    remote_urls = [u.strip("\"'`") for u in urls if not LOCALHOST_RE.search(u)]
    if net_call and remote_urls:
        add_finding(
            "6.1 / 6.2 (data transmission)", "info", rp, lineno,
            f"Outbound network call to a remote URL ({remote_urls[0]}). Not a "
            "violation on its own — but if this carries browsing activity, "
            "search terms, page/content data, or anything personally "
            "identifying, it needs to be covered by the manifest's "
            "data_collection_permissions AND a compliant consent flow (see "
            "policy-checklist.md §6).",
            line,
        )

    if re.search(r"webRequest|onBeforeRequest|declarativeNetRequest", line) and re.search(
        r"(affiliate|utm_|ref=|tag=)", line, re.I
    ):
        add_finding(
            "7.3 (monetization — affiliate tag insertion)", "review", rp, lineno,
            "Request interception combined with affiliate/tracking-looking "
            "query params — policy 7.3 prohibits rewriting page content/"
            "redirects to insert affiliate tags. Confirm this isn't doing that.",
            line,
        )

    if re.search(r"insertAdjacentHTML|createElement\(['\"]iframe['\"]\)", line) and re.search(
        r"(ad|advert|banner)", line, re.I
    ):
        add_finding(
            "7.1 (monetization — ad injection labeling)", "info", rp, lineno,
            "Possible ad-like DOM injection. Policy 7.1 requires injected ads "
            "be clearly identified as coming from the add-on.",
            line,
        )


LONG_MINIFIED_RE = re.compile(r".{500,}")


def scan_obfuscation_heuristic(root, path):
    rp = rel(root, path)
    if VENDOR_HINTS.search(rp):
        return  # third-party/vendored code is expected to be minified
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
    except Exception:
        return
    if not lines:
        return
    long_lines = sum(1 for l in lines if len(l) > 500)
    if len(lines) <= 3 and long_lines >= 1 and os.path.splitext(path)[1] in (".js", ".mjs", ".cjs"):
        add_finding(
            "3.1 (source code submission — obfuscation)", "info", rp, 1,
            "File is one or two very long lines — looks minified/bundled. Not a "
            "violation by itself (minification for size is explicitly allowed), "
            "but if this is first-party code, remember Mozilla needs the "
            "human-readable source + build steps at submission time. If it's a "
            "vendored library, move it under a vendor/lib folder and provide "
            "the release-tag source link the third-party-library-usage guide "
            "asks for.",
        )


def scan_code_files(root):
    for path in iter_files(root, CODE_EXTS):
        if VENDOR_HINTS.search(rel(root, path)):
            scan_obfuscation_heuristic(root, path)
            continue  # still worth the obfuscation heuristic, skip the rest
        scan_obfuscation_heuristic(root, path)
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                for lineno, line in enumerate(f, start=1):
                    scan_line_patterns(root, path, lineno, line)
        except Exception:
            continue


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", help="Path to the extension's source root")
    ap.add_argument("--json", action="store_true", help="Emit raw JSON instead of a summary")
    args = ap.parse_args()

    root = os.path.abspath(args.path)
    if not os.path.isdir(root):
        print(f"Not a directory: {root}", file=sys.stderr)
        sys.exit(1)

    manifests = find_manifest(root)
    if not manifests:
        add_finding(
            "n/a", "info", ".", None,
            "No manifest.json found within two directory levels of the given "
            "path. This scanner only understands WebExtension-style Firefox "
            "add-ons — confirm the path points at the extension source root.",
        )
    for m in manifests:
        check_manifest(root, m)

    scan_code_files(root)
    check_build_for_amo(root)

    if CHROME_NAMESPACE_HITS:
        first_file, first_line = CHROME_NAMESPACE_HITS[0]
        files = sorted({f for f, _ in CHROME_NAMESPACE_HITS})
        add_finding(
            COMPAT_SECTION, "info", first_file, first_line,
            f"{len(CHROME_NAMESPACE_HITS)} `chrome.*` API call site(s) across "
            f"{len(files)} file(s). Firefox supports `chrome.*` (callbacks) as "
            "an alias, so this is not a bug. For new code, `browser.*` with "
            "promises works in Firefox and in current Chrome (148+); pick one "
            "style and use it consistently.",
        )

    result = {
        "disclaimer": (
            "UNOFFICIAL, third-party heuristic scanner. Not built, run, or "
            "endorsed by Mozilla. These findings are pattern matches, not a "
            "compliance determination — a clean result does not mean Mozilla "
            "will approve this add-on, and every finding needs human judgment "
            "against the actual policy text at "
            "https://extensionworkshop.com/documentation/publish/add-on-policies/"
        ),
        "root": root,
        "manifests_found": [rel(root, m) for m in manifests],
        "findings": FINDINGS,
        "counts": {
            "review": sum(1 for f in FINDINGS if f["severity"] == "review"),
            "info": sum(1 for f in FINDINGS if f["severity"] == "info"),
        },
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"UNOFFICIAL heuristic scan of: {root}")
        print(result["disclaimer"])
        print()
        if not manifests:
            print("No manifest.json found — is this a Firefox WebExtension?")
        print(f"{result['counts']['review']} item(s) worth reviewing, "
              f"{result['counts']['info']} informational note(s).\n")
        for f in FINDINGS:
            loc = f["file"] + (f":{f['line']}" if f["line"] else "")
            label = f["policy_section"]
            if label != COMPAT_SECTION:
                label = f"policy {label}"
            print(f"[{f['severity'].upper()}] {loc} — {label}")
            print(f"    {f['message']}")
            if f["snippet"]:
                print(f"    > {f['snippet']}")
            print()


if __name__ == "__main__":
    main()
