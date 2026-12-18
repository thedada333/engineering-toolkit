# Engineering Toolkit (Antigravity Plugin)

Plugin globale unificato e portabile (**Windows + Linux + macOS**) per progetti di ingegneria su Google Antigravity.

## Cosa include

### Skill (`skills/`)
1. **`handoff-tracker`** — Aggiorna automaticamente `HANDOFF.md` alla fine di ogni risposta con modifiche e prima di `/compact`.
2. **`cross-platform-guard`** — Garantisce script, percorsi, encoding UTF-8 e fine riga compatibili tra Windows, Linux e macOS; include lo scanner `scripts/check_portability.py` (con `--fix-crlf`).
3. **`tech-deck-builder`** — Crea presentazioni tecniche pulite e coerenti con lo stile in `config.json`; include `scripts/build_deck.py` con output **HTML interattivo (stampa PDF 16:9)**, **Marp Markdown** e **PowerPoint `.pptx`** (se `python-pptx` è installato).
4. **`preflight-check`** — Audit pre-consegna / pre-push (segreti hardcoded, `.env`, file spazzatura/pesanti, CRLF, test/lint, `README`/`HANDOFF`) con report `PASS` / `WARN` / `BLOCK` tramite `scripts/preflight_scan.py`.
5. **`root-cause-debug`** — Flusso disciplinato di debugging in 5 passi (riproduzione, ipotesi falsificabili, isolamento causa radice, fix minimo e verifica di regressione) per evitare patch a tentoni.
6. **`pr-review`** — Revisione strutturata di Pull Request e `git diff` locale (bug logici, edge case, regressioni, sicurezza, test mancanti) con severità `[BLOCKER]` / `[MAJOR]` / `[MINOR]` e verdetto finale.

### Regole sempre attive (`rules/AGENTS.md`)
- Aggiornamento automatico di `HANDOFF.md` sui turni con modifiche.
- Igiene cross-platform Windows + Linux + macOS su codice, script e comandi.
- Coordinamento con gli hook di sessione (niente stime duplicate nel testo).

### Hook di sessione (`hooks.json`)
- **`SessionStart` (`scripts/sync_plugin.py hook`):** esegue automaticamente un `git pull --rebase --autostash` silenzioso e *fail-open* all'avvio di ogni nuova chat (con throttling di 2 minuti e auto-abort sicuro in caso di conflitti), mantenendo il plugin aggiornato tra tutti i dispositivi.
- **`PreInvocation` (`scripts/session_tracker_hook.py pre`):** mostra la stima iniziale del tempo (`⏱️ Tempo stimato`) a zero token di contesto e opzionalmente blocca l'invio oltre soglia se `blockAboveCompactThreshold: true`.
- **`PostInvocation` (`scripts/session_tracker_hook.py post`):** riepilogo compatto a fine turno:
  - `📊 Settimana: 64% rimasta (-0,15%) · 5h: 72% · Contesto: 62k/100k · ⏱️ 12s` *(via `agy usage --json`, con fallback locale automatico se `agy` non è installata o è obsoleta)*
  - Avviso evidente `⚠️ Contesto oltre 100k` per ricordare di eseguire `/compact`.

## Configurazione (`config.json` e `config.local.json`)

- `compactThresholdTokens`: soglia avviso `/compact` (default `100000`).
- `blockAboveCompactThreshold`: se `true`, blocca nuovi turni sopra soglia (default `false`).
- `showTimeEstimate`: attiva/disattiva la stima iniziale del tempo (default `true`).
- `sync`: controllo dell'auto-sync (`autoPullOnSessionStart`, `minPullIntervalSeconds`, `timeoutSeconds`, `remote`, `branch`).
- `agyPath`: percorso esplicito di `agy` (lascia `""` per rilevamento automatico su Windows, Linux e macOS, incluso `/opt/homebrew/bin/agy`).
- `weeklyBudgetTokens`: opzionale, usato solo se `agy` non è presente.
- `deck`: palette colori, font, autore e footer per `tech-deck-builder`.
- `preflight`: dimensione massima file (`maxFileSizeMb`) e cartelle ignorate.
- **Override per singolo PC (`config.local.json`):** file opzionale escluso da Git (`.gitignore`) che sovrascrive solo le chiavi locali desiderate senza mai generare conflitti di sync.

## Installazione rapida (repository pubblica — Windows, Linux e macOS)

La repository è **pubblica**: non serve alcun account GitHub né `gh auth login`. Basta un solo comando `git clone` e il plugin si aggiorna automaticamente in sola lettura a ogni nuova chat su Antigravity.

- **Windows (PowerShell):**
  ```powershell
  git clone https://github.com/thedada333/engineering-toolkit.git "$env:USERPROFILE\.gemini\config\plugins\engineering-toolkit"
  ```
- **Linux / macOS (Bash / Zsh):**
  ```bash
  git clone https://github.com/thedada333/engineering-toolkit.git ~/.gemini/config/plugins/engineering-toolkit
  ```

Dopo il clone, apri una **nuova chat** su Antigravity: skill, regole e hook sono subito attivi. Per personalizzare soglie o percorsi solo sul tuo PC senza conflitti agli aggiornamenti, crea un file `config.local.json` nella cartella del plugin.

### Verifica e comandi manuali (`scripts/sync_plugin.py`)
Usa `python` su Windows e `python3` su Linux/macOS:
- `python scripts/sync_plugin.py status` — verifica stato Git, branch, auto-pull e `config.local.json`
- `python scripts/sync_plugin.py pull` — forza subito `git pull --rebase --autostash` ignorando il cooldown di 2 minuti
- *(Solo maintainer con accesso in scrittura)* `python scripts/sync_plugin.py push -m "descrizione"` — committa, integra (`pull --rebase`) e carica su GitHub

Vedi anche la guida compatta multi-dispositivo in [docs/Guida_Sync_Engineering_Toolkit.pdf](docs/Guida_Sync_Engineering_Toolkit.pdf).

### Prerequisiti sul dispositivo
- Git + Python 3.10+ nel `PATH` (`python` su Windows, `python3` su Linux/macOS):
  - **Windows:** `winget install -e --id Git.Git`
  - **Linux (Ubuntu/Debian):** `sudo apt update && sudo apt install -y git python3`
  - **macOS:** `xcode-select --install` (o con Homebrew: `brew install git python`)
- *(Opzionale, consigliato)* `agy` CLI (**v1.5.22+**) installata e autenticata per le quote ufficiali (`Settimana` e `5h`). Se hai una versione precedente, esegui `agy update`:
  - Windows (PowerShell): `irm https://antigravity.google/cli/install.ps1 | iex`
  - Linux / macOS: `curl -fsSL https://antigravity.google/cli/install.sh | bash`
- *(Opzionale)* `pip install python-pptx` solo se desideri anche l'export diretto in `.pptx` oltre a HTML/PDF e Marp.
