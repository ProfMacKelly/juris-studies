#!/usr/bin/env python3
"""Check GitBook navigation; report conservative, non-blocking diagnostics."""
import collections
import posixpath
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ENTRY = re.compile(r'^\s*[-*+]\s+\[.*?\]\((.+)\)\s*$')
INLINE = re.compile(r'(?<!\\)\]\((<?[^)\s<>]+>?)\s*(?:"[^"]*"\s*)?\)')
FOOTNOTE = re.compile(r'(?<!\\)\[\^([^\]\s]+)\]')
DEFINITION = re.compile(r'^\s*\[\^([^\]\s]+)\]:')


def local_target(source, dest):
    parsed = urlsplit(dest.strip().removeprefix("<").removesuffix(">"))
    if parsed.scheme or parsed.netloc or not parsed.path or parsed.path.startswith("/"):
        return None
    return posixpath.normpath(posixpath.join(posixpath.dirname(source), unquote(parsed.path)))


def navigation(summary, tracked):
    errors, pages, warnings = [], [], []
    external = 0
    for n, line in enumerate(summary.splitlines(), 1):
        if not re.match(r'^\s*[-*+]\s+', line):
            continue
        match = ENTRY.fullmatch(line)
        if not match:
            errors.append(f"SUMMARY.md:{n}: unrecognized navigation item")
            continue
        dest = re.sub(r'\s+"[^"]*"$', '', match[1]).strip()
        try:
            target = local_target("SUMMARY.md", dest)
        except ValueError:
            errors.append(f"SUMMARY.md:{n}: malformed navigation target")
            continue
        if target is None:
            external += 1
        elif target not in tracked:
            errors.append(f"SUMMARY.md:{n}: local target not tracked: {target}")
        elif target.endswith(".md"):
            pages.append(target)
    if not pages:
        errors.append("SUMMARY.md: no local Markdown pages")
    for path, count in collections.Counter(pages).items():
        if count > 1:
            warnings.append((path, 0, "duplicate navigation target"))
    return errors, sorted(set(pages)), warnings, external, len(pages)


def page_diagnostics(path, source, tracked):
    """Simple Markdown subset; unsupported syntax can produce false positives."""
    warnings, definitions, refs = [], set(), {}
    hint_depth = 0
    fence = None
    for n, line in enumerate(source.splitlines(), 1):
        marker = re.match(r'^\s*([\x60~]{3,})', line)
        if marker:
            char = marker[1][0]
            if fence is None:
                fence = char
            elif char == fence:
                fence = None
            continue
        if fence:
            continue
        if re.search(r'{%\s*hint\b', line):
            hint_depth += 1
        if re.search(r'{%\s*endhint\s*%}', line):
            hint_depth -= 1
        definition = DEFINITION.match(line)
        if definition:
            definitions.add(definition[1])
        for ref in FOOTNOTE.findall(line):
            refs.setdefault(ref, n)
        for m in INLINE.finditer(line):
            try:
                dest = local_target(path, m[1])
            except ValueError:
                continue
            if dest is not None and dest not in tracked and dest + "/README.md" not in tracked:
                warnings.append((path, n, "possible missing relative Markdown target"))
    for ref, n in refs.items():
        if ref not in definitions:
            warnings.append((path, n, "possible undefined footnote"))
    if hint_depth:
        warnings.append((path, 0, "possible unmatched hint block"))
    return warnings


def main():
    tracked = set(subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
                  .decode("utf-8").rstrip("\0").split("\0"))
    errors, pages, warnings, external, entries = navigation(
        (ROOT / "SUMMARY.md").read_text(encoding="utf-8"), tracked)
    for page in pages:
        try:
            warnings += page_diagnostics(page, (ROOT / page).read_text(encoding="utf-8"), tracked)
        except (OSError, UnicodeError):
            errors.append(f"{page}: could not read navigable page")
    for error in errors:
        print("ERROR:", error)
    print(f"Navigation: {entries} local Markdown entries, {len(pages)} distinct pages, "
          f"{external} non-file destinations skipped.")
    for kind, count in sorted(collections.Counter(w[2] for w in warnings).items()):
        print(f"Advisory: {count} {kind}")
    for path, line, kind in warnings[:30]:
        print(f"REVIEW: {path}:{line or '-'}: {kind}")
    if len(warnings) > 30:
        print(f"{len(warnings) - 30} more advisory findings (output capped).")
    print("No live HTTP, GitBook rendering, generated fragments, HTML/reusable includes, or legal checks.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
