"""Read text out of a PDF with nothing but the standard library.

The datasheets are the primary reference for this project, and they are PDFs,
so we need to be able to read them on a machine with no pip packages. Most of
what we want is text: film speed, granularity, resolving power, the exposure
notes, and the axis labels of the characteristic curves.

What this does NOT do: render, decode embedded images, or resolve custom font
encodings (Identity-H CID fonts come out as bytes). Kodak and Fujifilm ship
these sheets with plain WinAnsi text, so it works on them.

shortcut: text only, and assumes a simple font encoding; upgrade to a CID
decoder if a datasheet starts coming out as hieroglyphics.
"""

import re
import zlib

MAX_STREAM_BYTES = 64 * 1024 * 1024
MAX_FILE_BYTES = 256 * 1024 * 1024

_STREAM_OPEN = re.compile(rb"stream\r?\n")
_EVENT = re.compile(
    rb"""
      (\((?:\\.|[^\\()])*\))     # literal string
    | (T\*)                      # next line
    | (ET)                       # end of text block
    | ((?:[-\d.]+\s+[-\d.]+)\s+TD) # move to next line
    | ((?:[-\d.]+\s+[-\d.]+)\s+Tm) # set text matrix
    """,
    re.X,
)

_ESCAPES = {
    ord("n"): b"\n",
    ord("r"): b"\r",
    ord("t"): b"\t",
    ord("b"): b"\b",
    ord("f"): b"\f",
    ord("("): b"(",
    ord(")"): b")",
    ord("\\"): b"\\",
}


def _inflate(chunk, limit=MAX_STREAM_BYTES):
    """Decompress one stream without letting a bomb allocate past the cap."""
    engine = zlib.decompressobj()
    try:
        out = engine.decompress(chunk, limit + 1)
    except zlib.error:
        return None
    if len(out) > limit or engine.unconsumed_tail:
        return None
    return out


def _inflate_streams(blob):
    """Yield every deflated stream body in the file, skipping the ones that fail."""
    for m in _STREAM_OPEN.finditer(blob):
        start = m.end()
        end = blob.find(b"endstream", start)
        if end < 0:
            continue
        out = _inflate(blob[start:end])
        if out is not None:
            yield out


def _literal(text):
    """Decode the body of a PDF literal string (already without the parentheses)."""
    out = bytearray()
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c != 0x5C:  # backslash
            out.append(c)
            i += 1
            continue
        nxt = text[i + 1] if i + 1 < n else None
        if nxt is None:
            break
        if nxt in _ESCAPES:
            out += _ESCAPES[nxt]
            i += 2
        elif 0x30 <= nxt <= 0x37:
            j = i + 1
            digits = b""
            while j < n and len(digits) < 3 and 0x30 <= text[j] <= 0x37:
                digits += bytes([text[j]])
                j += 1
            out.append(int(digits, 8) & 0xFF)
            i = j
        elif nxt in (0x0A, 0x0D):
            i += 2  # escaped newline is a continuation
        else:
            out.append(nxt)
            i += 2
    return bytes(out)


def extract_stream(content):
    """One content stream -> readable text."""
    parts = []
    for m in _EVENT.finditer(content):
        literal, nextline, endtext, td, tm = m.groups()
        if literal is not None:
            parts.append(_literal(literal[1:-1]).decode("cp1252", "replace"))
            continue
        if nextline or endtext or td:
            parts.append("\n")
        elif tm:
            parts.append(" ")
    text = "".join(parts)
    text = text.replace("\x00", "")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def _looks_like_text(content):
    """Content streams are mostly printable ASCII; image XObjects are not."""
    sample = content[:4096]
    if b"BT" not in sample:
        return False
    high = sum(1 for b in sample if b > 0x7E and b not in (0x80, 0x93, 0x94))
    return high < len(sample) * 0.15


def extract(path):
    """Every text-bearing stream in the file, joined in file order."""
    with open(path, "rb") as f:
        blob = f.read(MAX_FILE_BYTES + 1)
    if len(blob) > MAX_FILE_BYTES:
        raise ValueError(f"{path} is too large to read safely")
    if not blob.startswith(b"%PDF"):
        raise ValueError(f"{path} is not a PDF")
    chunks = []
    for content in _inflate_streams(blob):
        if b"Tj" not in content and b"TJ" not in content:
            continue
        if not _looks_like_text(content):
            continue
        got = extract_stream(content)
        if got:
            chunks.append(got)
    return "\n".join(chunks)


def main(argv=None):
    import sys

    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print("usage: python3 -m filmlab.pdftext FILE.pdf [FILE.pdf ...]", file=sys.stderr)
        return 2
    for path in argv:
        print(f"===== {path} =====")
        print(extract(path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
