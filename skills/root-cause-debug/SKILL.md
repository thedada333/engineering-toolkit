---
name: root-cause-debug
description: >-
  Use this skill to diagnose and fix non-trivial bugs, intermittent failures,
  regressions, or environment/configuration issues using a disciplined
  root-cause workflow: reproduce, form falsifiable hypotheses, isolate the true
  cause, apply a minimal fix, and add a regression check.
---

# Root-Cause Debug

Procedura disciplinata per individuare e risolvere bug complessi, regressioni o errori di ambiente **senza applicare patch a tentoni**.

## 1. Quando applicarla

- Errori non ovvi, fallimenti intermittenti, regressioni dopo un aggiornamento o comportamenti diversi tra macchine/OS.
- Quando l'utente chiede "trova la causa", "debugga questo errore", "perché non funziona?" o quando un primo tentativo rapido non ha risolto il problema.

## 2. Regola d'oro

**Non modificare il codice finché la causa radice non è dimostrata da un'evidenza concreta** (log, stack trace, test minimo o verifica di versione/stato). Evita workaround che mascherano il sintomo (es. `try/except: pass` generici, sleep arbitrari, retry ciechi).

## 3. Procedura in 5 passi

### Passo 1 — Riproduzione e raccolta evidenze
Raccogli i fatti esatti prima di fare supposizioni:
- Comando, input o sequenza di azioni che provoca l'errore.
- Messaggio di errore completo, exit code e stack trace.
- Contesto rilevante: OS, versioni di runtime/CLI/dipendenze, configurazioni attive e modifiche recenti (`git log -n 5`, `git diff`).
- Riduci il problema al **caso minimo riproducibile** (un comando o test che fallisce in modo affidabile).

### Passo 2 — Ipotesi esplicite e falsificabili
Formula **1–3 ipotesi** ordinate per probabilità. Per ciascuna definisci:
- Cosa dovrebbe essere vero se l'ipotesi è corretta.
- Quale singola verifica mirata la conferma o la smentisce in pochi secondi.

### Passo 3 — Isolamento della causa radice
Esegui le verifiche una alla volta (dalla più probabile/economica):
- Distingui sempre il **sintomo** (dove fallisce) dalla **causa radice** (perché si crea quello stato errato).
- Se l'errore è introdotto da modifiche recenti, usa ricerca binaria (`git bisect` o confronto mirato tra stato funzionante e rotto).
- Se una verifica smentisce l'ipotesi, aggiornala esplicitamente invece di forzarla.

### Passo 4 — Fix minimo e mirato
Una volta confermata la causa radice:
- Applica la modifica più piccola e pulita che elimina la causa alla radice.
- Controlla se lo stesso pattern errato esiste in punti adiacenti del progetto.
- Non introdurre refactor non richiesti nello stesso fix.

### Passo 5 — Verifica e prevenzione regressioni
- Riesegui la riproduzione del Passo 1 e verifica che ora passi.
- Esegui la suite di test/lint esistente per escludere regressioni.
- Dove sensato, aggiungi un test di regressione (o un check di diagnostica) che avrebbe catturato il bug.
- Rimuovi eventuali log temporanei di debug prima di chiudere.

## 4. Formato del riepilogo finale

Chiudi sempre con un riepilogo compatto in 4 punti:
1. **Causa radice:** spiegazione chiara e verificata (non il solo sintomo).
2. **Evidenza:** cosa l'ha dimostrata.
3. **Fix applicato:** file e modifica essenziale.
4. **Verifica:** comando/test eseguito ed esito reale.
