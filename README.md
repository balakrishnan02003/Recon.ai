# Recon.ai

A GST assistant for accountants: ask a question in plain words, reconcile purchases against GSTR-2B, or search the GST Acts and Rules. Run it on your own computer or host it.

**Live demo:** https://recon-ai-wsas.onrender.com (sign in with Google). It runs on a free server, so the first visit can take about a minute. Use made-up data only.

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
- Optional AI summary of the passages found

## Run it on your computer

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

## Host it on Render

`render.yaml` sets up a free web service: in Render, choose **New > Blueprint** and select the repository. Set these under **Environment**, never in the code:

| Variable | Purpose |
|---|---|
| `GROQ_API_KEY` | Language model, from [console.groq.com](https://console.groq.com) |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Google sign-in. In Google Cloud, add `https://<your-app>.onrender.com/auth/callback` as a redirect URI |
| `APP_PASSWORD` | Optional shared password, used only without Google sign-in |
| `DAILY_LIMIT` | Questions and summaries per signed-in user per day (default 50) |

Without Google sign-in or a password, anyone with the link can use the site.

## Try it

- Chat: `Rahul bought a car for 50L, 8 seater`
- Reconciliation: upload the made-up files in `samples/`
- Law: `When is input tax credit on motor vehicles blocked?`

## How it works

Rates, calculations and reconciliation are done in code, so the same input gives the same result. A language model reads questions and summarises legal text: Mistral through Ollama on your computer, and `gpt-oss-20b` through Groq on the hosted demo. If it cannot be reached, car questions are read by keywords.

The hosted version searches the law by keywords only, because the free server cannot hold the embedding model.

## Privacy

- Uploaded files are used for that reconciliation only and are not saved. On your computer they stay there; on the demo they are sent to the server.
- On the demo, questions are sent to Groq.
- Web lookups send the item name to an external search service.
- Google sign-in reads your email address only. See `/privacy` on the site.

## Limitations

- Built-in car rates cover new cars bought from 22 September 2025, and were checked against secondary sources
- Used cars are not covered
- Reconciliation covers B2B invoices only, not credit or debit notes, imports or amendments
- Reconciliation has been tested with made-up data only
- The law text is as of April 2026
- On the demo, chats and confirmed web rates are lost when the server restarts
- The free Groq tier has low limits, shared by all users

## Tests

```powershell
python -m unittest tests.test_gst tests.test_recon tests.test_auth tests.test_llm
```

## Project layout

| Folder | Contents |
|---|---|
| `gst/` | Rules, chat, reconciliation and law search |
| `web/`, `api/` | Browser interface and server |
| `samples/` | Made-up files to try reconciliation |
| `agents/`, `rag/`, `pipeline/` | Earlier prototype, not used by the app |
