"""Write a text-and-figure PDF with nothing but the standard library.

The guide has to be readable on a machine that has never had pip run on it, so
the PDF is built here rather than with reportlab. It supports exactly what a
manual needs: paragraphs, headings, monospace blocks, rules and RGB figures
(Flate-compressed image XObjects), on Letter pages with Helvetica (base-14, so
no font embedding).

Not a general PDF library. No tables, no links.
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
        self.images = []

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
        if not self._need(size + 48):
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
        self.y -= 5
        self.ops.append(f"0.6 w 0.6 G {MARGIN} {self.y:.1f} m {PAGE_W - MARGIN} {self.y:.1f} l S")
        self.y -= 6
        return True

    def figure(self, name, img_w, img_h, max_w=500.0, max_h=290.0):
        scale = min(max_w / img_w, max_h / img_h)
        w, h = img_w * scale, img_h * scale
        # leave room for the caption right below the figure
        if not self._need(h + 49):
            return False
        self.y -= h + 15
        x = MARGIN + ((PAGE_W - 2 * MARGIN) - w) / 2
        self.ops.append(
            f"q {w:.2f} 0 0 {h:.2f} {x:.2f} {self.y:.2f} cm /{name} Do Q")
        if name not in self.images:
            self.images.append(name)
        self.y -= 5
        return True

    def block(self, lines):
        self.y -= 7
        for ln in lines:
            if not self._need(12):
                return False
            self.y -= 12
            self.ops.append(
                f"BT /{FONTS['mono']} 8.5 Tf 1 0 0 1 {MARGIN + 10:.1f} {self.y:.1f} Tm ({_esc(ln)}) Tj ET"
            )
        self.y -= 7
        return True


def _stream(content):
    raw = content.encode("cp1252", "replace")
    packed = zlib.compress(raw, 9)
    return b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(packed) + packed + b"\nendstream"


def _image_obj(rgb, width, height, jpeg=False):
    if not jpeg and len(rgb) != width * height * 3:
        raise ValueError("image pixel buffer does not match width x height x 3")
    packed = rgb if jpeg else zlib.compress(rgb, 9)
    return (b"<< /Type /XObject /Subtype /Image /Width %d /Height %d "
            b"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /%s "
            b"/Length %d >>\nstream\n" % (width, height, b"DCTDecode" if jpeg else b"FlateDecode", len(packed))
            + packed + b"\nendstream")


def write_pdf(path, blocks, title="FilmLab"):
    """blocks: list of ("h1"|"h2"|"p"|"small"|"mono"|"rule"|"caption"|"image", payload).

    An image payload is {"rgb": bytes, "w": int, "h": int, "max_width": float?}.
    """
    objects = [None]  # 1-based

    def add(obj):
        objects.append(obj)
        return len(objects) - 1

    font_body = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    font_bold = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    font_mono = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")
    font_it = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique /Encoding /WinAnsiEncoding >>")

    image_blocks = {}
    image_ids = {}
    for bi, (kind, payload) in enumerate(blocks):
        if kind != "image":
            continue
        name = "Im%d" % (len(image_blocks) + 1)
        iid = add(_image_obj(payload.get("jpeg", payload.get("rgb")), payload["w"], payload["h"], "jpeg" in payload))
        image_blocks[bi] = (name, payload["w"], payload["h"],
                            float(payload.get("max_width", 500.0)),
                            float(payload.get("max_height", 290.0)))
        image_ids[name] = iid

    pages = [_Page()]
    for bi, (kind, payload) in enumerate(blocks):
        if kind == "page":
            if pages[-1].ops:
                pages.append(_Page())
            continue
        for attempt in (0, 1):
            page = pages[-1]
            start = len(page.ops)
            if kind == "h1":
                ok = page.heading(payload, 23)
            elif kind == "h2":
                ok = page.heading(payload, 12.5)
            elif kind == "p":
                ok = page.text(payload)
            elif kind == "small":
                ok = page.text(payload, size=9)
            elif kind == "caption":
                ok = page.text(payload, font="italic", size=9, gap=13)
            elif kind == "rule":
                ok = page.rule()
            elif kind == "mono":
                ok = page.block(payload)
            elif kind == "image":
                name, iw, ih, max_w, max_h = image_blocks[bi]
                if payload.get("cover"):
                    page.images.append(name)
                    page.ops.extend([
                        "0.075 0.085 0.08 rg 0 0 612 792 re f",
                        f"q 612 0 0 535.5 0 125 cm /{name} Do Q",
                        "0.98 0.96 0.91 rg BT /F2 74 Tf 44 697 Td (FilmLab) Tj ET",
                        "BT /F3 10 Tf 413 701 Td (DAVINCI RESOLVE) Tj ET",
                        "BT /F1 24 Tf 46 68 Td (Colour grading guide) Tj ET",
                        f"BT /F3 10 Tf 414 72 Td ({_esc(title)}) Tj ET",
                        "0.98 0.36 0.16 rg 48 40 54 3 re f",
                    ])
                    ok = True
                else:
                    ok = page.figure(name, iw, ih, max_w=max_w, max_h=max_h)
                    labels = payload.get("labels")
                    if ok and labels:
                        page.y -= 10
                        for i, label in enumerate(labels):
                            x = MARGIN + i * (max_w + 3) / len(labels)
                            page.ops.append(
                                f"q 0.57 0.19 0.07 rg BT /F2 8 Tf {x:.1f} {page.y:.1f} Td "
                                f"({_esc(label)}) Tj ET Q")
            else:
                ok = True
            if ok:
                break
            del page.ops[start:]
            if attempt:
                raise ValueError(f"Block {bi} exceeds a page")
            pages.append(_Page())

    for number, page in enumerate(pages, 1):
        if number == 1 and blocks[0][0] == "image" and blocks[0][1].get("cover"):
            continue
        page.ops[:0] = [
            "0.985 0.978 0.958 rg 0 0 612 792 re f",
            "0.74 0.23 0.08 rg 56 752 18 3 re f",
            "0.10 0.13 0.13 rg BT /F2 9 Tf 82 750 Td (FILMLAB) Tj ET",
            "0.75 0.74 0.70 rg 56 43 500 0.5 re f",
            f"0.31 0.32 0.30 rg BT /F3 8 Tf 56 28 Td ({_esc(title)}) Tj ET",
            "BT /F3 8 Tf 465 28 Td (DAVINCI RESOLVE) Tj ET",
            "0.10 0.13 0.13 rg",
            f"BT /F3 9 Tf 465 750 Td (FIELD GUIDE   {number:02d}) Tj ET",
        ]
    content_ids = [add(_stream("\n".join(page.ops))) for page in pages]

    pages_id = len(objects) + len(pages)
    page_ids = []
    for cid, page in zip(content_ids, pages):
        resources = (b"/Resources << /Font << /F1 %d 0 R /F2 %d 0 R /F3 %d 0 R /F4 %d 0 R >> "
                     % (font_body, font_bold, font_mono, font_it))
        if page.images:
            resources += b"/XObject << "
            for name in page.images:
                resources += b"/%s %d 0 R " % (name.encode(), image_ids[name])
            resources += b">> "
        resources += b">>"
        page_ids.append(add(
            b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d] "
            b"%s /Contents %d 0 R >>"
            % (pages_id, PAGE_W, PAGE_H, resources, cid)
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
