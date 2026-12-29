"""Check the local links, assets and anchors in a built documentation site."""

import tomllib

from html.parser import HTMLParser
from os.path import normpath
from pathlib import Path
from urllib.parse import unquote, urlsplit


class Page(HTMLParser):
    """
    Collect target IDs and outgoing links from a generated HTML page.
    """

    def __init__(self) -> None:
        """
        Keep the targets and links of each page separate.
        """

        super().__init__()
        self.targets: set[str] = set()
        self.links: list[str] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        """
        Ignore SVG fragment references that belong to an icon.
        """

        for name, value in attrs:
            if not value:
                continue
            if name == "id":
                self.targets.add(value)
            if name == "src" or (name == "href" and tag in {"a", "link"}):
                self.links.append(value)


def main() -> None:
    """
    Fail if a local link escapes the site or points to a missing target.
    """

    root = Path("site").resolve()
    config = Path("zensical.toml").read_text(encoding="utf-8")
    site_url = tomllib.loads(config)["project"]["site_url"]
    prefix = urlsplit(url=site_url).path
    files: set[Path] = set()
    for path in root.rglob(pattern="*"):
        if path.is_file():
            files.add(path)

    pages: dict[Path, Page] = {}
    for path in files:
        if path.suffix != ".html":
            continue
        page = Page()
        page.feed(data=path.read_text(encoding="utf-8"))
        page.close()
        pages[path] = page

    if root / "index.html" not in pages:
        raise SystemExit("Build the site first")

    errors: list[str] = []
    for path, page in pages.items():
        for link in page.links:
            url = urlsplit(url=link)
            if url.scheme or url.netloc:
                continue
            local = unquote(string=url.path)
            if not local:
                target = path
            elif local.startswith(prefix):
                target = root / local.removeprefix(prefix)
            else:
                target = path.parent / local
            target = Path(normpath(path=target))
            if target / "index.html" in files:
                target /= "index.html"
            if target not in files:
                errors.append(f"{path.relative_to(root)} -> {link}")
            elif target in pages and url.fragment:
                if unquote(string=url.fragment) not in pages[target].targets:
                    errors.append(f"{path.relative_to(root)} -> {link}")

    if errors:
        raise SystemExit("\n".join(sorted(set(errors))))
    print(f"Checked local links and anchors on {len(pages)} pages")


if __name__ == "__main__":
    main()
