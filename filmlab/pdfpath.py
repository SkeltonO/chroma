"""Tokenize a PDF content stream and recover drawn geometry.

The datasheets draw their characteristic curves as vector paths — moveto,
lineto and cubic Béziers — and we want those numbers, not the prose around
them. This module turns a content stream into two things:

  paths(stream)       polylines in page coordinates, with the CTM applied
  text_runs(stream)   (x, y, size, text) for every string, so axis labels can
                      be used to calibrate the plot

Nothing here executes anything. A PDF content stream is a drawing program, and
we only understand the subset that draws lines and places text; everything else
is ignored.
"""

import math
import re

_WS = b"\x00\t\n\x0c\r "
_DELIM = b"()<>[]{}/%"

# operators that end a path (so it can be emitted) or start one
PATH_END = {b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"n"}
PATH_BEGIN = {b"m", b"l", b"c", b"v", b"y", b"re", b"h"}

_NUMBER = re.compile(rb"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")


def _matrix_mul(m, n):
    """PDF matrix concatenation: apply m, then n."""
    a1, b1, c1, d1, e1, f1 = m
    a2, b2, c2, d2, e2, f2 = n
    return (
        a1 * a2 + b1 * c2,
        a1 * b2 + b1 * d2,
        c1 * a2 + d1 * c2,
        c1 * b2 + d1 * d2,
        e1 * a2 + f1 * c2 + e2,
        e1 * b2 + f1 * d2 + f2,
    )


def _apply(m, x, y):
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


def _literal_string(data, i):
    """Parse a literal string starting at the '(' at index i. Returns (bytes, next_i)."""
    out = bytearray()
    depth = 1
    i += 1
    n = len(data)
    while i < n and depth:
        ch = data[i]
        if ch == 0x5C:  # backslash
            nxt = data[i + 1] if i + 1 < n else None
            if nxt is None:
                break
            simple = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12,
                      ord("("): 40, ord(")"): 41, ord("\\"): 92}
            if nxt in simple:
                out.append(simple[nxt])
                i += 2
            elif 0x30 <= nxt <= 0x37:
                j = i + 1
                digits = b""
                while j < n and len(digits) < 3 and 0x30 <= data[j] <= 0x37:
                    digits += bytes([data[j]])
                    j += 1
                out.append(int(digits, 8) & 0xFF)
                i = j
            elif nxt in (10, 13):
                i += 2
            else:
                out.append(nxt)
                i += 2
            continue
        if ch == 0x28:
            depth += 1
        elif ch == 0x29:
            depth -= 1
            if depth == 0:
                i += 1
                break
        out.append(ch)
        i += 1
    return bytes(out), i


def _tokens(data):
    """Yield (kind, value). kind in {'num','name','str','op','[',']'}."""
    i = 0
    n = len(data)
    while i < n:
        ch = data[i]
        if ch in _WS:
            i += 1
            continue
        if ch == 0x25:  # % comment
            while i < n and data[i] not in (10, 13):
                i += 1
            continue
        if ch == 0x28:
            s, i = _literal_string(data, i)
            yield ("str", s)
            continue
        if ch == 0x2F:  # /Name
            j = i + 1
            while j < n and data[j] not in _WS and data[j] not in _DELIM:
                j += 1
            yield ("name", data[i + 1 : j])
            i = j
            continue
        if ch == 0x5B:
            yield ("[", None)
            i += 1
            continue
        if ch == 0x5D:
            yield ("]", None)
            i += 1
            continue
        if ch in b"<>":
            # hex string or dictionary; skip the balanced bracket
            close = b">>" if ch == 0x3C else b">"
            j = data.find(close, i + 1)
            i = (j + len(close)) if j >= 0 else n
            continue
        m = _NUMBER.match(data, i)
        if m:
            yield ("num", float(m.group(0)))
            i = m.end()
            continue
        j = i
        while j < n and data[j] not in _WS and data[j] not in _DELIM and data[j] not in b"<>":
            j += 1
        if j == i:
            i += 1
            continue
        yield ("op", data[i:j])
        i = j


def _cubic(p0, p1, p2, p3, steps=8):
    out = []
    for k in range(1, steps + 1):
        t = k / steps
        u = 1 - t
        out.append((
            u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
            u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1],
        ))
    return out


def paths(data):
    """Every stroked/filled path as a list of page-space polylines."""
    ctm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    stack = []
    out = []
    current = []
    pending = []
    cursor = (0.0, 0.0)
    start = (0.0, 0.0)

    def emit():
        nonlocal current
        if len(current) >= 2:
            out.append(list(current))
        current = []

    for kind, val in _tokens(data):
        if kind == "num":
            pending.append(val)
            continue
        if kind == "name" or kind in ("[", "]"):
            continue
        if kind != "op":
            continue
        op = val
        if op == b"q":
            stack.append(ctm)
        elif op == b"Q":
            if stack:
                ctm = stack.pop()
        elif op == b"cm" and len(pending) >= 6:
            ctm = _matrix_mul(tuple(pending[-6:]), ctm)
        elif op == b"m" and len(pending) >= 2:
            if current:
                emit()
            cursor = _apply(ctm, pending[-2], pending[-1])
            start = cursor
            current = [cursor]
        elif op == b"l" and len(pending) >= 2:
            cursor = _apply(ctm, pending[-2], pending[-1])
            if not current:
                current = [cursor]
            else:
                current.append(cursor)
        elif op == b"c" and len(pending) >= 6:
            p1 = _apply(ctm, pending[-6], pending[-5])
            p2 = _apply(ctm, pending[-4], pending[-3])
            p3 = _apply(ctm, pending[-2], pending[-1])
            if not current:
                current = [cursor]
            current.extend(_cubic(cursor, p1, p2, p3))
            cursor = p3
        elif op in (b"v", b"y") and len(pending) >= 4:
            # shorthand curves; treat the control point as repeated
            p2 = _apply(ctm, pending[-4], pending[-3])
            p3 = _apply(ctm, pending[-2], pending[-1])
            if not current:
                current = [cursor]
            current.extend(_cubic(cursor, cursor, p2, p3))
            cursor = p3
        elif op == b"re" and len(pending) >= 4:
            x, y, w, h = pending[-4:]
            emit()
            corners = [
                _apply(ctm, x, y),
                _apply(ctm, x + w, y),
                _apply(ctm, x + w, y + h),
                _apply(ctm, x, y + h),
                _apply(ctm, x, y),
            ]
            out.append(corners)
        elif op == b"h":
            if current:
                current.append(start)
        elif op in PATH_END:
            emit()
        pending = []
    emit()
    return out


def text_runs(data):
    """(x, y, size, text) for every shown string, in page coordinates."""
    ctm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    stack = []
    tm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    tlm = tm
    size = 1.0
    leading = 0.0
    pending = []
    out = []
    buf = []
    buf_at = None

    def flush():
        nonlocal buf, buf_at
        if buf and buf_at is not None:
            text = "".join(buf).strip()
            if text:
                out.append((buf_at[0], buf_at[1], buf_at[2], text))
        buf = []
        buf_at = None

    for kind, val in _tokens(data):
        if kind == "num":
            pending.append(val)
            continue
        if kind == "str":
            buf.append(val.decode("cp1252", "replace"))
            if buf_at is None:
                m = _matrix_mul(tm, ctm)
                x, y = m[4], m[5]
                buf_at = (x, y, abs(size * math.hypot(m[2], m[3]) or size))
            continue
        if kind != "op":
            continue
        op = val
        if op == b"q":
            stack.append((ctm, tm, size))
        elif op == b"Q":
            if stack:
                ctm, tm, size = stack.pop()
        elif op == b"cm" and len(pending) >= 6:
            ctm = _matrix_mul(tuple(pending[-6:]), ctm)
        elif op == b"BT":
            tm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
            tlm = tm
        elif op == b"ET":
            flush()
        elif op == b"Tf" and pending:
            size = float(pending[-1])
        elif op == b"TL" and pending:
            leading = float(pending[-1])
        elif op == b"Tm" and len(pending) >= 6:
            flush()
            tm = tlm = tuple(pending[-6:])
        elif op in (b"Td", b"TD") and len(pending) >= 2:
            flush()
            tx, ty = pending[-2], pending[-1]
            if op == b"TD":
                leading = -ty
            tlm = _matrix_mul((1.0, 0.0, 0.0, 1.0, tx, ty), tlm)
            tm = tlm
        elif op == b"T*":
            flush()
            tlm = _matrix_mul((1.0, 0.0, 0.0, 1.0, 0.0, -leading), tlm)
            tm = tlm
        elif op in (b"Tj", b"TJ", b"'", b'"'):
            if op in (b"'", b'"'):
                tlm = _matrix_mul((1.0, 0.0, 0.0, 1.0, 0.0, -leading), tlm)
                tm = tlm
            flush()
            # the string operand was already consumed into buf above
            if buf:
                flush()
        pending = []
    flush()
    return out
