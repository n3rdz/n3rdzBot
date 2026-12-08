"""Winziger, abhängigkeitsfreier PDF-Generator (nur für einfache Tabellen).

Kein reportlab/wkhtmltopdf nötig – erzeugt ein schlichtes A4-Dokument mit
Titel, Untertitel und einer Textspalten-Tabelle. Reicht für die Einkaufsliste.
Schrift: Helvetica (WinAnsi), damit Umlaute und das €-Zeichen passen.
"""

from __future__ import annotations


def _enc(s: str) -> bytes:
    # WinAnsi/cp1252 deckt äöüß und € ab; Unbekanntes wird ersetzt.
    return str(s).encode("cp1252", "replace")


def _esc(s: str) -> str:
    return str(s).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def table_pdf(title: str, subtitle: str, headers: list[str],
              rows: list[list[str]], col_x: list[int] | None = None) -> bytes:
    """Baut ein PDF (bytes) mit Titel, Untertitel und einer Tabelle.

    headers/rows: Spaltentexte; col_x: x-Positionen der Spalten (pt, A4 = 595 breit).
    """
    if col_x is None:
        col_x = [56, 300, 400, 480]
    top, bottom, lh = 800, 56, 16

    # --- Zeilen (als Content-Streams je Seite) aufbauen ---
    pages: list[str] = []
    buf: list[str] = []
    y = top

    def line(txt_items, size=11, bold=False):
        """txt_items: Liste (x, text). Fügt eine Textzeile an der aktuellen y ein."""
        nonlocal y, buf
        if y < bottom:
            pages.append("\n".join(buf)); buf = []; y = top
        font = "F2" if bold else "F1"
        parts = [f"BT /{font} {size} Tf {x} {y} Td ({_esc(t)}) Tj ET"
                 for x, t in txt_items if str(t) != ""]
        buf.append("\n".join(parts))
        y -= lh

    # Kopf
    line([(56, title)], size=18, bold=True)
    if subtitle:
        line([(56, subtitle)], size=10)
    y -= 6
    line([(col_x[i], h) for i, h in enumerate(headers)], size=11, bold=True)
    # Trennlinie
    if y < bottom:
        pages.append("\n".join(buf)); buf = []; y = top
    buf.append(f"0.6 0.6 0.6 RG 0.7 w 52 {y + 10} m 543 {y + 10} l S")
    y -= 4
    # Datenzeilen
    for r in rows:
        line([(col_x[i], c) for i, c in enumerate(r)], size=11)
    if buf:
        pages.append("\n".join(buf))
    if not pages:
        pages = [""]

    # --- PDF-Objekte serialisieren ---
    objs: list[bytes] = []

    def add(obj: bytes) -> int:
        objs.append(obj)
        return len(objs)  # 1-basierte Objektnummer

    font1 = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
                b"/Encoding /WinAnsiEncoding >>")
    font2 = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
                b"/Encoding /WinAnsiEncoding >>")

    page_ids: list[int] = []
    pages_obj_num = len(objs) + 2 * len(pages) + 1  # Platz für content+page je Seite
    for content in pages:
        cbytes = _enc(content)
        stream = (b"<< /Length %d >>\nstream\n" % len(cbytes)) + cbytes + b"\nendstream"
        cnum = add(stream)
        pnum = add(
            b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> >> "
            b"/Contents %d 0 R >>" % (pages_obj_num, font1, font2, cnum))
        page_ids.append(pnum)

    kids = b" ".join(b"%d 0 R" % p for p in page_ids)
    pages_num = add(b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(page_ids)))
    # pages_obj_num muss mit der tatsächlichen Nummer übereinstimmen
    assert pages_num == pages_obj_num, (pages_num, pages_obj_num)
    cat_num = add(b"<< /Type /Catalog /Pages %d 0 R >>" % pages_num)

    # --- Datei zusammensetzen + xref ---
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for i, obj in enumerate(objs, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref_pos = len(out)
    out += b"xref\n0 %d\n" % (len(objs) + 1)
    out += b"0000000000 65535 f \n"
    for off in offsets[1:]:
        out += b"%010d 00000 n \n" % off
    out += (b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF"
            % (len(objs) + 1, cat_num, xref_pos))
    return bytes(out)
