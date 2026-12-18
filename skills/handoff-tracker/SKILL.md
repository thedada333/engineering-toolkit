---
name: handoff-tracker
description: >-
  Use this skill to update HANDOFF.md at the end of every response that modifies
  files or project state, when the user asks to create/refresh/summarize a handoff
  document, before compacting long conversations (>100k context tokens), or when
  configuring session tracking, time estimate, and /compact threshold settings.
---

# Handoff Tracker

Procedura standard per mantenere aggiornato `HANDOFF.md` al termine di ogni risposta con modifiche e per configurare gli hook del plugin (`PreInvocation` e `PostInvocation`).

## 1. Quando aggiornare `HANDOFF.md`

- **Sempre** prima di chiudere una risposta in cui sono stati creati, modificati o eliminati file (codice, configurazioni, documenti, script) o prese decisioni progettuali rilevanti.
- **Prima di `/compact`** quando il contesto supera 100.000 token e ci sono modifiche/decisioni non ancora registrate.
- **Su richiesta esplicita** dell'utente (es. "aggiorna l'handoff", "prepara un handoff").
- **Salta l'aggiornamento** nei turni puramente informativi/Q&A senza modifiche a file o configurazioni.

## 2. Posizione del file

1. Se è attivo un workspace, aggiorna `<workspace_root>/HANDOFF.md` (o `handoffFilename` in `../../config.json`).
2. Se non è attivo un workspace ma hai modificato file dentro una specifica cartella di progetto, aggiorna `<project_root>/HANDOFF.md`.
3. Non creare `HANDOFF.md` orfani se non ci sono file modificati né workspace aperto.

## 3. Procedura di aggiornamento

1. Leggi `HANDOFF.md` se esiste già per preservare cronologia e decisioni aperte.
2. Aggiorna:
   - **Ultimo aggiornamento** (`YYYY-MM-DD HH:MM`, ora locale).
   - **Stato attuale** (2–4 righe sintetiche).
   - **Prossimi passi** (spunta/rimuovi i task completati, aggiungi eventuali follow-up).
   - **Decisioni chiave** (solo scelte durevoli).
   - **Registro modifiche**: nuova voce **in cima** (ordine cronologico inverso), massimo ultime 15 voci.
3. Non duplicare nel testo la stima del tempo o le metriche di quota/contesto: le gestiscono automaticamente gli hook.

## 4. Template `HANDOFF.md`

```markdown
# Project Handoff

> **Ultimo aggiornamento:** YYYY-MM-DD HH:MM

## Stato attuale
Breve riassunto dello stato corrente del progetto e dell'ultimo traguardo raggiunto.

## Prossimi passi
- [ ] Prossimo task prioritario
- [ ] Eventuale verifica o follow-up

## Decisioni chiave
- **Decisione**: motivazione sintetica.

## Registro modifiche

### YYYY-MM-DD HH:MM — Titolo breve della richiesta
- **Sintesi**: cosa è stato fatto e perché.
- **File modificati**:
  - `path/relativo/file1` — descrizione breve della modifica
- **Verifica**: test/controlli eseguiti ed esito (o `Non eseguita`).
```

## 5. Configurazione (`../../config.json`)

- `agyPath`: percorso esplicito di `agy` (lascia `""` per rilevamento automatico).
- `handoffFilename`: nome file handoff (default `"HANDOFF.md"`).
- `weeklyBudgetTokens`: budget settimanale opzionale in token usato solo in fallback se `agy` non è disponibile (default `0`).
- `rollingWindowDays`: finestra giorni per fallback locale (default `7`).
- `compactThresholdTokens`: soglia di avviso `/compact` (default `100000`).
- `blockAboveCompactThreshold`: se `true`, `PreInvocation` blocca il turno finché il contesto resta oltre la soglia (default `false`).
- `showTimeEstimate`: abilita/disabilita la stima iniziale `⏱️ Tempo stimato` (default `true`).
