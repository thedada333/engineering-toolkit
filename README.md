# Engineering Toolkit (Antigravity Plugin)

Plugin globale unificato e portabile (**Windows + Linux + macOS**) per progetti di ingegneria su Google Antigravity.

## Cosa include

### Skill (`skills/`)
1. **`handoff-tracker`** — Aggiorna automaticamente `HANDOFF.md` alla fine di ogni risposta con modifiche e prima di `/compact`.
2. **`cross-platform-guard`** — Garantisce script, percorsi, encoding UTF-8 e fine riga compatibili tra Windows, Linux e macOS; include lo scanner `scripts/check_portability.py` (con `--fix-crlf`).
3. **`tech-deck-builder`** — Crea presentazioni tecniche pulite e coerenti con lo stile in `config.json`; include `scripts/build_deck.py` con output **HTML interattivo (stampa PDF 16:9)**, **Marp Markdown** e **PowerPoint `.pptx`** (se `python-pptx` è installato).
4. **`preflight-check`** — Audit pre-consegna / pre-push (segreti hardcoded, `.env`, file spazzatura/pesanti, CRLF, test/lint, `README`/`HANDOFF`) con report `PASS` / `WARN` / `BLOCK` tramite `scripts/preflight_scan.py`.

### Regole sempre attive (`rules/AGENTS.md`)
- Aggiornamento automatico di `HANDOFF.md` sui turni con modifiche.
- Igiene cross-platform Windows + Linux + macOS su codice, script e comandi.
- Coordinamento con gli hook di sessione (niente stime duplicate nel testo).

### Hook di sessione (`hooks.json`)
- **`SessionStart` (`scripts/sync_plugin.py hook`):** esegue automaticamente un `git pull --rebase --autostash` silenzioso e *fail-open* all'avvio di ogni nuova chat (con throttling di 2 minuti e auto-abort sicuro in caso di conflitti), mantenendo il plugin aggiornato tra tutti i dispositivi.
- **`PreInvocation` (`scripts/session_tracker_hook.py pre`):** mostra la stima iniziale del tempo (`⏱️ Tempo stimato`) a zero token di contesto e opzionalmente blocca l'invio oltre soglia se `blockAboveCompactThreshold: true`.
- **`PostInvocation` (`scripts/session_tracker_hook.py post`):** riepilogo compatto con 2 soli numeri essenziali:
  - `📊 Settimana: 64% rimasta (-0,15%) · Contesto: 62k/100k · ⏱️ 12s` *(via `agy usage --json`, con fallback locale automatico se `agy` non è installata)*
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

## Sincronizzazione multi-dispositivo (Windows, Linux e macOS)

Vedi la guida compatta in [docs/Guida_Sync_Engineering_Toolkit.pdf](docs/Guida_Sync_Engineering_Toolkit.pdf).

### Setup rapido su un nuovo PC
- **Windows (PowerShell):**
  ```powershell
  git clone https://github.com/thedada333/engineering-toolkit.git "$env:USERPROFILE\.gemini\config\plugins\engineering-toolkit"
  ```
- **Linux / macOS (Bash / Zsh):**
  ```bash
  git clone https://github.com/thedada333/engineering-toolkit.git ~/.gemini/config/plugins/engineering-toolkit
  ```

### Comandi manuali utili (`scripts/sync_plugin.py`)
- `python scripts/sync_plugin.py pull` — scarica subito gli aggiornamenti
- `python scripts/sync_plugin.py push -m "descrizione"` — committa, integra (`pull --rebase`) e carica su GitHub
- `python scripts/sync_plugin.py status` — verifica stato Git, branch e `config.local.json`

### Prerequisiti sul dispositivo
- Git + Python 3.10+ nel `PATH` (`python` su Windows, `python3` su Linux/macOS):
  - **Windows:** `winget install -e --id Git.Git`
  - **Linux (Ubuntu/Debian):** `sudo apt update && sudo apt install -y git python3`
  - **macOS:** `xcode-select --install` (o con Homebrew: `brew install git python`)
- *(Opzionale, consigliato)* `agy` CLI (v1.5.22+) installata e autenticata per la quota settimanale ufficiale:
  - Windows (PowerShell): `irm https://antigravity.google/cli/install.ps1 | iex`
  - Linux / macOS: `curl -fsSL https://antigravity.google/cli/install.sh | bash`
- *(Opzionale)* `pip install python-pptx` solo se desideri anche l'export diretto in `.pptx` oltre a HTML/PDF e Marp.
