# TraceWise — Multi-Agent Research QA

**TraceWise** is a deployable capstone demonstrating a transparent research-to-report workflow with:
- per-agent and global token budgets
- source memory with canonical URL deduplication
- citation ID validation
- lexical quote-overlap support checks
- evaluation threshold / publish gate
- downloadable JSON execution traces

## Demo honesty
This version is a deterministic, local simulation. It does **not** call a live LLM or search the web. The purpose is to demonstrate orchestration, state management, traceability and quality gates without requiring paid API keys. A future extension can replace the deterministic planner/researcher/writer steps with real model adapters.

## Run locally

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit (usually http://localhost:8501).

## Run tests

```bash
pytest -q
```

## Deploy free with Streamlit Community Cloud

1. Create a public GitHub repository named `tracewise-capstone`.
2. Upload all files in this project (keep `app.py`, `core.py`, `requirements.txt` at the repository root).
3. Open https://share.streamlit.io/ and sign in with GitHub.
4. Choose **Create app**, select your repository and branch (`main`).
5. Set the main file path to `app.py`, then deploy.
6. When the app is live, copy its public URL.

## Submit for review

- **Project title:** TraceWise — Multi-Agent Research QA
- **Public GitHub repo:** `https://github.com/<your-github-username>/tracewise-capstone`
- **Live demo:** `<your-streamlit-app-url>`
- **What it does:** Demonstrates a multi-agent research-to-report workflow with independent agent budgets, deduplicated source memory, citation and evidence checks, execution traces, and a quality evaluation gate.
- **Name to show:** Vishwanath PH (edit this if you prefer another display name)

## Suggested next upgrades
1. Add a real LLM provider behind a provider-independent adapter.
2. Add web search with URL and quote capture.
3. Add retry / revision loops for unsupported sentences.
4. Persist traces and runs in SQLite or PostgreSQL.
5. Add CI using GitHub Actions to run pytest on every push.
