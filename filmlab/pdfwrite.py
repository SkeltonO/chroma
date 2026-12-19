"""Write a text PDF with nothing but the standard library.

The guide has to be readable on a machine that has never had pip run on it, so
the PDF is built here rather than with reportlab. It supports exactly what a
manual needs: paragraphs, headings, monospace blocks and rules, on Letter pages
with Helvetica (base-14, so no font embedding).

Not a general PDF library. No images, no tables, no links.
"""

import zlib

PAGE_W = 612
PAGE_H = 792
MARGIN = 56
BODY = 10.5
LEADING = 15.0

FONTS = {
    "body": "F1",
    "bold": "F2",
    "mono": "F3",
    "italic": "F4",
}


def _esc(text):
    return text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def _wrap(text, width_chars):
    words = text.split()
    if not words:
        return [""]
    lines, line = [], words[0]
    for w in words[1:]:
        if len(line) + 1 + len(w) <= width_chars:
            line += " " + w
        else:
            lines.append(line)
            line = w
    lines.append(line)
    return lines


class _Page:
    def __init__(self):
        self.ops = []
        self.y = PAGE_H - MARGIN
        self._rule_drawn = False

    def _need(self, height):
        if self.y - height < MARGIN:
            return False
        return True

    def text(self, s, font="body", size=BODY, indent=0.0, gap=LEADING):
        width_chars = int((PAGE_W - 2 * MARGIN - indent) / (size * 0.5))
        for line in _wrap(s, max(20, width_chars)):
            if not self._need(gap):
                return False
            self.y -= gap
            self.ops.append(
                f"BT /{FONTS[font]} {size:.1f} Tf 1 0 0 1 {MARGIN + indent:.1f} {self.y:.1f} Tm "
                f"({_esc(line)}) Tj ET"
            )
        return True

    def heading(self, s, size=16):
        self.y -= 10
        if not self._need(size + 14):
            return False
        self.y -= size + 4
        self.ops.append(
            f"BT /{FONTS['bold']} {size} Tf 1 0 0 1 {MARGIN} {self.y:.1f} Tm ({_esc(s)}) Tj ET"
        )
        self.y -= 6
        return True

    def rule(self):
        if not self._need(14):
            return False
        self.y -= 8
        self.ops.append(f"0.6 w 0.6 G {MARGIN} {self.y:.1f} m {PAGE_W - MARGIN} {self.y:.1f} l S")
        self.y -= 6
        return True

    def block(self, lines):
        self.y -= 4
        for ln in lines:
            if not self._need(12):
                return False
            self.y -= 12
            self.ops.append(
                f"BT /{FONTS['mono']} 8.5 Tf 1 0 0 1 {MARGIN + 10:.1f} {self.y:.1f} Tm ({_esc(ln)}) Tj ET"
            )
        self.y -= 4
        return True


def _stream(content):
    raw = content.encode("cp1252", "replace")
    packed = zlib.compress(raw, 9)
    return b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(packed) + packed + b"\nendstream"


def write_pdf(path, blocks, title="FilmLab"):
    """blocks: list of ("h1"|"h2"|"p"|"small"|"mono"|"rule", text-or-lines)."""
    pages = [_Page()]
    for kind, payload in blocks:
        for attempt in (0, 1):
            page = pages[-1]
            if kind == "h1":
                ok = page.heading(payload, 19)
            elif kind == "h2":
                ok = page.heading(payload, 12.5)
            elif kind == "p":
                ok = page.text(payload)
            elif kind == "small":
                ok = page.text(payload, size=9)
            elif kind == "rule":
                ok = page.rule()
            elif kind == "mono":
                ok = page.block(payload)
            else:
                ok = True
            if ok:
                break
            pages.append(_Page())

    objects = [None]  # 1-based

    def add(obj):
        objects.append(obj)
        return len(objects)

    font_body = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    font_bold = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    font_mono = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")
    font_it = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique /Encoding /WinAnsiEncoding >>")

    content_ids = [add(_stream("\n".join(page.ops))) for page in pages]

    pages_id = len(objects) + 1 + len(pages)
    page_ids = []
    for cid in content_ids:
        page_ids.append(add(
            b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d] "
            b"/Resources << /Font << /F1 %d 0 R /F2 %d 0 R /F3 %d 0 R /F4 %d 0 R >> >> "
            b"/Contents %d 0 R >>"
            % (pages_id, PAGE_W, PAGE_H, font_body, font_bold, font_mono, font_it, cid)
        ))

    kids = b" ".join(b"%d 0 R" % p for p in page_ids)
    real_pages_id = add(b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(page_ids)))
    assert real_pages_id == pages_id, (real_pages_id, pages_id)
    catalog_id = add(b"<< /Type /Catalog /Pages %d 0 R >>" % real_pages_id)

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for i, obj in enumerate(objects[1:], start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"

    xref_at = len(out)
    out += b"xref\n0 %d\n" % len(objects)
    out += b"0000000000 65535 f \n"
    for off in offsets[1:]:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root %d 0 R /Title (%s) >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects),
        catalog_id,
        _esc(title).encode("cp1252", "replace"),
        xref_at,
    )

    with open(path, "wb") as f:
        f.write(bytes(out))
    return path
