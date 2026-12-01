"""Open external web links in a new tab in generated MkDocs pages."""
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlsplit


class _ExternalLinks(HTMLParser):
    def __init__(self, output, site_url):
        super().__init__(convert_charrefs=False)
        self.output = output
        self.site = urlsplit(site_url or "")
        self.offsets = [0]
        self.offsets.extend(i + 1 for i, char in enumerate(output) if char == "\n")
        self.edits = []

    def _external(self, href):
        try:
            url = urlsplit(href.strip())
            if url.scheme not in ("", "http", "https") or not url.netloc:
                return False
            if url.netloc.casefold() != self.site.netloc.casefold():
                return True
            root = self.site.path.rstrip("/")
            return bool(root and url.path != root and not url.path.startswith(root + "/"))
        except ValueError:
            return False

    def _rewrite(self, tag, attrs, self_closing=False):
        if tag != "a":
            return
        values = dict(attrs)
        if "download" in values or not self._external(values.get("href") or ""):
            return
        rel = (values.get("rel") or "").split()
        rel = [token for token in rel if token.lower() != "opener"]
        for token in ("noopener", "noreferrer"):
            if token not in [item.lower() for item in rel]:
                rel.append(token)
        attrs = [(k, v) for k, v in attrs if k not in ("target", "rel")]
        attrs.extend([("target", "_blank"), ("rel", " ".join(rel))])
        replacement = "<a" + "".join(
            f' {key}="{escape(value, quote=True)}"' if value is not None else f" {key}"
            for key, value in attrs
        ) + ("/>" if self_closing else ">")
        line, column = self.getpos()
        start = self.offsets[line - 1] + column
        self.edits.append((start, start + len(self.get_starttag_text()), replacement))

    def handle_starttag(self, tag, attrs):
        self._rewrite(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self._rewrite(tag, attrs, self_closing=True)


def on_post_page(output, page, config, **kwargs):
    """Modify anchor tags only; preserve the rest of the rendered HTML."""
    parser = _ExternalLinks(output, config.get("site_url"))
    parser.feed(output)
    parser.close()
    for start, end, replacement in reversed(parser.edits):
        output = output[:start] + replacement + output[end:]
    return output
