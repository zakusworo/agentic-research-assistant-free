---
title: Multi-Agent Research Free
emoji: 🔎
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# 🔎 Multi-Agent Research Assistant — Free Stack

An automated web research assistant powered by a team of AI agents. **No paid API required** — every LLM provider used here has a free tier that's already enough for daily use.

This project is a replication and extension of [How to Build a Multi-Agent Research Assistant in Python](https://machinelearningmastery.com/how-to-build-a-multi-agent-research-assistant-in-python/), with added **Digester**, **Visualizer (Mermaid diagrams)**, a language switcher, and PDF export.

| Layer | Original tutorial (paid) | This repo (free) |
|---|---|---|
| LLM | OpenAI GPT-5.4-mini | Groq Llama 3.3 70B · Gemini 2.5 Flash · OpenRouter `:free` |
| Agent orchestration | OpenAI Agents SDK | Custom async loop (semaphore + retry) on the `openai` SDK |
| Search & scrape | Olostep Web API | DuckDuckGo + Trafilatura + Jina Reader |
| Visualization | – | Mermaid (flowchart / mindmap / timeline / pie) via mermaid.ink |
| Web UI | Reflex | Streamlit (dark theme) |
| PDF export | (library) | ReportLab |
| Hosting | – | HuggingFace Spaces / Docker / Render / Fly.io (all free) |

---

## ✨ Features

- **🤖 Five sequential agents + one parallel** — Planner → Analyst → Digester → Judge → (Writer ‖ Visualizer). Writer and Visualizer run at the same time, not back-to-back.
- **🔁 Judge iterations** — Judge decides if the findings are good enough; if not, it fires follow-up sub-queries. Configurable 0–3 iterations from the sidebar.
- **🌐 Three free LLM providers, one click switch** — Groq / Gemini / OpenRouter, swappable from the sidebar without a restart. A `✓` marker flags models that have been tested reliable inside this pipeline.
- **🦆 No-account search** — DuckDuckGo (no API key) + Trafilatura for scraping; Jina Reader as a fallback for JS-heavy pages.
- **📊 Automatic diagrams** — the Visualizer agent generates 1-3 relevant Mermaid diagrams from the findings. Rendered via **mermaid.ink** (server-side) so even slightly malformed LLM output still shows a visible error inside the diagram, never an empty box.
- **🇮🇩 / 🇬🇧 Bilingual** — output in Indonesian / English / auto-detect (matches the language of the question).
- **📄 PDF export** — report with `[n]` citations is downloadable in one click.
- **🆓 Zero paid API** — fits inside the free tier of every component.
- **🛡️ Rate-limit aware** — exponential backoff + parsing of `try again in Xs` hints from provider error messages.
- **🐛 Mermaid sanitizer** — auto-fixes common LLM syntax mistakes (stray `+/-/*` bullets in mindmaps, unquoted `&` in labels, tab indentation).

---

## 🚀 Quickstart — 5 minutes

### 1) Clone & install

```bash
git clone https://github.com/zakusworo/agentic-research-assistant-free.git
cd agentic-research-assistant-free

python -m venv .venv
# Linux / macOS / WSL:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### 2) Grab a free API key (pick one, no credit card needed)

| Provider | Sign up at | Free quota | Notes |
|---|---|---|---|
| **Groq** ⭐ | <https://console.groq.com/keys> | ~14,400 req/day | Llama 3.3 70B, blazing fast inference — **default recommendation** |
| **Google Gemini** | <https://aistudio.google.com/apikey> | ~1,500 req/day | 1M token context window, strongest instruction-following |
| **OpenRouter** | <https://openrouter.ai/keys> | Varies per model | One key for many providers, many `:free` model IDs |

### 3) Configure `.env`

```bash
cp .env.example .env
# Open .env in an editor and fill in the key for the provider you chose.
# Minimal example (Groq):
#   LLM_PROVIDER=groq
#   GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxx
```

You can also skip this step and paste the key directly into the Streamlit sidebar when the app is running.

### 4) Run

```bash
streamlit run app.py
```

Open <http://localhost:8501> in your browser.

---

## 📖 Step-by-step usage

### A. Initial configuration (left sidebar)

1. **LLM Provider** — pick `groq` / `gemini` / `openrouter`.
2. **API key** — paste it (if not already in `.env`). The key is kept in session memory only, never written to disk.
3. **Popular model** — the dropdown shows commonly used models. Items with a **`✓`** marker have been tested reliable inside this pipeline.
4. **Custom model ID** _(optional)_ — if you want a model not in the dropdown (e.g. `qwen/qwen3-235b-a22b:free`), type it here. It overrides the dropdown.
5. **Output language** — `Auto-detect` follows the question's language; `Bahasa Indonesia` / `English` forces it.
6. **Judge iterations** — `0` = single pass with no follow-up; `1-3` = Judge is allowed to trigger extra search rounds if findings are too thin.
7. **Results per sub-query** — how many links are scraped per sub-query (default 4; bump it up for broader topics).
8. **LLM concurrency** — keep ≤ 2 on free tiers to avoid hitting 429.

### B. Run the research

1. Type your question in the main box. Good examples:
   - "What is the impact of illegal tin mining in Bangka Belitung on the local economy and coastal environment?"
   - "How does generative AI affect software engineering productivity in 2025?"
2. Click **🚀 Run Research**.
3. The **📡 Agent Progress** panel streams live logs from each agent (Planner → Analyst → Judge → Digester → Writer & Visualizer). Wait for the `✓ done` status.

### C. Read the output

When the pipeline finishes you'll see **4 tabs + 4 metrics**:

| Metric | Meaning |
|---|---|
| **Sources** | Number of web pages successfully scraped and cited |
| **Words** | Final report length |
| **Duration** | End-to-end pipeline time, in seconds |
| **Diagrams** | Number of Mermaid diagrams produced |

| Tab | Content |
|---|---|
| **📄 Report** | Full Markdown (Introduction → Discussion → Conclusion + Sources list). The **📥 Download PDF** button sits underneath. |
| **📊 Visualization** | 1-3 Mermaid diagrams (mindmap / flowchart / timeline / pie) plus a "↗ Edit in mermaid.live" link for manual tweaks. |
| **🔗 Sources** | List of `[n]` → URL for every cited source, click to open. |
| **🧪 Findings** | Sub-queries that ran + the raw summary per sub-query (debug-friendly). |

### D. Iteration & refinement

- **Output feels too shallow** → bump **Judge iterations** to 2-3 and **Results per sub-query** to 6-8.
- **Hitting rate limits (429)** → drop **LLM concurrency** to 1, or switch providers.
- **Output language is mixed** → set **Output language** to `Bahasa Indonesia` / `English` explicitly.
- **Diagram looks empty** → should not happen anymore after the sanitizer + mermaid.ink fix. If it still does, click **"↗ Edit in mermaid.live"** to inspect the raw source and parser error.

---

## 🔑 Free API key directory (short version)

| Provider | URL | Quick note |
|---|---|---|
| **Groq** | <https://console.groq.com/keys> | Llama 3.3 70B · GPT-OSS · super fast |
| **Google Gemini** | <https://aistudio.google.com/apikey> | 1M token context |
| **OpenRouter** | <https://openrouter.ai/keys> | Many `:free` model IDs |

None of them require a credit card.

---

## 🌐 Deploy to HuggingFace Spaces (free, ~3 minutes)

1. Push this repo to your GitHub account.
2. Open <https://huggingface.co/new-space> → pick **Docker** as the SDK → connect to your GitHub repo.
3. Under **Settings → Variables and secrets**, add:
   - `GROQ_API_KEY` = (key from console.groq.com)
   - Optional: `LLM_PROVIDER=groq` (default)
4. The Space will build automatically (the Dockerfile already exposes port 7860).
5. Done — your Space is live at `https://huggingface.co/spaces/<user>/<space-name>`.

> Free Space resources (CPU Basic) are enough here because all inference happens on the LLM provider's side (Groq/Gemini), not on the Space itself.

---

## 🐳 Deploy via Docker (self-host / Render / Fly.io / Railway)

```bash
docker build -t magent-research .
docker run -p 7860:7860 \
    -e GROQ_API_KEY=$GROQ_API_KEY \
    -e LLM_PROVIDER=groq \
    magent-research
```

Open <http://localhost:7860>.

---

## 🧠 Architecture

```
                       question (user)
                              │
                              ▼
                    ┌──────────────────┐
                    │     Planner      │  → 3-5 sub-queries
                    └────────┬─────────┘
                             │
                ┌────────────┴────────────┐
                ▼                         ▼   (parallel per sub-query)
         ┌────────────┐            ┌────────────┐
         │  Analyst   │ ─uses─►    │   Tools    │
         │            │            │ search +   │
         │            │            │ scrape     │
         └─────┬──────┘            └────────────┘
               │ findings + cited sources
               ▼
         ┌────────────┐
         │  Digester  │  → consolidated summary
         └─────┬──────┘
               ▼
         ┌────────────┐
         │   Judge    │  → enough? followup queries?
         └─────┬──────┘
               │ (loop, max N iterations)
               ▼
         ┌─────────────────────────────────┐
         │  Writer  ‖  Visualizer          │ (parallel)
         │  Markdown   Mermaid diagrams    │
         └─────────────────────────────────┘
               │
               ▼
         Streamlit UI  →  PDF  /  SVG diagrams
```

### Role of each agent

| Agent | Job | Output |
|---|---|---|
| **Planner** | Break the question into 3-5 independent sub-queries | List of queries |
| **Analyst** | Per sub-query: condense scraped pages into findings with citations | Markdown + source index |
| **Digester** | Consolidate findings into a tight summary | Single Markdown digest |
| **Judge** | Decide if findings are sufficient. If not, return follow-up queries | `{sufficient, followup_queries}` |
| **Writer** | Write the report section by section: Introduction / Discussion / Conclusion | Final Markdown |
| **Visualizer** | Produce 1-3 relevant Mermaid diagrams | JSON `{title, type, mermaid}` |

### Code layout

| File | What's inside |
|---|---|
| `src/llm.py` | OpenAI-compatible adapter for Groq / Gemini / OpenRouter |
| `src/tools.py` | `search_web`, `scrape_url`, `search_and_scrape` (DDG + Trafilatura + Jina) |
| `src/agents.py` | 5-agent pipeline + lenient JSON parsing + citation numbering + fallback diagram |
| `src/pdf_export.py` | Simple Markdown → PDF (ReportLab) |
| `app.py` | Streamlit UI + sidebar provider switcher + Mermaid sanitizer + mermaid.ink rendering |

---

## ⚙️ Customization

- **Change default model**: set `GROQ_MODEL` / `GEMINI_MODEL` / `OPENROUTER_MODEL` in `.env`.
- **Add agents / tweak prompts**: edit `src/agents.py` (every prompt is stored in a `*_SYS` constant).
- **Add a different search engine**: implement a new adapter in `src/tools.py` (Tavily / Brave / SearXNG).
- **Self-host the LLM**: run Ollama (`ollama serve`), point `base_url` in `src/llm.py` at `http://localhost:11434/v1`.
- **Diagram colors**: edit the `_MERMAID_INIT_DIRECTIVE` constant in `app.py`.
- **Render diagrams offline (no mermaid.ink)**: install `mermaid-cli` locally and switch `render_mermaid` to a subprocess call. Trade-off: needs Node + Puppeteer.

---

## 🚧 Known limits & mitigations

| Risk | Mitigation |
|---|---|
| DuckDuckGo IP throttle | Jina Reader fallback already handles scraping; for search itself, swap to Tavily |
| LLM provider rate limit | Switch provider from the sidebar (Groq ↔ Gemini ↔ OpenRouter) or lower concurrency |
| JS-heavy pages (SPA) | Jina Reader fallback covers most cases; for the worst offenders, plug in Playwright |
| LLM hallucination | The Judge agent + forced `[n]` citations reduce (not eliminate) the risk |
| mermaid.ink downtime | Click "↗ Edit in mermaid.live" to render the same source manually in the browser |
| Reasoning models returning empty | The pipeline already reads `reasoning_content` / `reasoning` / `thinking` fields, but prefer models flagged `✓` |

---

## 🐛 Troubleshooting

| Symptom | Fix |
|---|---|
| **`429 Too Many Requests`** | Lower **LLM concurrency** to 1, or switch providers |
| **Diagram tab is empty** | Restart Streamlit (cache stale) — this bug is already fixed in the latest version via the sanitizer + mermaid.ink |
| **`ModuleNotFoundError`** | Make sure `.venv` is activated before `streamlit run` |
| **Sources 0 / Words 0** | Check the API key in the sidebar is valid; also check the `streamlit run` console for scrape errors |
| **PDF fails to generate** | Usually exotic characters in the report. Re-run with a different model. |
| **Port 8501 in use** | `lsof -i :8501` then `kill <PID>`, or `streamlit run app.py --server.port=8502` |

---

## 📄 License

MIT. See also `ANALISIS.md` for detailed notes on which components from the original tutorial were swapped out.
