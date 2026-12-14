# Recon.ai

A GST assistant for accountants. It runs on your computer: ask a question in plain words, reconcile purchases against GSTR-2B, or search the GST Acts and Rules.

> Recon.ai can make mistakes. Check every answer against current GST notifications before relying on it.

## Features

**GST desk (chat)**
- GST on a new car: rate, taxable value, tax amount and input tax credit position
- Asks for missing details instead of guessing
- Simple calculations, such as `18% GST on 2500`
- Looks up other items on the web, marked as not verified until you confirm the rate

**Reconciliation**
- Matches a purchase register (CSV or Excel) against GSTR-2B (JSON, Excel or CSV)
- Flags amount and date mismatches, missing invoices, duplicates and unavailable credit
- Exports the result as CSV

**Search the law**
- Finds the relevant sections and rules, with page links
- Optional summary by a local AI model

## Setup

You need Python 3.11 and [Ollama](https://ollama.com).

```powershell
ollama pull mistral
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:8000. For a terminal chat instead, run `python main.py`.

### Law search documents

The law PDF is not included in this repository. Download the [ICAI GST bare law (April 2026)](https://d23z1tp9il9etb.cloudfront.net/download/pdf26/GST%20Act(s)%20and%20Rule(s)-Bare%20Law.pdf), put it in `knowledge_base/law/` and restart the app. The first search builds an index and takes a few minutes.

## Try it

- Chat: `Rahul bought a car for 50L, 8 seater`
- Reconciliation: upload the made-up files in `samples/`
- Law: `When is input tax credit on motor vehicles blocked?`

## How it works

Rates, calculations and reconciliation are done in code, so the same input gives the same result. The AI model (Mistral) reads questions and summarises legal text.

## Privacy

Uploaded files are processed on your computer and are not saved. Web lookups send a search for the item name to an external search service.

## Limitations

- Built-in car rates cover new cars bought from 22 September 2025, and were checked against secondary sources
- Used cars are not covered
- Reconciliation covers B2B invoices only, not credit or debit notes, imports or amendments
- Reconciliation has been tested with made-up data only
- The law text is as of April 2026
- No login; intended for a single user on their own computer

## Tests

```powershell
python -m unittest tests.test_gst tests.test_recon
```

## Project layout

| Folder | Contents |
|---|---|
| `gst/` | Rules, chat, reconciliation and law search |
| `web/`, `api/` | Browser interface and server |
| `samples/` | Made-up files to try reconciliation |
| `agents/`, `rag/`, `pipeline/` | Earlier prototype, not used by the app |
