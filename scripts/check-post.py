#!/usr/bin/env python3
"""Validate Jekyll post front matter and body conventions for tastebud.studio.

Runs on the Python 3 standard library only (no PyYAML), so it works on a stock
macOS python3 and on the ubuntu-latest GitHub Actions runner.

Usage:
    python3 scripts/check-post.py                 # all posts and drafts
    python3 scripts/check-post.py docs/_posts/2026-09-06-publican-quality-meats.md
    python3 scripts/check-post.py --strict        # treat warnings as errors

Exit codes: 0 = clean (or warnings only), 1 = errors found, 2 = bad usage.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS = REPO_ROOT / "docs"
CONFIG = REPO_ROOT / ".agent-config.yml"

REQUIRED_KEYS = ("title", "date", "last_modified_at", "categories", "tags", "excerpt", "toc")

# First post written with the full current front matter template. Posts dated
# before this are the legacy archive: they predate categories/last_modified_at
# and use space-separated tags, so structural problems there are warnings.
CURRENT_CONVENTION_SINCE = "2026-08-27"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TAG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MARKDOWN_IN_EXCERPT = re.compile(r"\*\*|`|\[|\]|^#{1,6}\s|^\s*>|\*", re.MULTILINE)


# --- minimal YAML subset parser (scalars, nested maps, scalar lists) ---------


def _scalar(value: str):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    lowered = value.lower()
    if lowered in ("true", "yes"):
        return True
    if lowered in ("false", "no"):
        return False
    if lowered in ("null", "~", ""):
        return None
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    return value


def parse_yaml(text: str):
    items = []
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        items.append((len(raw) - len(raw.lstrip(" ")), raw.strip()))

    root: dict = {}
    stack = [(-1, root)]
    for idx, (indent, content) in enumerate(items):
        while stack and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if content.startswith("- "):
            if isinstance(parent, list):
                parent.append(_scalar(content[2:]))
            continue
        if ":" not in content:
            continue
        key, _, value = content.partition(":")
        key, value = key.strip(), value.strip()
        if value:
            parent[key] = _scalar(value)
            continue
        nxt = items[idx + 1] if idx + 1 < len(items) else None
        is_list = bool(nxt and nxt[0] > indent and nxt[1].startswith("- "))
        child = [] if is_list else {}
        parent[key] = child
        stack.append((indent, child))
    return root


def split_front_matter(text: str):
    if not text.startswith("---"):
        return None, text
    end = text.find("\n---", 3)
    if end == -1:
        return None, text
    return text[3:end], text[end + 4 :]


# --- checks -----------------------------------------------------------------


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


def resolve_config() -> dict:
    """Resolve site settings for THIS blog, never for the shared .agent submodule.

    Precedence:
      1. .agent-config.yml at the parent repo root (the site repo)
      2. .agent-config.yml inside the site source directory (docs/)
      3. derived from the categories already used by existing posts
      4. empty (caller falls back to warnings instead of hard failures)
    """
    candidates = [CONFIG, DOCS / ".agent-config.yml"]
    for candidate in candidates:
        if candidate.is_file():
            data = parse_yaml(candidate.read_text(encoding="utf-8"))
            blog = data.get("blog") or {}
            cats = [c for c in (blog.get("categories") or []) if isinstance(c, str)]
            return {
                "source": str(candidate.relative_to(REPO_ROOT)),
                "categories": cats,
                "posts_dir": blog.get("posts_dir") or "docs/_posts",
                "drafts_dir": blog.get("drafts_dir") or "docs/_drafts",
            }

    derived: dict[str, int] = {}
    for post in sorted((DOCS / "_posts").glob("*.md")):
        fm_text, _ = split_front_matter(post.read_text(encoding="utf-8"))
        if fm_text is None:
            continue
        for cat in parse_yaml(fm_text).get("categories") or []:
            if isinstance(cat, str):
                derived[cat] = derived.get(cat, 0) + 1
    return {
        "source": "derived from existing posts (no .agent-config.yml found)",
        "categories": sorted(derived, key=lambda c: (-derived[c], c)),
        "posts_dir": "docs/_posts",
        "drafts_dir": "docs/_drafts",
    }


def check_file(path: Path, allowed_categories: set[str], report: Report) -> None:
    rel = path.relative_to(REPO_ROOT)
    text = path.read_text(encoding="utf-8")
    fm_text, body = split_front_matter(text)

    if fm_text is None:
        report.error(f"{rel}: missing or unterminated front matter block")
        return

    fm = parse_yaml(fm_text)
    is_draft = "_drafts" in path.parts

    prefix = path.name[:10]
    legacy = bool(DATE_RE.match(prefix)) and prefix < CURRENT_CONVENTION_SINCE

    def flag(msg: str) -> None:
        """Structural problems are errors for current posts, warnings for the archive."""
        (report.warn if legacy else report.error)(msg)

    for key in REQUIRED_KEYS:
        if key not in fm:
            flag(f"{rel}: front matter missing required key '{key}'")

    title = fm.get("title")
    if isinstance(title, str):
        if not title.strip():
            report.error(f"{rel}: title is empty")
        if not re.search(r'^title:\s*"', fm_text, re.MULTILINE):
            flag(f"{rel}: title should be wrapped in double quotes")

    date = fm.get("date")
    if isinstance(date, str):
        if not DATE_RE.match(date):
            flag(f"{rel}: date '{date}' is not YYYY-MM-DD")
        elif not is_draft and prefix != date:
            flag(f"{rel}: filename date '{prefix}' != front matter date '{date}'")
    elif date is not None:
        flag(f"{rel}: date must be a quoted YYYY-MM-DD string")

    if fm.get("last_modified_at") and fm.get("last_modified_at") != date:
        report.warn(f"{rel}: last_modified_at differs from date (fine if intentional)")

    if not is_draft:
        stem = path.stem
        slug = stem[11:] if len(stem) > 11 else ""
        if not SLUG_RE.match(slug):
            flag(f"{rel}: slug '{slug}' must be lowercase words separated by hyphens")

    cats = fm.get("categories") or []
    if not isinstance(cats, list) or not cats:
        flag(f"{rel}: categories must be a non-empty list")
    else:
        if len(cats) > 2:
            report.warn(f"{rel}: {len(cats)} categories; site convention is 1-2")
        if allowed_categories:
            for cat in cats:
                if cat not in allowed_categories:
                    flag(
                        f"{rel}: category '{cat}' not in .agent-config.yml "
                        f"({', '.join(sorted(allowed_categories))})"
                    )

    tags = fm.get("tags")
    if isinstance(tags, str):
        flag(f"{rel}: tags must be a list, one per line (found '{tags}')")
    elif not isinstance(tags, list) or not tags:
        flag(f"{rel}: tags must be a non-empty list")
    else:
        if not 2 <= len(tags) <= 6:
            report.warn(f"{rel}: {len(tags)} tags; site convention is 2-6")
        for tag in tags:
            if not isinstance(tag, str) or not TAG_RE.match(tag):
                flag(f"{rel}: tag '{tag}' must be lowercase and hyphenated")

    excerpt = fm.get("excerpt")
    if isinstance(excerpt, str):
        if not excerpt.strip():
            flag(f"{rel}: excerpt is empty")
        else:
            if MARKDOWN_IN_EXCERPT.search(excerpt):
                flag(f"{rel}: excerpt must be plain text (no markdown)")
            if len(excerpt) > 220:
                report.warn(f"{rel}: excerpt is {len(excerpt)} chars; keep it to 1-2 sentences")
            sentences = len(re.findall(r"[.!?](\s|$)", excerpt))
            if sentences > 2:
                report.warn(f"{rel}: excerpt has {sentences} sentences; keep it to 1-2")
    elif excerpt is not None:
        flag(f"{rel}: excerpt must be a string")

    header = fm.get("header") or {}
    teaser = header.get("teaser") if isinstance(header, dict) else None
    if teaser:
        if not isinstance(teaser, str) or not teaser.startswith("/assets/img/"):
            report.error(f"{rel}: teaser '{teaser}' must live under /assets/img/")
        elif not (DOCS / teaser.lstrip("/")).is_file():
            report.error(f"{rel}: teaser file not found: docs{teaser}")

    if fm.get("toc") is not True and len(body.split()) > 300:
        report.warn(f"{rel}: toc should be true for posts longer than ~300 words")

    if re.search(r"^#\s+\S", body, re.MULTILINE):
        flag(f"{rel}: body uses an H1 ('# '); the title is the H1, start at '##'")

    if not body.strip():
        report.error(f"{rel}: body is empty")
    else:
        for match in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", body):
            src = match.group(1).strip()
            if src.startswith(("http://", "https://")):
                continue
            if not (DOCS / src.lstrip("/")).is_file():
                report.error(f"{rel}: body image not found: docs{src}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Jekyll posts for tastebud.studio.")
    parser.add_argument("paths", nargs="*", help="post files (default: all posts and drafts)")
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    parser.add_argument(
        "--show-config",
        action="store_true",
        help="print the resolved site config and exit",
    )
    args = parser.parse_args()

    config = resolve_config()
    allowed = set(config["categories"])

    if args.show_config:
        print(f"config source : {config['source']}")
        print(f"posts dir     : {config['posts_dir']}")
        print(f"drafts dir    : {config['drafts_dir']}")
        print("categories    :")
        for cat in config["categories"]:
            print(f"  - {cat}")
        return 0

    if args.paths:
        targets = [Path(p).resolve() for p in args.paths]
    else:
        targets = sorted((REPO_ROOT / config["posts_dir"]).glob("*.md"))
        targets += sorted((REPO_ROOT / config["drafts_dir"]).glob("*.md"))

    if not targets:
        print("no posts found", file=sys.stderr)
        return 2

    report = Report()
    for path in targets:
        if not path.is_file():
            report.error(f"{path}: not a file")
            continue
        check_file(path, allowed, report)

    for msg in report.errors:
        print(f"ERROR   {msg}")
    for msg in report.warnings:
        print(f"WARNING {msg}")

    failed = bool(report.errors) or (args.strict and bool(report.warnings))
    print(
        f"\n{len(targets)} file(s) checked: "
        f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)"
    )
    print(f"categories from: {config['source']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
