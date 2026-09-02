#!/usr/bin/env python3
"""
scan_third_party_libs.py — finds third-party libraries bundled with an
extension (via package.json and vendored files) so the developer can build
the "Notes for Reviewers" library link table AMO submission asks for.

This does NOT fetch or verify the correct version-tagged source URL for any
library — it only detects that something is there and, where possible, what
version it claims to be. Per Mozilla's Third Party Library Usage guide, the
developer must still find and paste the actual release-tag link (not a CDN
link, not a link to `master`/`main`) for each one. This script cannot do that
lookup for you reliably, and guessing a repo URL wrong is worse than leaving
it blank for a human to fill in.

Usage:
    python3 scan_third_party_libs.py <extension-root> [--json]
"""
import argparse
import json
import os
import re
import sys

SKIP_DIRS = {".git", "node_modules", ".cache", "__pycache__", "coverage"}
VENDOR_DIR_RE = re.compile(r"(^|/)(vendor|third[-_]?party|lib|libs)(/|$)", re.I)

# name -> regex list to try against filenames/content for a version string
KNOWN_LIBS = [
    "jquery", "lodash", "underscore", "react", "react-dom", "vue", "angular",
    "moment", "dayjs", "bootstrap", "popper", "chart.js", "chartjs", "d3",
    "three.js", "threejs", "tensorflow", "axios", "sortablejs", "fontawesome",
    "font-awesome", "materialize", "foundation", "handlebars", "mustache",
    "backbone", "ember", "socket.io", "howler", "gsap", "modernizr",
    "pdf.js", "pdfjs", "mammoth", "papaparse", "sheetjs", "xlsx.js", "marked",
    "showdown", "highlight.js", "highlightjs", "prism.js", "prismjs",
    "codemirror", "ace-editor", "dompurify", "sanitize-html", "crypto-js",
    "cryptojs", "jszip", "file-saver", "filesaver", "uuid",
]
VERSION_RE = re.compile(r"v?(\d+\.\d+\.\d+(?:[-.][0-9A-Za-z]+)*)")


def rel(root, path):
    return os.path.relpath(path, root)


def scan_package_json(root):
    pkg_path = os.path.join(root, "package.json")
    if not os.path.isfile(pkg_path):
        return []
    try:
        with open(pkg_path, "r", encoding="utf-8") as f:
            pkg = json.load(f)
    except Exception as e:
        return [{"error": f"Could not parse package.json: {e}"}]

    out = []
    for section in ("dependencies", "bundledDependencies", "bundleDependencies"):
        deps = pkg.get(section)
        if isinstance(deps, dict):
            for name, version in deps.items():
                out.append({
                    "source": section,
                    "name": name,
                    "declared_range": version,
                    "note": (
                        "Confirm the exact resolved version actually bundled "
                        "(check package-lock.json/yarn.lock/pnpm-lock.yaml), "
                        "then link the release-tag source on the library's "
                        "official repo -- not npm, not a CDN, not `main`/`master`."
                    ),
                })
    dev = pkg.get("devDependencies")
    if isinstance(dev, dict) and dev:
        out.append({
            "source": "devDependencies",
            "name": "(see package.json)",
            "declared_range": None,
            "note": (
                f"{len(dev)} devDependencies declared. These usually aren't "
                "bundled into the shipped extension (build tools, test "
                "libs) -- but if your bundler pulls any of them into the "
                "output, they need a source link too. Check your build "
                "output, don't assume."
            ),
        })
    return out


def scan_vendor_files(root):
    findings = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        rp = rel(root, dirpath)
        in_vendor_dir = bool(VENDOR_DIR_RE.search(rp))
        for fname in filenames:
            if not fname.endswith((".js", ".css", ".min.js", ".min.css")):
                continue
            lower = fname.lower()
            hit_name = next((lib for lib in KNOWN_LIBS if lib.replace(".", "") in lower.replace(".", "")), None)
            if not hit_name and not in_vendor_dir:
                continue
            path = os.path.join(dirpath, fname)
            version = None
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    head = f.read(500)
                m = VERSION_RE.search(head)
                if m:
                    version = m.group(1)
                if not hit_name:
                    for lib in KNOWN_LIBS:
                        if lib.replace(".", "") in head.lower().replace(".", ""):
                            hit_name = lib
                            break
            except Exception:
                pass
            if hit_name or in_vendor_dir:
                findings.append({
                    "file": rel(root, path),
                    "suspected_library": hit_name or "unknown (in a vendor/lib-looking directory)",
                    "version_guess": version,
                    "note": (
                        "Provide the release-tag link to this exact version on the "
                        "library's official source, per the Third Party Library "
                        "Usage guide -- and confirm it wasn't hand-modified."
                    ),
                })
    return findings


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = os.path.abspath(args.path)
    if not os.path.isdir(root):
        print(f"Not a directory: {root}", file=sys.stderr)
        sys.exit(1)

    result = {
        "disclaimer": (
            "UNOFFICIAL detector. It can tell you *something* looks like a "
            "third-party library; it cannot verify the exact version, confirm "
            "the file is unmodified, or produce the correct release-tag link. "
            "All of that is still on the developer, per "
            "https://extensionworkshop.com/documentation/publish/third-party-library-usage/"
        ),
        "npm_dependencies": scan_package_json(root),
        "vendored_files": scan_vendor_files(root),
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(result["disclaimer"], "\n")
        print(f"npm dependencies ({len(result['npm_dependencies'])}):")
        for d in result["npm_dependencies"]:
            print(f"  - {d}")
        print(f"\nVendored files ({len(result['vendored_files'])}):")
        for v in result["vendored_files"]:
            print(f"  - {v}")


if __name__ == "__main__":
    main()
