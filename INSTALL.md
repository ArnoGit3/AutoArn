# Installation Guide -- ARNTECH AUTOMATION TOOLS

## 1. Prerequisites

- A Linux machine (Ubuntu 22.04/24.04 recommended)
- Python 3.12 or newer: `python3 --version`
- `sudo` access (to install the `tesseract-ocr` system package for OCR features)

## 2. Get the code

Unzip the project archive, or clone it, then move into the project directory:

```bash
cd arntech
```

## 3. Automatic install (recommended)

```bash
chmod +x install.sh
./install.sh
```

This will:
1. Verify Python 3 is available
2. Install the `tesseract-ocr` system package via `apt-get` (if available)
3. Create a Python virtual environment at `.venv/`
4. Install all Python dependencies from `requirements.txt`
5. Create the runtime folders (`logs/`, `backups/`, `vault/storage/`, `output/`)

## 4. Manual install (if you prefer not to run the script)

```bash
sudo apt-get update
sudo apt-get install -y tesseract-ocr

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

mkdir -p logs backups vault/storage output
```

## 5. Run the application

```bash
source .venv/bin/activate
python3 main.py
```

On first run, the app will:
- Generate an encryption master key at `security/master.key`
- Create the SQLite database at `database/arntech.db`
- Create a default config file at `config/user_config.yaml`

## 6. Configure email sending (optional, needed for the Email Centre)

1. Go to `https://myaccount.google.com/apppasswords` and generate a Gmail App
   Password for your account (requires 2-Step Verification to be enabled).
2. In the app, go to **Settings > Email (SMTP) configuration** and enter your Gmail
   address and the App Password. The password is stored encrypted, never in
   plaintext.

## 7. Uninstalling

Simply delete the project directory. All data (database, vault, logs, backups) lives
inside it -- nothing is installed system-wide except the optional `tesseract-ocr`
package.

## Troubleshooting

- **"tesseract is not installed" errors when using OCR**: run
  `sudo apt-get install -y tesseract-ocr` manually.
- **SMTP authentication errors**: make sure you're using a Gmail *App Password*, not
  your normal account password, and that 2-Step Verification is enabled on the
  Google account.
- **Permission errors on `security/master.key`**: this file is intentionally
  restricted to owner read/write (`chmod 600`). Don't loosen its permissions.
