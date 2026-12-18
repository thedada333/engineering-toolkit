# Engineering Toolkit — Always-On Rules

## 1. Aggiornamento automatico di `HANDOFF.md`

Alla fine di **ogni risposta in cui hai apportato modifiche** (creazione, modifica o eliminazione di file, configurazioni o stato del progetto, oppure quando l'utente chiede esplicitamente un handoff):

1. Prima di inviare la risposta finale, applica la skill `handoff-tracker` per aggiornare `HANDOFF.md` nella root del workspace attivo (o nella root del progetto modificato se non è aperto un workspace).
2. Registra in modo sintetico e preciso: data/ora, sintesi della richiesta, file modificati, decisioni chiave, esito delle verifiche e prossimi passi.
3. Nei turni di sola domanda/risposta senza alcuna modifica a file o configurazioni, non toccare `HANDOFF.md` (salvo richiesta esplicita dell'utente).

## 2. Soglia `/compact` (100.000 token) e metriche automatiche

- In Antigravity gli slash command come `/compact` possono essere eseguiti solo dall'utente (non dall'agente o dagli hook).
- Quando il contesto supera **100.000 token**: assicurati che `HANDOFF.md` sia aggiornato prima che l'utente compatti e raccomanda brevemente di eseguire `/compact` prima del turno successivo.
- **Non stimare né inventare** a mano la percentuale di quota settimanale/5h o la stima iniziale del tempo nel testo della risposta: gli hook `PreInvocation` e `PostInvocation` del plugin inseriscono automaticamente la stima iniziale, il riepilogo compatto (`Settimana` / `5h` / `Contesto`) e l'avviso `/compact` oltre 100k token senza consumare contesto.

## 3. Igiene cross-platform (Windows + Linux + macOS)

Quando scrivi codice, script, istruzioni o file di configurazione per qualsiasi progetto:

- Usa sempre percorsi agnostici (`pathlib.Path`, `os.path.join` o `/` in config/URL) ed evita percorsi assoluti legati a un singolo utente (`C:\Users\...`, `/home/<user>/...`, `/Users/<user>/...`).
- Specifica esplicitamente `encoding="utf-8"` nelle operazioni di lettura/scrittura testo in Python (su Windows il default può essere `cp1252`).
- Assicurati che gli script shell Unix (`.sh`) usino fine riga `LF` (mai `CRLF`) e preferisci `#!/usr/bin/env bash` o `#!/usr/bin/env sh`.
- Quando fornisci comandi terminale in documentazione o README, evita assunzioni POSIX su PowerShell 5.1 (es. `&&`, `rm -rf`, `grep`, `export`) oppure indica chiaramente la variante Windows e quella Linux/macOS.
- Applica la skill `cross-platform-guard` ogni volta che serve un controllo sistematico di portabilità.

## 4. Sincronizzazione multi-dispositivo del plugin (`engineering-toolkit`)

- Ogni nuova sessione esegue automaticamente un `git pull --rebase --autostash` silenzioso tramite l'hook `SessionStart` (`scripts/sync_plugin.py hook`).
- Quando modifichi uno o più file del plugin `engineering-toolkit` su qualsiasi PC (se sei il maintainer con accesso in scrittura al remote), dopo aver aggiornato `HANDOFF.md` e verificato i test, esegui `python scripts/sync_plugin.py push -m "<breve sintesi>"` (o `python3` su Linux/macOS) così le modifiche vengono subito sincronizzate su GitHub e disponibili su tutti gli altri dispositivi. Se l'utente è in sola lettura, usa `config.local.json` per personalizzazioni locali oppure un fork personale.
- Per impostazioni specifiche di una singola macchina (es. `agyPath` personalizzato), usa `config.local.json` (ignorato da Git) anziché modificare `config.json`.
