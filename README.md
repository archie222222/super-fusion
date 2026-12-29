# Super Fusion

A small Windows desktop tool for merging PDFs — in the order *you* want, with
proper nested bookmarks.

I put together a lot of technical submittals: cover sheets, luminaire
datasheets, driver datasheets, warranties, test reports. They always end up as
a pile of separate PDFs that need to be stitched into one document, in a
sensible order, with a bookmark outline someone can actually navigate. Every
"combine PDF" tool I tried either flattened everything into a flat list or
buried the ordering behind a clunky interface, so I wrote my own. This is the
merge half of a larger submittal tool, pulled out into its own thing.

![Super Fusion](docs/screenshot.png)

## Download

Grab the latest `SuperFusion.exe` from the [Releases page](../../releases/latest)
— Windows only, no Python needed. Download and run.

On first launch Windows may throw a SmartScreen warning ("Windows protected your
PC") because the exe isn't code-signed. Click *More info → Run anyway*. If you'd
rather not run a random binary, build it yourself or run from source below.

## What it does

- Merge any number of PDFs into one file.
- Drag rows to reorder, or nudge them with the arrow buttons.
- Nest files into a hierarchy — the bookmark outline follows the nesting.
- Tick a row to give it a bookmark; double-click to rename it.
- Drag PDFs straight in from File Explorer.
- Save the whole arrangement as a `.sfusion` project and reopen it later.

## Why not just use Acrobat or PDFsam?

Fair question — they exist and they work. Acrobat's Combine and
[PDFsam](https://pdfsam.org/) both drop a bookmark per file when they merge, and
paid tools like PDF Combine Pro can even build a bookmark tree out of your folder
structure. But none of them let me do the one thing I actually wanted: drag files
into the exact order and nesting I need, tick the ones that deserve a bookmark,
and have the outline just follow — no laying files out into folders first, no
hand-building the bookmark tree afterward. For submittals, where I'm doing this
over and over, that arrange-and-go loop is the whole point, so I built the narrow
tool instead of fighting a general-purpose one.

## Running from source

Needs Python 3.10+ on Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

Drag-and-drop from Explorer needs `tkinterdnd2` (it's in `requirements.txt`).
Without it everything still works — you just add files through the dialog.

## Building an .exe

`build.bat` wraps it up as a single-file `dist\SuperFusion.exe` with
PyInstaller. Double-click it, or run it from a terminal.

## Keyboard shortcuts

| Key | Does |
| --- | --- |
| `Ctrl+S` / `Ctrl+Shift+S` | Save / Save As |
| `Ctrl+O` | Open a saved project |
| `Delete` | Remove selected rows |
| `Ctrl+Space` | Toggle bookmark |
| `Ctrl+Tab` / `Ctrl+Shift+Tab` | Indent / outdent |
| `F2` | Rename the bookmark |

## A couple of notes

- Choose an output path separate from the input PDFs. A cancelled or failed
  merge leaves the previous output in place.
- Bookmarks land on the first page of each file. A source PDF's own internal
  bookmarks aren't carried over — the outline is the one you build here.
- Some PDFs come out of certain exporters with odd unicode spaces in their
  metadata, which show up as `€` in a viewer. Bookmark titles get normalised to
  plain spaces to avoid that.

## Built with

Python 3, [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) for
the widgets, and [PyMuPDF](https://pymupdf.readthedocs.io/) for the PDF work.

MIT licensed — see [LICENSE](LICENSE).
