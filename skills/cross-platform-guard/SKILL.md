---
name: cross-platform-guard
description: >-
  Use this skill to ensure scripts, code, build configs, and documentation work
  cleanly across Windows (PowerShell/CMD), Linux (Bash/sh), and macOS (Zsh/Bash),
  or when the user asks to audit or fix cross-platform portability issues in a
  repository.
---

# Cross-Platform Guard (Windows + Linux + macOS)

Checklist e scanner automatico per eliminare i problemi tipici nel passaggio tra PC Windows, Linux e macOS.

## 1. Quando applicarla

- Quando scrivi o modifichi script (`.py`, `.sh`, `.ps1`, `Makefile`, `package.json`, `hooks.json`, CI/CD).
- Quando l'utente chiede di rendere portabile un progetto o di verificare la compatibilità Windows/Linux/macOS.
- Quando crei un nuovo repository destinato a essere usato su più sistemi operativi.

## 2. Scanner automatico (`../../scripts/check_portability.py`)

Esegui lo scanner sul progetto target (zero dipendenze esterne, Python 3.10+):

- **Windows (PowerShell):**
  `python "<plugin_root>\scripts\check_portability.py" "<project_dir>"`
- **Linux / macOS:**
  `python3 "<plugin_root>/scripts/check_portability.py" "<project_dir>"`

Flag utili:
- `--json`: output strutturato JSON per elaborazione o report.
- `--fix-crlf`: converte automaticamente `CRLF` → `LF` nei file `.sh` e negli script con shebang `#!/...`.

Cosa rileva automaticamente:
1. Script `.sh` o con shebang Unix salvati con fine riga `CRLF` (`\r\n`, causa di errori `/bin/bash^M` su Linux).
2. Percorsi assoluti user-specific (`C:\Users\...`, `/home/<user>/...`, `/Users/<user>/...`).
3. File Python che aprono file di testo (`open(...)`, `read_text()`, `write_text()`) senza `encoding="utf-8"`.
4. Assunzioni OS-specific non protette (es. `os.system("rm -rf ...")`, comandi bash hardcoded in `package.json`/`hooks.json`, `python3` hardcoded senza fallback su Windows).
5. Assenza di `.gitattributes` in repository Git con script misti Windows/Linux.

## 3. Regole pratiche di correzione

- **Percorsi:** usa `pathlib.Path` (Python) o `path.join` (Node) invece di concatenare stringhe con `\` o `/`.
- **Fine riga Git:** aggiungi un `.gitattributes` minimo nella root del repo:
  ```gitattributes
  * text=auto eol=lf
  *.ps1 text eol=crlf
  *.bat text eol=crlf
  *.cmd text eol=crlf
  *.sh text eol=lf
  ```
- **Invocazione Python in config/hook cross-platform:** `python script.py || python3 script.py` (funziona sia in `cmd /c` che in `sh -c`).
- **PowerShell 5.1 vs Bash:** non assumere `&&`, `||`, `export`, `rm -rf`, `grep`, `head` su Windows PowerShell 5.1; usa script Python quando la logica supera 2 righe.
- **Encoding:** forza sempre `encoding="utf-8"` in lettura/scrittura testo e `errors="replace"` quando leggi stdout di sottoprocessi esterni.
