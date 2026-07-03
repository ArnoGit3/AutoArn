# Building a Standalone Executable (PyInstaller)

These steps package ARNTECH AUTOMATION TOOLS into a single Linux executable that does
not require the user to have Python installed.

## 1. Install PyInstaller (inside your virtual environment)

```bash
source .venv/bin/activate
pip install pyinstaller
```

## 2. Build

From the project root:

```bash
pyinstaller \
  --name arntech-automation-tools \
  --onefile \
  --collect-all rich \
  --collect-all questionary \
  --collect-all pyfiglet \
  --collect-all reportlab \
  --collect-all fpdf2 \
  --collect-all pdfplumber \
  --collect-all pytesseract \
  --collect-all qrcode \
  --add-data "templates:templates" \
  main.py
```

- `--onefile` produces a single self-contained binary at `dist/arntech-automation-tools`.
- `--collect-all` ensures packages with runtime data files (fonts, etc.) are bundled
  correctly -- omitting these for `pyfiglet` in particular will break the startup
  banner.
- `tesseract-ocr` itself is a **system binary**, not a Python package -- it is not
  bundled by PyInstaller and must still be installed on the target machine
  (`sudo apt-get install tesseract-ocr`) for OCR features to work.

## 3. Run the built executable

```bash
./dist/arntech-automation-tools
```

The executable will create `database/`, `logs/`, `backups/`, and `vault/storage/`
folders relative to wherever it is run from, exactly like running `main.py` directly.

## 4. Distributing

Ship the single `dist/arntech-automation-tools` file together with:
- A note that `tesseract-ocr` must be installed separately for OCR features
- The `INSTALL.md` and `USER_MANUAL.md` files for reference

## Notes on reproducible builds

- Build on the oldest Linux distribution you intend to support (glibc
  forward-compatibility, not backward-compatibility, is what matters for PyInstaller
  binaries).
- Re-run the build after any dependency version change in `requirements.txt`.
