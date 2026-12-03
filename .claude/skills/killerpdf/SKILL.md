---
name: killerpdf
description: Use when a task involves KillerPDF or KillerPdf.Engine (github.com/SteveTheKiller/KillerPDF), or when PDF work must be scripted or coded with it - merging, splitting, OCR of scans, permanent redaction, rendering pages to images, text extraction, forms, signing, encryption, preflight or PDF/UA checks, or export to Word, Excel, Markdown or HTML - from a Windows command line, PowerShell, or a C# / .NET program, including on Linux or macOS servers.
---

# KillerPDF

## Overview

KillerPDF is a free, open-source PDF editor (GPL-3.0) with two surfaces an agent can drive:

| Surface | Runs on | Use it for |
|---|---|---|
| **`killerpdf` command line** | Windows 10+, with the app installed | Scripts and batch jobs: about 70 headless commands with exit codes |
| **`KillerPdf.Engine` NuGet library** | Any OS with .NET 10 (Windows, Linux, macOS) | Your own C# code, servers, containers, CI |

The library is MPL-2.0, so closed-source and commercial programs may use it.
The CLI and the app share the same engine, so their output matches.
Do not substitute other PDF tools when the user asked for KillerPDF: it has a CLI, OCR and verified redaction.

**KillerMCP**, a separate Windows product (`winget install killermcp`), exposes some KillerPDF commands as MCP tools for agent chats. It is not in this repository.

Source: https://github.com/SteveTheKiller/KillerPDF at commit d9ae085, version 1.9.8 (2026-11-28).

## Choosing a surface

- The user is on **Windows** and wants a script or batch job: use the **CLI**.
- The work runs on **Linux, macOS, a server, a container or CI**: use the **engine**. The app and CLI are Windows-only WPF programs.
- The user wants PDF features **inside their own .NET program**: use the **engine**, on any OS.

## Command line (Windows)

### Install and invoke

```powershell
winget install SteveTheKiller.KillerPDF   # or: choco install killerpdf, or the Microsoft Store
```

Open a **new** terminal afterwards. The installer writes `KillerPDF.cmd` into the install folder and adds that folder to PATH, which is what makes `killerpdf` work.

- **Call `killerpdf`, never `KillerPDF.App.exe` directly.** The app is a GUI-subsystem program: a direct call returns at once, without waiting and without an exit code. The `.cmd` wrapper waits and passes the exit code through.
- **The portable package is not on PATH.** Call it through `cmd /c "<folder>\KillerPDF.App.exe" <args>`, or `Start-Process -Wait -PassThru` and read `.ExitCode`.
- Commands run headless and work while the KillerPDF window is open.

### Contract

| Rule | Detail |
|---|---|
| Syntax | `killerpdf <verb> <positionals> [--options]`. The older `killerpdf --verb` form also works. |
| Exit codes | `0` success, `1` operation failed, `2` bad usage, `3` findings or nothing to do, where the help notes it. |
| Page numbers | **One-based**, as ranges like `1-3,5,9-12`. |
| JSON | `document-info` and `search-text` always print JSON. Report commands print JSON with `--json`: preflight, accessibility, pdfua, attachments, signatures, layers, portfolio, comments, measurements, separations, compare-structure, navigation-audit, print-production, recognize-fields, convert-book and macro. |
| Passwords | `--password` works only on the commands listed in the help. Prefer `--secrets-stdin` with a JSON object on standard input, so passwords stay out of process listings. |
| Output paths | The output may not be the input file; that is a usage error. Single-file commands such as `ocr` and `redact` **replace an existing output** atomically. `split`, `to-image`, `attachments`, `separations`, `convert-book` and `data-merge` refuse to replace files unless given `--overwrite`. |
| Console output | Text is written by attaching to the parent console. It can interleave with the prompt, and it is empty when there is no console, as in a scheduled task. **The exit code is the reliable signal.** |

The full syntax of every command, with all options, is in `references/cli-help.txt`. Read the entry before using a command for the first time.

### Commands by task

| Task | Commands |
|---|---|
| Combine and divide | `merge`, `extract-pages`, `split`, `bates` |
| Page order and geometry | `rotate-pages`, `delete-pages`, `move-pages`, `insert-blank`, `duplicate-page`, `reverse-pages`, `crop`, `fix-orientation`, `straighten`, `divide-spreads` |
| Scans and OCR | `ocr`, `scan-to-text`, `scan`, `fix-orientation` |
| Conversion | `export` to docx, xlsx, pptx, html, md, txt, json or epub; `to-image`; `convert-office`; `convert-book`; `flatten` |
| Redaction and security | `redact`, `protect`, `decrypt`, `sign`, `signatures` |
| Forms | `export-form-data`, `import-form-data`, `recognize-fields`, `flatten-forms`, `xfa-to-acroform`, `data-merge` |
| Checks and reports | `document-info`, `search-text`, `preflight`, `accessibility`, `pdfua`, `compare-structure`, `navigation-audit` |
| Structure and metadata | `set-metadata`, `set-bookmarks`, `auto-bookmarks`, `toc`, `page-labels`, `number-pages`, `add-comment`, `delete-comments`, `attachments`, `add-attachment` |
| Size and printing | `optimize`, `booklet`, `nup`, `print` |

### Redacting scans: OCR first, then verify

`redact` searches the page's text. An image-only scan has none, so `redact --find ssn` matches nothing, **exits 0 and writes an unredacted copy**.

1. Run `ocr` first. Redaction then removes the invisible OCR words and paints over the covered image pixels.
2. Check the exit code of every step. `redact` exits **3 without saving** when it could not read a page, and **1 without saving** when a page needs `--rasterize`. Pass `--rasterize` only after telling the user that those pages become images.
3. Verify the result with `redact <out> <scratch> --find ... --dry-run`. A dry run writes nothing, exits 0, and prints `Would redact <n> areas on <m> pages:`; a clean file gives `Would redact 0 areas`. If no output was captured, report the file as unverified rather than clean.

Built-in patterns for `--find` are `email`, `phone`, `ssn`, `card` and `iban`.
`ssn` matches only `123-45-6789` and `123 45 6789`; add `--regex` with your own pattern for bare nine-digit numbers.
By default `redact` also strips comments, attachments, form fields, layers, scripts, links and bookmarks. Tell the user, and pass `--sanitize <list>` or `--no-sanitize` to keep some or all of them.

```powershell
$ErrorActionPreference = 'Stop'
function Invoke-KillerPdf {
    $output = & killerpdf @args          # no 2>&1: under 'Stop', redirected stderr would throw
    $code = $LASTEXITCODE
    $output | Write-Host
    if ($code -ne 0) { throw "killerpdf $($args[0]) failed with exit code $code" }
    return $output
}

$in  = 'C:\Scans\In';  $out = 'C:\Scans\Clean'   # must be different folders
$work = Join-Path ([IO.Path]::GetTempPath()) ('killerpdf-' + [guid]::NewGuid())
New-Item -ItemType Directory -Force -Path $out, $work | Out-Null
$n = 0
foreach ($pdf in Get-ChildItem -LiteralPath $in -Filter *.pdf -File) {
    $n++
    $ocr  = Join-Path $work "ocr-$n.pdf"
    $dest = Join-Path $out  $pdf.Name
    Invoke-KillerPdf ocr $pdf.FullName $ocr --lang eng | Out-Null
    Invoke-KillerPdf redact $ocr $dest --find ssn,email | Out-Null
    $check = Invoke-KillerPdf redact $dest (Join-Path $work "check-$n.pdf") --find ssn,email --dry-run
    if (-not ($check -match 'Would redact 0 areas')) {
        throw "Could not confirm a clean redaction of $($pdf.Name): matches remain or no output was captured"
    }
    Remove-Item -LiteralPath $ocr
}
Remove-Item -LiteralPath $work -Recurse -Force
```

- **Run it from an interactive terminal.** In a scheduled task there is no console, so verification captures nothing and stops the script.
- **On PowerShell 7.4 and later**, leave `$PSNativeCommandUseErrorActionPreference` at `$false`, so the function's own exit-code message is the one raised.
- **File names reach the app through a `.cmd` wrapper.** Names containing `%`, `^`, `&` or `!` may be mangled; rename such files first.

OCR finds only what it can read. A smudged number survives, so tell the user to spot-check the output.

### Other traps

- **OCR languages other than `eng` download on first use**, which needs network access.
- **`optimize` and `protect` refuse signed files** unless given `--invalidate-signatures`. Sign last in any pipeline.
- **Exports to Office formats can change layout.** Tell the user to review them before sharing.
- **A misspelled switch** prints the help and exits 2. A lone verb that is also the name of a file in the current folder opens that file in the GUI instead.

## Engine library (.NET 10, any OS)

Install the .NET 10 SDK first, from a package manager or Microsoft's `dotnet-install.sh`.

```bash
dotnet new console -n PdfTool --framework net10.0 && cd PdfTool
dotnet add package KillerPdf.Engine --version 1.9.8   # the version this skill was checked against
```

It is pure managed C#, so no PDFium, Tesseract or Ghostscript is needed.
The only bundled native library is OpenJPEG, used for JPEG 2000 images, for win-x64, linux-x64, osx-x64 and osx-arm64. On Linux ARM64, files with JPEG 2000 images will not decode.

Facts the API depends on:

- **Page indices are zero-based**, unlike the CLI.
- **`PdfDocument.Open(bytes)`** takes the file's bytes; pass a second argument for a password.
- **Extraction uses unrotated PDF points** with a bottom-left origin.
- **Rendering takes an exact pixel size, not a DPI.** Compute it from `PdfPageInformation.Read(document)`. Swap width and height when `Rotation` is 90 or 270.
- **`PdfRenderedPage.Pixels` is BGRA32**, top-left origin, stride `Width * 4`. The engine has **no PNG or JPEG encoder**: use `scripts/PngWriter.cs` from this skill, which needs no extra package.
- **Edits return new bytes.** `PdfIncrementalPageEditor` and the other incremental editors keep the original bytes, so existing signatures stay verifiable.

Example: print each page's text and save page 1 as a PNG. Copy `scripts/PngWriter.cs` into the project next to `Program.cs`.

```csharp
using KillerPdf.Engine.Documents;
using KillerPdf.Engine.Rendering;

if (args.Length != 2) { Console.Error.WriteLine("usage: PdfTool <in.pdf> <page1.png>"); return 2; }

PdfDocument document = PdfDocument.Open(File.ReadAllBytes(args[0]));

var reader = new PdfPageContentReader(document);
for (int i = 0; i < reader.PageCount; i++)
{
    Console.WriteLine($"===== Page {i + 1} =====");
    foreach (PdfExtractedLine line in reader.Read(i).Lines)
        Console.WriteLine(line.Text);
}

const double Dpi = 150;
PdfPageInformation info = PdfPageInformation.Read(document)[0];
double widthPt = info.PhysicalWidth, heightPt = info.PhysicalHeight;
if (((info.Rotation % 360) + 360) % 180 == 90) (widthPt, heightPt) = (heightPt, widthPt);
int width = Math.Max(1, (int)Math.Round(widthPt * Dpi / 72));
int height = Math.Max(1, (int)Math.Round(heightPt * Dpi / 72));

PdfRenderedPage page = new PdfPageRenderer(document).Render(0, new PdfRenderOptions(width, height));
foreach (string note in page.Diagnostics) Console.Error.WriteLine($"render note: {note}");
PngWriter.WriteBgra(args[1], page.Width, page.Height, page.Pixels.Span);
return 0;
```

`PdfPageInformation.PhysicalWidth` and `PdfExtractedLine.Text` were checked against the 1.9.8 source; the bundled docs do not name them. `Width` and `Height` are in user-space units, which equal points unless the page sets a `UserUnit`.

Scanned pages print no text until OCR runs. The engine's OCR needs `.kpocr` model files in a folder you choose, such as `eng.kpocr`. The library never downloads them, and the sources do not say where to obtain them; see `references/engine-docs/ocr.md`. For a one-off job, running the Windows CLI's `ocr` first is simpler.

### Engine reference

Read the matching file in `references/engine-docs/` before using a feature. Start with `README.md` for an overview with short examples.

| Need | File |
|---|---|
| Open, decrypt, extract text, words, images | `reading.md` |
| Render, color management, proofing | `rendering.md`, `color-review.md` |
| Build new PDFs, fonts | `authoring.md`, `fonts.md` |
| Edit pages and text | `editing.md`, `imposition.md`, `page-furniture.md` |
| Redaction | `redaction.md` |
| Passwords, certificates, signatures, timestamps | `security.md`, `timestamping.md` |
| Forms, XFA, data merge | `forms.md`, `xfa.md`, `data-merge.md` |
| OCR | `ocr.md` |
| Export to Office, HTML, Markdown | `exporting.md` |
| PDF/A, PDF/UA, preflight, accessibility | `conformance.md`, `accessibility.md` |
| Optimize and repair | `optimization.md` |
| Comments, bookmarks, links, layers, attachments | `annotations.md`, `navigation.md`, `layers.md`, `attachments.md` |

The redaction API never applies raster fallbacks silently. Pass only the pages a person reviewed as `ApprovedRasterPages`, never `plan.RasterPages` wholesale.

## Common mistakes

| Mistake | Correction |
|---|---|
| Replacing KillerPDF with OCRmyPDF, PyMuPDF or PDFium | KillerPDF has a CLI and a library that cover these jobs. |
| Running the CLI on Linux | Use the engine; the CLI needs Windows. |
| Calling `KillerPDF.App.exe` directly from a script | Call `killerpdf`, so the script waits and gets the exit code. |
| Redacting a scan without OCR | Run `ocr` first, then verify with `--dry-run`. |
| Assuming `--find ssn` catches every SSN | It needs dashes or spaces; add `--regex` for bare digits. |
| Treating `redact` exit 0 as proof of removal | Exit 0 also means nothing matched; verify the output. |
| Passing passwords on the command line in shared environments | Use `--secrets-stdin`. |
| Mixing page bases | The CLI counts pages from 1, the engine from 0. |
| Passing a DPI to `PdfRenderOptions` | It takes pixels: points times DPI divided by 72. |
| Looking for `SaveAsPng` on the render result | The engine returns raw BGRA; encode it with `scripts/PngWriter.cs`. |
