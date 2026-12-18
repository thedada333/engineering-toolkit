# Engineering Toolkit (Antigravity Plugin)

Plugin globale unificato e portabile (**Windows + Linux**) per progetti di ingegneria su Google Antigravity.

## Cosa include

### Skill (`skills/`)
1. **`handoff-tracker`** — Aggiorna automaticamente `HANDOFF.md` alla fine di ogni risposta con modifiche e prima di `/compact`.
2. **`cross-platform-guard`** — Garantisce script, percorsi, encoding UTF-8 e fine riga compatibili tra Windows e Linux; include lo scanner `scripts/check_portability.py` (con `--fix-crlf`).
3. **`tech-deck-builder`** — Crea presentazioni tecniche pulite e coerenti con lo stile in `config.json`; include `scripts/build_deck.py` con output **HTML interattivo (stampa PDF 16:9)**, **Marp Markdown** e **PowerPoint `.pptx`** (se `python-pptx` è installato).
4. **`preflight-check`** — Audit pre-consegna / pre-push (segreti hardcoded, `.env`, file spazzatura/pesanti, CRLF, test/lint, `README`/`HANDOFF`) con report `PASS` / `WARN` / `BLOCK` tramite `scripts/preflight_scan.py`.

### Regole sempre attive (`rules/AGENTS.md`)
- Aggiornamento automatico di `HANDOFF.md` sui turni con modifiche.
- Igiene cross-platform Windows + Linux su codice, script e comandi.
- Coordinamento con gli hook di sessione (niente stime duplicate nel testo).

### Hook di sessione (`hooks.json` → `scripts/session_tracker_hook.py`)
- **`PreInvocation`:** mostra la stima iniziale del tempo (`⏱️ Tempo stimato`) a zero token di contesto e opzionalmente blocca l'invio oltre soglia se `blockAboveCompactThreshold: true`.
- **`PostInvocation`:** riepilogo compatto con 2 soli numeri essenziali:
  - `📊 Settimana: 64% rimasta (-0,15%) · Contesto: 62k/100k · ⏱️ 12s` *(via `agy usage --json`, con fallback locale automatico se `agy` non è installata)*
  - Avviso evidente `⚠️ Contesto oltre 100k` per ricordare di eseguire `/compact`.

## Configurazione (`config.json`)

- `compactThresholdTokens`: soglia avviso `/compact` (default `100000`).
- `blockAboveCompactThreshold`: se `true`, blocca nuovi turni sopra soglia (default `false`).
- `showTimeEstimate`: attiva/disattiva la stima iniziale del tempo (default `true`).
- `agyPath`: percorso esplicito di `agy` (lascia `""` per rilevamento automatico su Windows e Linux).
- `weeklyBudgetTokens`: opzionale, usato solo se `agy` non è presente.
- `deck`: palette colori, font, autore e footer per `tech-deck-builder`.
- `preflight`: dimensione massima file (`maxFileSizeMb`) e cartelle ignorate.

## Esportazione su altri PC (Windows e Linux)

Copia l'intera cartella `engineering-toolkit` nella directory plugin globale di Antigravity sull'altro PC:

- **Windows:** `%USERPROFILE%\.gemini\config\plugins\engineering-toolkit\`
- **Linux / macOS:** `~/.gemini/config/plugins/engineering-toolkit/`

### Prerequisiti sull'altro PC
- Python 3.10+ nel `PATH` (`python` o `python3`).
- *(Opzionale, consigliato)* `agy` CLI installata e autenticata per la quota settimanale ufficiale:
  - Windows (PowerShell): `irm https://antigravity.google/cli/install.ps1 | iex`
  - Linux / macOS: `curl -fsSL https://antigravity.google/cli/install.sh | bash`
- *(Opzionale)* `pip install python-pptx` solo se desideri anche l'export diretto in `.pptx` oltre a HTML/PDF e Marp.
