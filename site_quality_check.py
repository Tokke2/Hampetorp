#!/usr/bin/env python3
"""Check generated pages for broken local links and missing image alt attributes.

External HTTP(S) links are probed as best-effort diagnostics: blocked or transient
responses are warnings, never an automatic rewrite or publication blocker.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

BASE = Path(__file__).resolve().parent
SITE_HOST = "tokke2.github.io"
SITE_PREFIX = "/Hampetorp"


class PageReferences(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.refs: list[tuple[str, str]] = []
        self.missing_alt: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        ident = values.get("id")
        if ident:
            self.ids.add(ident)
        if tag in {"a", "area"} and values.get("href"):
            self.refs.append(("href", values["href"] or ""))
        if tag in {"img", "script", "iframe", "source", "video", "audio", "link"}:
            attr = "href" if tag == "link" else "src"
            target = values.get(attr)
            if target:
                self.refs.append((attr, target))
        if tag == "img" and "alt" not in values:
            self.missing_alt.append(values.get("src") or "(bild utan src)")


class SiteAudit:
    def __init__(self, root: Path = BASE) -> None:
        self.root = root.resolve()
        self.parsers: dict[Path, PageReferences] = {}
        self.errors: list[str] = []
        self.external: set[str] = set()
        self.reference_count = 0

    def parser_for(self, page: Path) -> PageReferences:
        page = page.resolve()
        if page not in self.parsers:
            parser = PageReferences()
            parser.feed(page.read_text(encoding="utf-8", errors="replace"))
            self.parsers[page] = parser
        return self.parsers[page]

    def internal_target(self, raw: str, current: Path) -> tuple[Path, str] | None:
        parts = urlsplit(raw)
        if parts.scheme in {"mailto", "tel", "data", "javascript", "blob"}:
            return None
        if parts.scheme and parts.scheme not in {"http", "https"}:
            return None
        if parts.netloc and parts.hostname != SITE_HOST:
            if parts.scheme in {"http", "https"} or not parts.scheme:
                self.external.add(raw if parts.scheme else "https:" + raw)
            return None
        path = unquote(parts.path)
        if parts.netloc and parts.hostname == SITE_HOST:
            if path == SITE_PREFIX:
                path = "/"
            elif path.startswith(SITE_PREFIX + "/"):
                path = path[len(SITE_PREFIX):]
        if path.startswith("/"):
            path = path.lstrip("/")
            if path.startswith("Hampetorp/"):
                path = path[len("Hampetorp/"):]
            target = self.root / path
        elif path:
            target = current.parent / path
        else:
            target = current
        target = target.resolve()
        try:
            target.relative_to(self.root)
        except ValueError:
            self.errors.append(f"{current.relative_to(self.root)}: intern länk lämnar webbplatsroten: {raw}")
            return None
        if target.is_dir():
            target = target / "index.html"
        return target, unquote(parts.fragment)

    def run(self) -> tuple[list[str], set[str], int]:
        ignored = {".git", "node_modules", "__pycache__", ".venv", "build", "dist", "target"}
        pages = sorted(page for page in self.root.rglob("*.html")
                       if not any(part in ignored for part in page.relative_to(self.root).parts))
        for page in pages:
            parser = self.parser_for(page)
            rel = page.relative_to(self.root)
            for image in parser.missing_alt:
                self.errors.append(f"{rel}: img saknar alt-attribut: {image}")
            for _attr, raw in parser.refs:
                self.reference_count += 1
                resolved = self.internal_target(raw, page)
                if resolved is None:
                    continue
                target, fragment = resolved
                if not target.exists() or not target.is_file():
                    self.errors.append(f"{rel}: intern länk pekar på saknad fil: {raw}")
                    continue
                if fragment:
                    target_parser = self.parser_for(target) if target.suffix.lower() == ".html" else None
                    if target_parser is not None and fragment not in target_parser.ids:
                        self.errors.append(f"{rel}: fragment #{fragment} saknas i {target.relative_to(self.root)}")
        return self.errors, self.external, self.reference_count


def probe_external(url: str, timeout: float = 8.0) -> str | None:
    """Return a diagnostic for an unavailable URL; None means reachable."""
    headers = {"User-Agent": "Hampetorp-link-check/1.0", "Range": "bytes=0-0"}
    request = urllib.request.Request(url, headers=headers, method="HEAD")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return None if 200 <= response.status < 400 else f"HTTP {response.status}"
    except urllib.error.HTTPError as exc:
        if exc.code not in {403, 405, 429, 501}:
            return f"HTTP {exc.code}"
    except Exception:
        pass
    try:
        request = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read(1024)
            return None if 200 <= response.status < 400 else f"HTTP {response.status}"
    except urllib.error.HTTPError as exc:
        return f"HTTP {exc.code}"
    except Exception as exc:
        return type(exc).__name__


def check_external(urls: set[str]) -> list[str]:
    warnings: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(probe_external, url): url for url in sorted(urls)}
        for future in concurrent.futures.as_completed(futures):
            url = futures[future]
            try:
                result = future.result()
            except Exception as exc:
                result = type(exc).__name__
            if result:
                warnings.append(f"{url} — {result}")
    return sorted(warnings)


def write_summary(errors: list[str], warnings: list[str], count: int, page_count: int) -> None:
    lines = ["## Webbplatskontroll", f"Kontrollerade {page_count} HTML-sidor och {count} länkar."]
    lines.append(f"Interna fel och saknade bild-alt: {len(errors)}.")
    lines.append(f"Externa länkar med varning: {len(warnings)} (publicering blockeras inte av externa svar).")
    for heading, items in (("Fel", errors), ("Externa länkar att granska", warnings)):
        if items:
            lines.append(f"\n### {heading}")
            lines.extend(f"- {item}" for item in items)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as output:
            output.write("\n".join(lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-external", action="store_true", help="skip best-effort HTTP checks")
    args = parser.parse_args()
    audit = SiteAudit()
    errors, external, count = audit.run()
    warnings = [] if args.skip_external else check_external(external)
    page_count = len(list(BASE.rglob("*.html")))
    write_summary(errors, warnings, count, page_count)
    print(f"Kontrollerade {page_count} HTML-sidor och {count} länkar.")
    for issue in errors:
        print("FEL: " + issue)
    for warning in warnings:
        print("VARNING extern länk: " + warning)
    if errors:
        sys.exit(1)
    print("Lokala länkar och bild-alt-attribut OK.")


if __name__ == "__main__":
    main()
