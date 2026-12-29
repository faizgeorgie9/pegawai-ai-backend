"""Excel workbooks (.xlsx) as plain text an employee can read and calculate from: every sheet, rows as `a | b | c`.

The text is cut into blocks separated by a blank line. Each block names its sheet and rows and repeats the column headings, so a
single search hit still says what its numbers mean (kb.chunk keeps a block of at most `block` characters whole)."""
import io
import re
import warnings
import zipfile
from datetime import date, datetime, time

MAX_XML_BYTES = 60 * 1024 * 1024  # unpacked size of the workbook's own parts (zip bomb guard); pictures are never read
MAX_HEADER = 300                  # a longer heading row is not repeated in every block
OLE = b"\xd0\xcf\x11\xe0"         # the old .xls container, also used for password-protected .xlsx

UNREADABLE = "Berkas Excel ini tidak bisa dibaca. Coba simpan ulang sebagai .xlsx."


def _number(v: int | float, fmt: str) -> str:
    pct = "%" in fmt
    if pct:
        v = v * 100
    s = str(v) if isinstance(v, int) else format(v, ".15g")
    if "e" in s:
        s = f"{v:f}"
    if pct and "." in s:
        s = format(v, ".10g")
    return s + "%" if pct else s


def _cell(value, formula, fmt: str) -> str:
    if value is None:
        # Written by a program and never opened in Excel: there is no stored result. Show the formula instead of hiding the cell.
        f = getattr(formula, "text", formula)
        return f"{f} (rumus belum dihitung)" if isinstance(f, str) and f.startswith("=") else ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return _number(value, fmt or "")
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time() else value.isoformat(" ", "minutes")
    if isinstance(value, (date, time)):
        return value.isoformat()
    return re.sub(r"\s+", " ", str(value)).replace("|", "/").strip()


def _rows(values, formulas):
    """(row number, cells) of every row that has something in it."""
    for n, (vr, fr) in enumerate(zip(values.iter_rows(), formulas.iter_rows()), 1):
        cells = [_cell(v.value, f.value, getattr(v, "number_format", "")) for v, f in zip(vr, fr)]
        while cells and not cells[-1]:
            cells.pop()
        if cells:
            yield n, cells


def _is_header(cells: list[str]) -> bool:
    filled = [c for c in cells if c]
    return len(filled) >= 2 and not any(re.match(r"[=\d-]", c) for c in filled)


def _sheet_blocks(title: str, rows, block: int):
    header, lines, first, last, size = "", [], 0, 0, 0

    def flush():
        return f"Lembar: {title} (baris {first}-{last})\n" + "\n".join(lines)

    room = block - len(title) - 40
    for n, cells in rows:
        line = " | ".join(cells)
        if lines and size + len(line) + 1 > room:
            yield flush()
            lines, size = ([header], len(header)) if header else ([], 0)
            first = n
        first = first or n
        lines.append(line)
        size += len(line) + 1
        last = n
        if not header and _is_header(cells) and len(line) <= MAX_HEADER:
            header = line
    if lines:
        yield flush()


def text(data: bytes, limit: int, block: int) -> str:
    """The whole workbook, at most `limit` characters (a cut is announced). Raises ValueError with a reason shown to the user."""
    from openpyxl import load_workbook
    if data.startswith(OLE):
        raise ValueError("Berkas Excel ini dikunci kata sandi atau berformat lama (.xls). Simpan ulang sebagai .xlsx tanpa kata sandi.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            unpacked = sum(i.file_size for i in z.infolist() if i.filename.lower().endswith((".xml", ".rels")))
    except zipfile.BadZipFile:
        raise ValueError(UNREADABLE)
    if unpacked > MAX_XML_BYTES:
        raise ValueError("Berkas Excel ini terlalu besar untuk diproses. Bagi menjadi beberapa berkas.")
    out, used = [], 0
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # openpyxl warns about features we do not need (charts, validation)
            values = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            formulas = load_workbook(io.BytesIO(data), read_only=True)
            for v, f in zip(values.worksheets, formulas.worksheets):
                v.reset_dimensions()  # some programs write a wrong size, which would hide rows
                f.reset_dimensions()
                title = v.title + (", tersembunyi" if v.sheet_state != "visible" else "")
                for b in _sheet_blocks(title, _rows(v, f), block):
                    if used + len(b) + 2 > limit - 100:
                        out.append("[dipotong: berkas ini terlalu panjang, baris dan lembar berikutnya tidak tersimpan]")
                        return "\n\n".join(out)
                    out.append(b)
                    used += len(b) + 2
    except Exception:  # damaged workbooks fail in many ways inside the library
        raise ValueError(UNREADABLE)
    return "\n\n".join(out)
