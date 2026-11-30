"""Verify local pages and anchors, including the links between translations."""
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit


class Page(HTMLParser):
    def __init__(self):
        super(Page, self).__init__()
        self.ids = set()
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.ids.update(attrs[key] for key in ("id", "name") if attrs.get(key))
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])


def check(root):
    anchors = {}
    inbound = defaultdict(list)
    for source in root.rglob("*.html"):
        page = Page()
        page.feed(source.read_text(encoding="utf8"))
        anchors[source] = page.ids
        for href in page.links:
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            path = unquote(url.path)
            dest = source.parent / path if path else source
            if path.startswith("/"):
                dest = root / path.lstrip("/")
            dest = dest.resolve()
            if dest.is_dir():
                dest /= "index.html"
            inbound[dest, unquote(url.fragment)].append(source)
    errors = []
    for (dest, fragment), sources in sorted(inbound.items()):
        if not dest.is_file() or (fragment and dest in anchors and fragment not in anchors[dest]):
            errors.append("%s links to %s#%s" % (sources[0].relative_to(root), dest, fragment))
    print("%d HTML pages, %d link targets, %d broken targets" %
          (len(anchors), len(inbound), len(errors)))
    for error in errors:
        print(error)
    return bool(errors)


if __name__ == "__main__":
    sys.exit(check(Path(sys.argv[1]).resolve()))
