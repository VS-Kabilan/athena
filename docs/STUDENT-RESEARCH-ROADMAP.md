# ATHENA Student Research Roadmap

**Goal.** Make ATHENA a top-class student research site that runs on a student's own computer, uses
their own API key, stays low-cost, finds the right sources, and returns a cited summary they can trust.
The bar is the research loop used by Perplexity, ChatGPT Deep Research, Gemini, and Claude: search,
read, cite, and check — not a longer chat answer.

**How to use this list.** Check a box only when the gate for that step is green. Do not start a later
milestone while an earlier gate is red.

**Standing gate**
```
cd services/api && .venv/Scripts/python -m pytest -q
cd apps/web && npx tsc --noEmit && npx vitest run
```

---

## What top research products actually do

| Product habit | Why it matters for students | ATHENA today |
|---|---|---|
| Hybrid search + rerank, then cite spans | Finds the right page, not a blog summary of the page | Web search + specialist APIs + trust tiers |
| Authoritative sources first | Students need papers, docs, and encyclopedias | arXiv, GitHub, now Wikipedia + OpenAlex |
| Numbered citations the student can open | Homework and lab reports need checkable sources | Cited report + source list + trust panel |
| Cheap / free model path | Students cannot burn paid frontier tokens | BYOK Gemini / Groq / OpenRouter + Student mode |
| Runs locally with the student's key | No shared classroom bill, keys stay on the machine | Local Next.js + FastAPI + encrypted vault |

The remaining gap versus those products is not "more chat." It is **finding the right source for the
subject**, **keeping cost inside a free key**, and **handing back a cited summary without breaking the run**.

---

## Milestone S0 — Already shipped (provider + local run)

- [x] OpenRouter as a first-class BYOK provider
- [x] Chat-model filtering so listing does not pick Whisper / TTS / embed ids
- [x] Start blocked with a clear error when the selected provider has no saved key
- [x] History can reopen a finished run
- [x] Key vault returns JSON 503 when Postgres is down, instead of a blank 500
- [x] MCP pinned below 2.x so the research agent still starts
- [x] Docker Ollama host points at the compose service, not container localhost

---

## Milestone S1 — Find the right source for the subject  ← this change

Student questions are not only CS papers. A useful local research site must cover at least three
subject families with free finders that need no extra key:

1. **Computer science / AI** — arXiv abstracts + GitHub READMEs (already shipped)
2. **Biology / medicine / general science** — OpenAlex works across fields (DOI when present)
3. **History / general knowledge** — Wikipedia intro extracts

- [x] **S1.1** Add `wikipedia_search` (MediaWiki search + intro extract, fail-soft)
- [x] **S1.2** Add `openalex_search` (works search, reconstruct abstract, prefer DOI URL)
- [x] **S1.3** Seed Wikipedia + OpenAlex in `_seed_specialists` beside arXiv + GitHub; isolate failures
- [x] **S1.4** Score `openalex.org` as Tier A so scholarly hits can validate
- [x] **S1.5** Unit tests for parse, fail-soft, and Wikipedia surviving a GitHub error
- [x] **S1.6** Live three-subject smoke: RAG, mRNA vaccines, Industrial Revolution
  _Wikipedia + OpenAlex + arXiv returned on-topic hits after query normalization. OpenAlex anonymous
  search can 429 under load; the finder retries with backoff and keeps article/review/preprint types._

**Gate:** specialist tests green; pipeline tests stay offline because Wikipedia/OpenAlex are stubbed.

---

## Milestone S2 — Low-cost student mode on the student's computer  ← this change

- [x] **S2.1** `student` flag on `POST /api/research`: cap rounds at 2, skip the second-model verifier
- [x] **S2.2** UI Student mode on by default; sample questions for the three subjects
- [x] **S2.3** First-run setup card when no model key is saved
- [x] **S2.4** API Keys page: free-key steps (Gemini / Groq / OpenRouter), DuckDuckGo search, local vault
- [ ] **S2.5** Live run with a real student key on this machine (blocked here until Postgres + a key)

**Recommended free path**
- Model: Gemini Flash / Flash-Lite, or a Groq open model, or an OpenRouter `:free` id
- Search: DuckDuckGo (no key). Tavily / Serper stay optional
- Depth: Student mode, 2 rounds
- Sources: web + arXiv + GitHub + Wikipedia + OpenAlex

---

## Milestone S3 — Correct content, not just a live link

These are the next quality levers after S1–S2. They match the earlier research-quality plan.

- [ ] **S3.1** Reference-free re-check of the top claims against a fresh search
- [ ] **S3.2** Stronger PDF / table extraction so paper numbers survive
- [ ] **S3.3** Citation-accuracy eval on a small student set (the three subjects above)
- [ ] **S3.4** Show the student which sentence came from which source, with dead links unclickable (partially shipped)

**Gate:** honest aggregate risk stays the metric; do not tune weights to hit a number.

---

## Milestone S4 — Top-class product polish

- [ ] **S4.1** Editable plan before the run spends tokens
- [ ] **S4.2** Durable runner so a long student job can resume after a laptop sleep
- [ ] **S4.3** Optional local Ollama path with no cloud key
- [ ] **S4.4** Classroom notes: rate limits, what Student mode skips, how to read the trust panel

---

## Out of scope for a student laptop

ATHENA will not copy Perplexity's 200-billion-URL private index or a paid deep-research cluster.
The student product wins by **running locally, using a free or cheap key, hitting free authoritative
APIs, and checking citations**.

---

## Progress

| Milestone | Status |
|---|---|
| S0 — Providers and local run | Done |
| S1 — Subject-aware free finders | Code + unit tests in this change; live smoke pending network |
| S2 — Student mode and setup | Code + UI in this change; live keyed run pending DB + key |
| S3 — Citation correctness | Next |
| S4 — Product polish | Later |
