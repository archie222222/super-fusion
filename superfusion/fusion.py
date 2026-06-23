"""The actual merge: stitch PDFs together in order and write the outline."""

import os
import unicodedata


def clean_title(text):
    """Collapse every unicode space variant down to a plain ASCII space.

    Some source PDFs leave PyMuPDF's outline writer in a state where the
    exotic spaces come back out as '€' in a viewer, so normalise up front.
    """
    return "".join(
        " " if (unicodedata.category(c) == "Zs" or c == "\xa0") else c
        for c in text
    )


def fuse(entries, output, cancel, log):
    """Merge `entries` into a single PDF at `output`.

    Each entry is a dict: seq, path, level, bookmark (bool), title.
    Returns the number of bookmarks written, or None if it was cancelled.
    """
    import fitz
    out_doc = fitz.open()
    try:
        toc = []
        page_offset = 0

        for entry in entries:
            if cancel.is_set():
                log("err", "  Cancelled — nothing was saved.")
                return None
            path = entry["path"]
            if not os.path.isfile(path):
                log("err", f"  Not found: {path}")
                continue
            log("", f"  {entry['seq']}  {os.path.basename(path)}")
            if entry["bookmark"]:
                title = clean_title(entry["title"])
                log("", f"    bookmark: {title!r}")
                toc.append([entry["level"], title, page_offset + 1])
            src = fitz.open(path)
            out_doc.insert_pdf(src)
            page_offset += len(src)
            src.close()

        if toc:
            # Round-trip through memory before set_toc: a freshly opened doc
            # carries none of the encoding baggage the sources left behind.
            data = out_doc.tobytes()
            out_doc.close()
            out_doc = fitz.open("pdf", data)
            out_doc.set_toc(toc)

        out_doc.save(output)
        return len(toc)
    finally:
        try:
            out_doc.close()
        except Exception:
            pass
