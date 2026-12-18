---
name: tech-deck-builder
description: >-
  Use this skill to design and build clean, executive-ready engineering
  presentations (HTML/PDF slide decks, Marp Markdown, and native PowerPoint .pptx)
  from technical projects, reports, notes, benchmark data, or HANDOFF.md.
---

# Tech Deck Builder

Procedura e generatore portabile per creare presentazioni tecniche pulite, leggibili e coerenti con lo stile configurato in `../../config.json` (sezione `"deck"`).

## 1. Principi di design obbligatori

1. **Una tesi per slide:** il titolo deve esprimere il messaggio chiave (es. *"Il caching riduce la latenza del 68%"*), non un'etichetta generica (*"Risultati"*).
2. **Zero muri di testo:** massimo **3–5 punti** brevi per slide (10–15 parole per punto). Metti i dettagli tecnici nei `notes` del relatore, non sulla slide.
3. **Varietà visiva:** alterna i layout (`title`, `bullets`, `two_column`, `metrics`, `code`, `diagram`, `table`, `closing`) invece di ripetere sempre elenchi puntati.
4. **Dati e architettura prima delle parole:** preferisci card metriche (`metrics`), confronti a 2 colonne (`two_column`) e diagrammi (`diagram` con Mermaid o SVG) rispetto a paragrafi descrittivi.
5. **Tracciabilità:** quando parti da un progetto o da `HANDOFF.md`, usa numeri, nomi file e decisioni reali verificati dal codice.

## 2. Flusso di lavoro

1. **Raccolta contenuto:** leggi i file chiave del progetto (`README.md`, `HANDOFF.md`, report, CSV/log o note utente).
2. **Scaletta JSON:** crea un file `deck_spec.json` (nella cartella di output o in scratch) seguendo lo schema nella Sezione 3.
3. **Generazione automatica** con `../../scripts/build_deck.py`:
   - **HTML interattivo + stampa PDF** (zero dipendenze, navigazione `←`/`→`, `F` fullscreen, `Ctrl+P` → PDF pulito 16:9):
     `python "<plugin_root>/scripts/build_deck.py" deck_spec.json --output deck.html --format html`
   - **Marp Markdown** (versionabile su Git, esportabile con `marp-cli` o estensione VS Code):
     `python "<plugin_root>/scripts/build_deck.py" deck_spec.json --output deck.md --format marp`
   - **PowerPoint nativo `.pptx`** (richiede `python-pptx`; se manca, lo script avvisa chiaramente e puoi generare comunque `html` e `marp`):
     `python "<plugin_root>/scripts/build_deck.py" deck_spec.json --output deck.pptx --format pptx`
   - **Multi-formato in un colpo solo:** `--format all` genera `.html`, `.md` (Marp) e `.pptx` (se `python-pptx` è installato).
4. **Verifica visiva/strutturale:** controlla il riepilogo stampato dallo script (numero slide, eventuali slide troppo dense avvisate automaticamente) e segnala i file creati all'utente con link cliccabili.

## 3. Schema `deck_spec.json`

```json
{
  "title": "Titolo Presentazione",
  "subtitle": "Sottotitolo tecnico o contesto",
  "author": "Nome Ingegnere",
  "date": "2026-12-18",
  "footer": "Progetto X — Confidenziale",
  "slides": [
    {
      "layout": "title",
      "title": "Titolo principale",
      "subtitle": "Sottotitolo e contesto",
      "meta": "Nome · Data"
    },
    {
      "layout": "bullets",
      "kicker": "Contesto",
      "title": "Messaggio chiave della slide",
      "bullets": ["Punto 1 conciso", "Punto 2 con dato reale", "Punto 3"],
      "callout": "Sintesi o takeaway in 1 riga",
      "notes": "Note per il relatore"
    },
    {
      "layout": "two_column",
      "kicker": "Confronto",
      "title": "Prima vs Dopo l'intervento",
      "left": {"heading": "Stato attuale", "bullets": ["Limite A", "Limite B"]},
      "right": {"heading": "Soluzione proposta", "bullets": ["Beneficio A", "Beneficio B"]}
    },
    {
      "layout": "metrics",
      "kicker": "Impatto",
      "title": "Risultati misurati sul benchmark",
      "metrics": [
        {"value": "-68%", "label": "Latenza p95", "detail": "da 420ms a 135ms"},
        {"value": "99,9%", "label": "Affidabilità", "detail": "su 10k richieste"}
      ],
      "callout": "Zero regressioni funzionali"
    },
    {
      "layout": "code",
      "kicker": "Implementazione",
      "title": "Snippet chiave",
      "language": "python",
      "code": "def example():\n    return 42",
      "bullets": ["Nota tecnica 1", "Nota tecnica 2"]
    },
    {
      "layout": "table",
      "kicker": "Trade-off",
      "title": "Confronto alternative",
      "headers": ["Opzione", "Pro", "Contro"],
      "rows": [["A", "Veloce", "Meno flessibile"], ["B", "Scalabile", "Setup più lungo"]]
    },
    {
      "layout": "diagram",
      "kicker": "Architettura",
      "title": "Flusso end-to-end",
      "mermaid": "flowchart LR\n  A[Input] --> B[Core] --> C[Output]",
      "bullets": ["Componente chiave 1", "Componente chiave 2"]
    },
    {
      "layout": "closing",
      "title": "Prossimi passi & Q&A",
      "bullets": ["Step 1", "Step 2"],
      "meta": "Contatti / Link repo"
    }
  ]
}
```

## 4. Personalizzazione stile (`../../config.json`)

Modifica la sezione `"deck"` in `../../config.json` per cambiare una volta per tutte colori (`primaryColor`, `accentColor`, `backgroundColor`, `surfaceColor`, `textColor`), font (`fontHeading`, `fontBody`), autore (`author`) e piè di pagina (`footerText`).
