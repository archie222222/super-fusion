"""The actual merge: stitch PDFs together in order and write the outline."""

import os
import tempfile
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
    output = os.path.realpath(output)

    def cancelled():
        if cancel.is_set():
            log("err", "  Cancelled — nothing was saved.")
            return True
        return False

    out_doc = fitz.open()
    try:
        toc = []
        parents = []  # list depths of the bookmarked rows above this one
        page_offset = 0

        for entry in entries:
            if cancelled():
                return None
            # The outline can't skip levels, so only bookmarked ancestors count:
            # a child of an unticked or missing file moves up to the next one.
            while parents and parents[-1] >= entry["level"]:
                parents.pop()
            path = entry["path"]
            if not os.path.isfile(path):
                log("err", f"  Not found: {path}")
                continue
            if os.path.exists(output) and os.path.samefile(path, output):
                raise ValueError("The output is one of the input PDFs. Choose a different output file.")
            log("", f"  {entry['seq']}  {os.path.basename(path)}")
            if entry["bookmark"]:
                title = clean_title(entry["title"])
                log("", f"    bookmark: {title!r}")
                parents.append(entry["level"])
                toc.append([len(parents), title, page_offset + 1])
            with fitz.open(path) as src:
                out_doc.insert_pdf(src)
                page_offset += len(src)

        if cancelled():
            return None
        if toc:
            # Round-trip through memory before set_toc: a freshly opened doc
            # carries none of the encoding baggage the sources left behind.
            data = out_doc.tobytes()
            out_doc.close()
            out_doc = fitz.open("pdf", data)
            out_doc.set_toc(toc)

        # Saving the last file can take a while. Keep the previous result in
        # place until the new PDF is complete and the user still wants it.
        with tempfile.NamedTemporaryFile(dir=os.path.dirname(output), suffix=".pdf",
                                         delete=False) as tmp:
            pending = tmp.name
        try:
            out_doc.save(pending)
            if cancelled():
                return None
            os.replace(pending, output)
        finally:
            if os.path.exists(pending):
                os.unlink(pending)
        return len(toc)
    finally:
        try:
            out_doc.close()
        except Exception:
            pass
