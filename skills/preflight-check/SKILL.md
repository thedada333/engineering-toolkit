---
name: preflight-check
description: >-
  Use this skill before committing, pushing, releasing, or handing off a project
  to run a structured technical pre-delivery audit: secrets scan, junk/large files,
  Windows/Linux portability, tests/linters, and README/HANDOFF completeness.
---

# Preflight Check (Pre-Consegna / Pre-Push)

Checklist strutturata + scanner automatico per verificare che un progetto sia pronto per consegna, demo o `git push`.

## 1. Quando applicarla

- Quando l'utente chiede "fai un preflight check", "controlla il progetto prima del push/consegna" o "verifica che sia tutto pulito".
- Prima di creare una release o consegnare un pacchetto/archivio a colleghi o clienti.

## 2. Procedura in 4 passi

### Passo 1 — Scansione statica automatica
Lancia lo scanner zero-dipendenze `../../scripts/preflight_scan.py`:
- **Windows:** `python "<plugin_root>\scripts\preflight_scan.py" "<project_dir>"`
- **Linux/macOS:** `python3 "<plugin_root>/scripts/preflight_scan.py" "<project_dir>"`
*(Opzione `--json` per output strutturato.)*

Lo scanner controlla automaticamente:
- **BLOCKER:** possibili segreti/credenziali hardcoded (API key, private key `-----BEGIN ... PRIVATE KEY-----`, token AWS/GitHub/Google/Slack, password assegnate in chiaro), file `.env` non ignorati.
- **WARNING:** file binari/pesanti oltre `preflight.maxFileSizeMb` (default 10 MB), file temporanei/spazzatura (`*.log`, `*.tmp`, `*.bak`, `.DS_Store`, `Thumbs.db`), script `.sh` con fine riga `CRLF`, percorsi assoluti hardcoded (`C:\Users\...`, `/home/...`), marker critici (`FIXME`, `HACK`, `XXX`, `DO NOT COMMIT`).
- **HYGIENE:** presenza di `README.md`, `.gitignore`, `.gitattributes`, `HANDOFF.md`.

### Passo 2 — Stato Git (se è un repository Git)
Esegui `git status --short` e `git diff --stat` per individuare file modificati inattesi, file untracked o binari non voluti.

### Passo 3 — Test, build e lint del progetto
Identifica ed esegui la suite rilevante (es. `pytest`, `npm test`, `cargo test`, `ruff`, `eslint`, compilazione/verifica sintassi) e riporta l'esito reale senza omettere fallimenti.

### Passo 4 — Report semaforico finale
Presenta sempre il risultato con questo formato compatto:

- **Esito globale:** `PASS` (pronto), `WARN` (pronto con riserve) oppure `BLOCK` (fermare il push/consegna finché non si risolvono i blocker).
- **BLOCKER** (se presenti): file, riga/motivo e azione correttiva esatta.
- **WARNING:** elementi consigliati da sistemare.
- **VERIFICHE:** esito di test/lint/git e stato di `README.md` / `HANDOFF.md`.
- Chiedi conferma (o applica subito se richiesto) per i fix automatici proposti.
