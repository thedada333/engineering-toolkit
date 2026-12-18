# Project Handoff

> **Ultimo aggiornamento:** 2026-12-18 11:20

## Stato attuale
Plugin globale unificato `engineering-toolkit` (`~/.gemini/config/plugins/engineering-toolkit/`), portabile tra Windows, Linux e macOS, versionato in repository GitHub pubblico (`thedada333/engineering-toolkit`) con **auto-sync multi-dispositivo attivo**:
- `SessionStart` hook (`scripts/sync_plugin.py hook`) per auto-pull silenzioso (`git pull --rebase --autostash`, cooldown 2 min, timeout 6s, fail-open offline, auto-abort su conflitto).
- CLI `scripts/sync_plugin.py` (`pull` / `push -m "..."` / `status`) + regola always-on in `rules/AGENTS.md` per push automatico a ogni modifica del plugin.
- Override per singolo PC tramite `config.local.json` (in `.gitignore`) supportato da tutti gli script.
- Guida compatta A4 (2 pagine) in `docs/Guida_Sync_Engineering_Toolkit.pdf`.

## Prossimi passi
- [ ] (Consigliato) Disattivare il vecchio plugin `token-tracker` dalla pagina Customizations (`customization://token-tracker`) per evitare il doppio blocco di token in chat.
- [ ] (Opzionale) Personalizzare palette, font e autore nella sezione `"deck"` di `config.json` per le presentazioni.
- [ ] (Opzionale) Installare `python-pptx` (`pip install python-pptx`) se si vuole anche l'export nativo `.pptx` oltre a HTML/PDF e Marp.
- [ ] (Opzionale) Clonare `https://github.com/thedada333/engineering-toolkit.git` sugli altri PC Windows/Linux in `~/.gemini/config/plugins/engineering-toolkit/` e aggiornare in futuro con `git pull`.

## Decisioni chiave
- **Plugin unico portabile (`engineering-toolkit`)**: tutte le skill di ingegneria, la rule always-on e gli hook di sessione vivono in una sola cartella replicabile 1:1 tra Windows e Linux.
- **Output post-turno minimalista**: barra compatta con quota settimanale, finestra `5h` e contesto (`Settimana: XX% rimasta · 5h: YY% · Contesto: XXk/100k · ⏱️ Xs`), mantenendo invariato l'avviso `⚠️` oltre i `100.000` token per `/compact`.
- **Zero dipendenze obbligatorie**: tutti gli script (`session_tracker_hook.py`, `check_portability.py`, `preflight_scan.py`, `build_deck.py` HTML/Marp) funzionano con la sola libreria standard Python; `python-pptx` è opzionale per `.pptx`.
- **Limite piattaforma su `/compact`**: Antigravity consente l'esecuzione di `/compact` solo all'utente; mantenuto avviso automatico a `>= 100k` token + guardia opzionale `blockAboveCompactThreshold`.

## Registro modifiche

### 2026-12-18 11:20 — Guida PDF aggiornata per condivisione pubblica (Windows / Linux / macOS)
- **Sintesi**: rigenerata la guida PDF A4 (2 pagine) in `docs/Guida_Sync_Engineering_Toolkit.pdf` per la repository pubblica: rimossi `gh auth login` e `git config` personali, aggiunto supporto macOS (3 colonne Windows/Linux/macOS), elenco completo delle 6 skill, barra quota `Settimana + 5h` e nota `agy update` per `v1.5.22+`.
- **File modificati**:
  - `docs/Guida_Sync_Engineering_Toolkit.pdf` — aggiornato (82 KB, verificato visivamente pagina per pagina via `pdftoppm`).
  - `HANDOFF.md` — registrato aggiornamento guida PDF.
- **Verifica**: ispezione visiva di entrambe le pagine A4 (zero tagli/sovrapposizioni), `preflight_scan.py` (`PASS`) e push su `origin/main` via `scripts/sync_plugin.py push`.

### 2026-12-18 11:15 — Nuova skill `pr-review` (PR review & diff audit)
- **Sintesi**: aggiunta la skill unificata `pr-review` per revisione strutturata di PR e `git diff` locali (5 assi di audit, severità `[BLOCKER]`/`[MAJOR]`/`[MINOR]`, verdetto `APPROVE` / `APPROVE WITH NITS` / `REQUEST CHANGES`) e aggiornati `README.md` e `plugin.json`.
- **File modificati**:
  - `skills/pr-review/SKILL.md` — creata nuova skill `pr-review`.
  - `README.md`, `plugin.json`, `HANDOFF.md` — aggiunta documentazione, descrizione e prompt suggerito per `pr-review`.
- **Verifica**: validazione JSON `plugin.json`, `check_portability.py`, `preflight_scan.py` (`PASS`), misura impatto token del plugin e push su `origin/main` via `scripts/sync_plugin.py push`.

### 2026-12-18 11:12 — Finestra quota 5h, nuova skill `root-cause-debug` e README per repo pubblica
- **Sintesi**: aggiunta la percentuale rimanente della finestra `5h` nella barra `PostInvocation` da `agy usage --json`, creata la skill `root-cause-debug` (flusso disciplinato in 5 passi), e aggiornati `README.md`, `plugin.json` e `rules/AGENTS.md` per l'uso su repository pubblica (installazione 1-comando in sola lettura + nota `agy update` per `v1.5.22+`).
- **File modificati**:
  - `scripts/session_tracker_hook.py` — aggiunti `_is_five_hour_window`, `_extract_five_hour_from_group`, `extract_five_hour_quota` e visualizzazione `· 5h: XX%` accanto alla quota settimanale.
  - `skills/root-cause-debug/SKILL.md` — creata nuova skill di debugging disciplinato in 5 passi.
  - `README.md`, `plugin.json`, `rules/AGENTS.md` — documentata finestra `5h`, aggiunta `root-cause-debug`, chiarita installazione pubblica (senza `gh auth`) vs maintainer.
  - `HANDOFF.md` — aggiornato registro modifiche e decisioni chiave.
- **Verifica**: `py_compile`, test unitario live su `extract_weekly_quota` + `extract_five_hour_quota` con JSON reale di `agy usage --json`, `check_portability.py`, `preflight_scan.py` (`PASS`) e push su `origin/main` via `scripts/sync_plugin.py push`.

### 2026-12-18 10:58 — Supporto completo macOS (Apple Silicon + Intel) e aggiornamento documentazione
- **Sintesi**: completato il supporto macOS (incluso rilevamento automatico `/opt/homebrew/bin/agy` su Apple Silicon) e aggiornati metadati, regole e documentazione a Windows + Linux + macOS (con prerequisiti macOS/Homebrew e stato repo pubblico).
- **File modificati**:
  - `scripts/session_tracker_hook.py` — aggiunto `Path("/opt/homebrew/bin/agy")` in `resolve_agy_binary()` per macOS Apple Silicon.
  - `scripts/check_portability.py`, `plugin.json`, `README.md`, `rules/AGENTS.md`, `skills/cross-platform-guard/SKILL.md` — estesi riferimenti, prerequisiti e controlli a Windows + Linux + macOS.
  - `HANDOFF.md` — aggiornato con stato repo pubblico e supporto macOS.
- **Verifica**: `py_compile`, `check_portability.py`, `preflight_scan.py` (`PASS`, 0 blocker / 0 warning) e push su `origin/main` via `scripts/sync_plugin.py push`.

### 2026-12-18 09:38 — Auto-sync Git multi-dispositivo (Opzione 1) + guida PDF compatta
- **Sintesi**: implementato l'auto-sync multi-dispositivo del plugin tramite hook `SessionStart`, CLI `sync_plugin.py`, supporto `config.local.json` per override per-PC, regola always-on di auto-push e guida PDF A4 (2 pagine) per configurare nuovi dispositivi Windows/Linux.
- **File modificati**:
  - `scripts/sync_plugin.py` — creato (`hook`, `pull`, `push`, `status`, fail-open offline, throttling 120s, `git rebase --abort` sicuro sui conflitti)
  - `hooks.json` — aggiunto hook `SessionStart` cross-platform (`python || python3`)
  - `config.json` — aggiunta sezione `"sync"` (`autoPullOnSessionStart`, `minPullIntervalSeconds`, `timeoutSeconds`, `remote`, `branch`)
  - `.gitignore` — escluso `config.local.json`
  - `scripts/session_tracker_hook.py`, `scripts/build_deck.py`, `scripts/preflight_scan.py` — aggiunto caricamento override da `config.local.json`
  - `rules/AGENTS.md`, `README.md` — documentati auto-sync, `sync_plugin.py` e `config.local.json`
  - `docs/Guida_Sync_Engineering_Toolkit.pdf` — creata guida compatta A4 (2 pagine, verificata visivamente)
- **Verifica**: suite `test_engineering_toolkit.py` (con repo Git locale bare + push/pull/SessionStart + `config.local.json` + `check_portability.py` + `preflight_scan.py`), verifica visiva del PDF (2 pagine pulite senza tagli), push su `origin/main` via `scripts/sync_plugin.py push`.

### 2026-12-18 09:26 — Creazione repository GitHub privato (`thedada333/engineering-toolkit`)
- **Sintesi**: installati Git (`2.56.1.2`) e GitHub CLI (`2.108.0`) via `winget`, aggiunti `.gitignore` e `.gitattributes` cross-platform, eseguito preflight check (`PASS`, 0 blocker / 0 warning), autenticato account GitHub `thedada333`, inizializzato repo locale su `main`, creata repo privata su GitHub ed eseguito primo push.
- **File modificati**:
  - `.gitignore` — creato (esclude `__pycache__/`, `.state/`, file temporanei e di OS/editor)
  - `.gitattributes` — creato (normalizzazione LF/CRLF tra Linux e Windows)
  - `HANDOFF.md` — aggiornato con setup Git/GitHub
- **Verifica**: `preflight_scan.py` esito `PASS` (16 file scansionati, 0 blocker, 0 warning, igiene repo 4/4 `[OK]`), commit e push su `origin/main` completati.

### 2026-12-18 09:12 — Fix esecuzione live hook (`hooks.json` schema + encoding Windows)
- **Sintesi**: diagnosticato il motivo per cui `PreInvocation` (stima tempo) e `PostInvocation` (recap token/contesto) non apparivano in chat; corretti entrambi i bug riscontrati.
- **File modificati**:
  - `hooks.json` — rimosso il wrapper esterno `"hooks": { ... }` non conforme allo schema Antigravity (le chiavi top-level devono essere direttamente i nomi degli hook), aggiunto `"type": "command"` esplicito e portato `PreInvocation.timeout` a `15`s.
  - `scripts/session_tracker_hook.py` — cambiato output JSON da `ensure_ascii=False` a `ensure_ascii=True` (evita `UnicodeEncodeError` su stdout `cp1252` Windows con emoji), lettura `stdin` esplicita in UTF-8 (`sys.stdin.buffer`), gestione prompt dopo `/compact` e protezione `try/except` in `main()`.
- **Verifica**: suite `test_engineering_toolkit.py` aggiornata per verificare schema piatto di `hooks.json` ed esecuzione `cmd /c` con ambiente Windows pulito (senza `PYTHONUTF8`/`PYTHONIOENCODING`) + caratteri accentati italiani — tutti i test superati (`exit code 0`), `check_portability.py` 0 errori/0 warning, `preflight_scan.py` `PASS`.

### 2026-12-18 09:03 — Unificazione in `engineering-toolkit` + nuove skill e hook semplificato
- **Sintesi**: creato il plugin unificato `engineering-toolkit` con 4 skill (`handoff-tracker`, `cross-platform-guard`, `tech-deck-builder`, `preflight-check`), 4 script Python cross-platform e hook di sessione semplificato a 2 numeri con avviso `/compact` >100k; rimosso il vecchio plugin duplicato `handoff-tracker`.
- **File modificati**:
  - `plugin.json`, `config.json`, `hooks.json`, `rules/AGENTS.md`, `README.md` — creati
  - `skills/handoff-tracker/SKILL.md`, `skills/cross-platform-guard/SKILL.md`, `skills/tech-deck-builder/SKILL.md`, `skills/preflight-check/SKILL.md` — creati
  - `scripts/session_tracker_hook.py`, `scripts/check_portability.py`, `scripts/preflight_scan.py`, `scripts/build_deck.py` — creati
  - `../handoff-tracker/` — rimosso per evitare collisioni di skill/hook
- **Verifica**: suite `test_engineering_toolkit.py` eseguita e superata al 100% (validazione `plugin.json`/`config.json`/`hooks.json`, hook `PreInvocation`/`PostInvocation` via `cmd /c`, formato compatto 2 numeri con `agy` + avviso `/compact` >100k, guardia `blockAboveCompactThreshold`, `check_portability.py` AST + `--fix-crlf`, `preflight_scan.py` `PASS` su sé stesso e `BLOCK` su segreti, `build_deck.py` HTML + Marp su tutti gli 8 layout).

### 2026-12-17 12:36 — Installazione `agy` CLI e rilevamento automatico percorso standard
- **Sintesi**: installata la Antigravity CLI (`agy.exe` v1.5.32 in `%LOCALAPPDATA%\agy\bin\`, checksum SHA-512 verificato, aggiunta al `PATH` utente) e verificata lettura live di `agy usage --json`.
- **Verifica**: test live superato con estrazione bucket settimanali reali (`Gemini Models` e `Claude and GPT models`).

### 2026-12-17 12:14 — Aggiunta soglia `/compact` (100k token) e stima iniziale del tempo
- **Sintesi**: aggiunti stima indicativa del tempo (`PreInvocation`, zero token), durata reale, avviso `/compact` oltre 100.000 token e guardia facoltativa `blockAboveCompactThreshold`.
- **Verifica**: test automatizzati via `cmd /c` superati con exit code `0`.
