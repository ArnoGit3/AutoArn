# User Manual -- ARNTECH AUTOMATION TOOLS

## Starting the application

```bash
source .venv/bin/activate
python3 main.py
```

You'll see the ARNTECH banner, a short boot sequence, and then the compliance warning
screen. You must accept the terms to continue -- read them carefully; they cover
lawful use, logging, and your responsibility for the accuracy of information you
provide.

## Main Menu

| # | Option | What it does |
|---|--------|---------------|
| 1 | File NIL Return | Guided wizard to declare no taxable income for a period; generates a PDF summary |
| 2 | File Employment Return using P9 | Manual entry, PDF import, or Excel import of P9 data; computes PAYE/NSSF and generates a PDF |
| 3 | Rental Income Assistance | Add one or more rental properties; computes simplified rental tax and generates a PDF |
| 4 | Business Income Assistance | Enter business financials; computes Turnover Tax eligibility/amount and generates a PDF |
| 5 | Generate Tax Computation | Standalone calculators: PAYE, rental, business/TOT, penalty & interest |
| 6 | Generate PDF Reports | Browse previously generated returns/letters; build a consolidated taxpayer report |
| 7 | Register taxpayer documents | Register a document into the encrypted vault (with SHA-256 hashing) |
| 8 | Manage taxpayer profiles | Create, search, edit, archive/delete, and export taxpayer profiles |
| 9 | Contact KRA Support | Category-based request wizard; routes to specialised wizards where relevant |
| 10 | Generate official request letters | Full letter template library (PIN/email/phone updates, objections, waivers, TCC requests, etc.) |
| 11 | Email Centre | Compose, preview, preflight-check, and send emails via SMTP; view history |
| 12 | Settings | SMTP configuration, save folder, PDF logo, theme/accessibility, auto-backup |
| 13 | Backup Database | Create a timestamped encrypted backup archive |
| 14 | Restore Database | Restore from a previous backup (irreversible -- confirmation required) |
| 15 | View Logs | Browse the application log, error log, and database audit trail |
| 17 | More Tools | Dashboard, Reminders, OCR Import, PDF Utilities, Accountant Mode, Plugins |
| 16 | Exit | Quit the application |

## Special wizards (reached via "Contact KRA Support")

### TOT Obligation Correction Wizard
For taxpayers who have had **Turnover Tax (TOT)** mistakenly registered as an
obligation against their PIN. Collects your details, business history, and reason,
then generates a professional correction request letter (editable before saving) and
offers to draft the accompanying email.

### KRA Amnesty Application Assistant
Collects everything needed for a tax amnesty request: obligations, periods, penalty
nature, filing/payment status, and reason. It **always** generates the request letter,
PDF, and email draft automatically. It then gives you clear, step-by-step guidance for
completing the actual submission on the official KRA iTax portal -- this last step is
intentionally never automated, since it requires your authenticated portal session.

## Document Vault & OCR

Use **Register taxpayer documents** to store a document by hand, or **More Tools >
OCR-Assisted Document Import** to have the app attempt to read fields (name, PIN,
National ID, dates) from a scanned image or PDF. You will always be shown the
extracted values and asked to confirm or correct each one before anything is saved --
OCR is best-effort and scan quality varies.

All vault files are encrypted at rest and hashed (SHA-256) for integrity checking.

## Email Centre

Before sending, the Smart Email Assistant checks:
- The recipient address looks valid
- The subject and body aren't suspiciously short/empty
- All attached files actually exist on disk

If issues are found, you can still choose to send anyway, or go back and fix them.

## Accountant Mode

Found under **More Tools > Accountant Mode**. Lets you:
- Bulk-import clients from a CSV (`full_name, kra_pin, national_id, phone, email,
  county, address, employer` columns)
- Bulk-generate NIL returns for multiple selected clients at once
- Filter/search clients by county

## Reminders

Found under **More Tools > Reminders**. Generate the standard set of annual filing
reminders for a profile, mark reminders complete, and export all pending reminders to
a `.ics` file you can import into any calendar app.

## Backups

Backups are zip archives containing the database, the encryption master key, and
(optionally) the vault contents. **Keep backups somewhere safe** -- without the master
key, encrypted data in a restored database cannot be read.

## Dry Run / offline behaviour

The application works fully offline except for: sending emails, and the optional
update check. All document preparation (returns, letters, computations) works without
an internet connection.
