# ARNTECH AUTOMATION TOOLS

**Professional KRA Automation Suite** -- a production-grade, terminal-based Python
application to help taxpayers and accountants in Kenya prepare tax filings, letters,
and correspondence with the Kenya Revenue Authority (KRA).

> This software is a **preparation aid**. It generates documents, computations, and
> official iTax portal on your behalf. Every generated document should be reviewed and
> filed by you through the official channels. See the in-app warning screen for full
> terms.

## Quick Start

```bash
./install.sh
source .venv/bin/activate
python3 main.py
```

See `INSTALL.md` for a step-by-step guide and `USER_MANUAL.md` for how to use every
feature.

## Feature Overview

- **Taxpayer profile management** -- create, search, edit, archive, export (CSV/JSON)
- **NIL Returns** -- guided wizard + PDF generation
- **Employment Returns (P9)** -- manual entry, PDF import, or Excel import, with a full
  PAYE/NSSF calculation engine
- **Rental Income & Business Income modules** -- with simplified MRI/TOT computations
- **Tax Computation calculators** -- PAYE, rental, business/TOT, penalty & interest
- **Document Registration & Encrypted Vault** -- SHA-256 hashed, Fernet-encrypted
  storage for supporting documents
- **OCR-Assisted Import** -- extract candidate fields from scanned IDs, PIN
  certificates, P9s, and KRA letters (Tesseract OCR), always reviewed by the user
  before saving
- **Letter Generator & Template Library** -- professional PDF letters with QR codes,
  reference numbers, and a digital-signature placeholder, covering obligation changes,
  waivers, objections, TCC requests, and more
- **Contact KRA Support Wizard** -- category-based request routing
- **Special TOT Correction Wizard** -- for tax obligations mistakenly registered as
  Turnover Tax
- **KRA Amnesty Application Assistant** -- prepares all documents automatically and
  gives step-by-step guidance for the parts that must be completed on the official
  iTax portal (portal submission is intentionally never automated)
- **Email Centre** -- SMTP (Gmail App Password) sending with a Smart Email Assistant
  that checks for missing attachments/info before sending
- **PDF Utilities** -- merge, split, compress, rotate, reorder, password
  protect/remove
- **Accountant Mode** -- bulk client import (CSV), bulk NIL filing, client filtering
- **Client Dashboard** -- profiles, recent activity, pending reminders, statistics
- **Automatic Reminders** -- standard deadline reminders + `.ics` calendar export
- **Backups** -- encrypted zip backup/restore of the database, vault, and master key
- **Plugin system** -- drop a `.py` file with a `register()` function into `plugins/`
  to add new modules without touching the core app
- **Audit trail & logging** -- every operation logged (loguru + database audit table)
- **Full input validation & SQL-injection-safe** parameterized queries throughout
- **Encryption at rest** for sensitive fields (Fernet/AES) and document contents

## Project Structure

```
arntech/
  config/       Settings, constants, YAML config loader
  database/     SQLite connection + repository layer (parameterized queries only)
  email_engine/ SMTP client + smart email composer/preflight checks
  letters/      Letter template library + PDF generator
  ocr/          Tesseract-based OCR pipeline
  pdf_engine/   Core PDF builder + standalone PDF utilities (merge/split/etc.)
  plugins/      Drop-in plugin modules, auto-discovered at runtime
  security/     Encryption, hashing, input validation
  tax/          Tax calculation engine + NIL/Employment/Rental/Business modules
  ui/           All interactive Rich/Questionary screens
  utils/        Logging, backups, reminders, exporters, session/crash recovery
  vault/        Encrypted document vault manager
  tests/        Unit tests
  logs/         Runtime logs (created automatically)
  backups/      Backup archives (created automatically)
  main.py       Application entry point
```

## Requirements

- Linux (developed and tested on Ubuntu 24.04)
- Python 3.12+
- `tesseract-ocr` system package (for OCR features)

## Security Notes

- All sensitive taxpayer fields (national ID, phone, email, address) and the SMTP
  password are encrypted at rest using Fernet (AES-128-CBC + HMAC).
- Document files stored in the vault are encrypted as whole files, not just their
  metadata.
- The master encryption key lives at `security/master.key` (0600 permissions) --
  **back this up together with the database**, or encrypted data becomes
  unrecoverable.
- All database queries use parameterized SQL; no string-formatted SQL is used
  anywhere in the codebase.
- **Before real production use**: delete the bundled `database/arntech.db` and
  `security/master.key` (both are demo artifacts from `tests/seed_sample_data.py`) so
  the app generates a fresh, private key and empty database on first run.

## Building a standalone executable

See `BUILD.md` for PyInstaller packaging instructions.

## License / Author

Arntech, 2026. For lawful tax administration assistance only.
