---
name: pr-review
description: >-
  Use this skill to perform a structured PR review or local git diff audit before
  committing, merging, or opening a pull request: checks logic bugs, edge cases,
  regressions, security issues, maintainability, and missing tests.
---

# PR Review & Diff Audit

Revisione critica e strutturata delle modifiche (`git diff` locale o branch/PR) prima del commit o del merge. Complementare a `preflight-check` (che controlla l'igiene statica della repo).

## 1. Quando applicarla

- Prima di fare `git commit`, aprire una Pull Request o fare merge di un branch.
- Quando l'utente chiede "fai una code review", "controlla il diff", "audit delle modifiche" o "rivedi questa PR".

## 2. Procedura in 4 passi

### Passo 1 — Ispeziona il perimetro delle modifiche
Raccogli il diff reale (non affidarti alla memoria):
- Modifiche locali non committate: `git status --short` e `git diff` (più `git diff --cached` per lo staged).
- Confronto di un branch/PR rispetto al base branch: `git diff --stat <base>...HEAD` e `git diff <base>...HEAD`.
- Per i file critici modificati, leggi abbastanza contesto attorno agli hunk per capire gli invarianti della funzione/modulo.

### Passo 2 — Audit mirato su 5 assi
Valuta ogni cambiamento su:
1. **Correttezza & edge case:** input null/vuoti, off-by-one, errori di tipo, gestione errori incompleta, concorrenza/race condition, encoding o timezone.
2. **Regressioni & compatibilità:** contratti API/CLI cambiati, default modificati, side effect su chiamanti esistenti, portabilità OS (Windows/Linux/macOS).
3. **Sicurezza & dati:** injection (SQL/shell/path traversal), permessi mancanti, validazione input, esposizione involontaria di segreti o PII nei log.
4. **Chiarezza & manutenibilità:** codice morto, duplicazione inutile, complessità evitabile, nomi fuorvianti, commenti obsoleti.
5. **Copertura test:** i nuovi rami/bug fix sono coperti da almeno un test o verifica riproducibile?

### Passo 3 — Classifica per gravità (evita rumore)
Riporta **solo osservazioni concrete e azionabili**, ordinate per severità:
- **`[BLOCKER]`** — Bug certo, regressione grave o vulnerabilità di sicurezza: da risolvere prima del merge/commit.
- **`[MAJOR]`** — Edge case realistico, gestione errori fragile, test critico mancante o problema di performance/portabilità.
- **`[MINOR]`** — Miglioramento di leggibilità, semplificazione o pulizia opzionale.

Per ogni finding indica sempre: **file e riga/simbolo**, **perché è un problema**, e **fix concreto proposto**.

### Passo 4 — Verdetto finale compatto
Chiudi con:
- **Verdetto:** `APPROVE` (pronto), `APPROVE WITH NITS` (solo minor) oppure `REQUEST CHANGES` (presenti blocker/major).
- **Sintesi** in 1–2 righe dei rischi principali e, se richiesto, proponi di applicare subito i fix `[BLOCKER]`/`[MAJOR]`.
