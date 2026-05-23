# Analisis Substitusi Gratis — Multi-Agent Research Assistant

Referensi: [How to Build a Multi-Agent Research Assistant in Python — Machine Learning Mastery](https://machinelearningmastery.com/how-to-build-a-multi-agent-research-assistant-in-python/)

Tanggal analisis: 2026-05-23

---

## 1. Ringkasan Arsitektur Tutorial Asli

Tutorial membangun "research assistant" multi-agen dengan tiga lapis komponen:

| Lapis | Komponen di Tutorial | Status | Sifat |
|---|---|---|---|
| LLM / model | OpenAI **GPT-5.4-mini** via OpenAI API | **Berbayar** (pay-per-token) | Cloud, closed-source |
| Framework orkestrasi agen | **OpenAI Agents SDK** (`openai-agents`) | Open source, **tapi default-nya butuh OpenAI API key** | Library Python |
| Tooling web (search + scrape) | **Olostep Web API** (Answer / Search / Search-with-Scrape / Scrape) | **Berbayar** (free tier hanya 500 request, butuh akun) | Cloud, closed-source |
| Web UI | **Reflex** (Python full-stack framework) | **Open source / gratis** | Tinggal pakai |
| Export PDF | (library Python) | Gratis | – |

### Topologi agen

```
                   User query
                       │
                       ▼
              ┌──────────────────┐
              │  Manager Agent   │  ← orchestrator
              └────────┬─────────┘
                       │ handoff / tool-call
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
  ┌──────────┐  ┌──────────┐   (Olostep tools:
  │  Judge   │  │ Analyst  │    search, scrape,
  │  Agent   │  │  Agent   │    answer, search+scrape)
  └──────────┘  └──────────┘
```

- **Manager** mengatur alur: tanya → kumpulkan bukti → evaluasi → tulis laporan.
- **Analyst** memanggil tool Olostep untuk cari & scrape sumber.
- **Judge** menilai cukup-tidaknya bukti, memutuskan iterasi berikutnya.
- Output akhir: laporan terstruktur dengan kutipan sumber, bisa diekspor PDF.

### Yang harus dibayar di versi asli

1. **OpenAI API**: tiap token request ke GPT-5.4-mini ditagih.
2. **Olostep API**: free tier 500 request lifetime, setelah itu berbayar. Scrape & search habiskan kuota cepat.

**Total titik berbayar = 2.** Selebihnya (Reflex, library Python, Agents SDK code itu sendiri) sudah gratis.

---

## 2. Apakah Bisa 100% Free? — Jawaban Singkat

**Ya, bisa sepenuhnya gratis**, termasuk saat deploy ke web. Dua komponen berbayar di atas punya banyak substitusi gratis dengan kualitas setara untuk use case research assistant. Detail di Bagian 3 & 4.

Catatan kejujuran:
- "Gratis" di sini berarti **tanpa kartu kredit & tanpa biaya per request** dalam batas wajar.
- Hampir semua opsi punya **rate limit** atau **kuota harian** — cukup untuk demo, riset pribadi, atau aplikasi traffic rendah. Untuk skala produksi besar tetap perlu strategi (caching, fallback antar provider, atau self-host).
- Kualitas LLM gratis (Gemini Flash, Llama 3.3 70B via Groq, dst.) **sudah sangat layak** untuk tugas riset—tidak inferior secara signifikan dibanding GPT-5.4-mini untuk pipeline summarize + judge.

---

## 3. Substitusi Komponen Berbayar

### 3.1 LLM: GPT-5.4-mini → Free Alternatives

Diurutkan dari paling direkomendasikan untuk use case ini:

| Provider | Model unggulan free | Kuota free | Cara akses | Catatan |
|---|---|---|---|---|
| **Google AI Studio (Gemini)** | Gemini 2.0/2.5 Flash | ~1500 request/hari, 1jt token konteks | API key gratis tanpa CC | **Rekomendasi #1**: konteks panjang ideal untuk gabungkan banyak hasil scrape |
| **Groq Cloud** | Llama 3.3 70B, Llama 4 Scout, Qwen | ~14.400 request/hari, throughput **sangat tinggi** | API key gratis tanpa CC | **Rekomendasi #2**: latency rendah, cocok agent yang banyak iterasi |
| **Cerebras Cloud** | Llama 3.3 70B, Qwen | Free tier generous | API key gratis | Inference tercepat di kelas free |
| **Mistral La Plateforme** | Mistral Small, Codestral | Free tier eksperimen | API key | Bagus untuk Eropa/GDPR |
| **OpenRouter** | Banyak model dengan suffix `:free` | Bervariasi | API key | Bisa rotate banyak model dari 1 endpoint |
| **Cloudflare Workers AI** | Llama 3.x, dll. | 10k neurons/hari free | Lewat Cloudflare account | Bagus jika host di Cloudflare |
| **Ollama (lokal)** | Llama 3, Qwen, Mistral, Phi, dll. | **Unlimited** (CPU/GPU sendiri) | Install lokal | Tidak butuh internet, tapi butuh RAM ≥ 8GB |

**Trade-off**: Cloud free tier = mudah deploy, tergantung kuota provider. Lokal (Ollama) = unlimited tapi tidak bisa pure-serverless deploy.

### 3.2 Framework Orkestrasi: OpenAI Agents SDK → Free Alternatives

Penting: **OpenAI Agents SDK sendiri sebenarnya open source**. Yang berbayar adalah *backend default-nya* (OpenAI API). Ada dua jalur:

**Jalur A — Tetap pakai `openai-agents`, ganti backend ke OpenAI-compatible gratis:**

Banyak provider menyediakan endpoint kompatibel format OpenAI:
- Groq: `https://api.groq.com/openai/v1`
- Together AI: `https://api.together.xyz/v1`
- OpenRouter: `https://openrouter.ai/api/v1`
- Ollama lokal: `http://localhost:11434/v1`
- Gemini via OpenAI-compat: `https://generativelanguage.googleapis.com/v1beta/openai/`

Cukup override `base_url` dan `api_key` di klien — kode agen tidak perlu diubah signifikan.

**Jalur B — Ganti framework agen sepenuhnya:**

| Framework | Kelebihan | Kekurangan |
|---|---|---|
| **LangGraph** (LangChain) | Mature, banyak contoh, native multi-agen, kontrol state eksplisit | Boilerplate banyak |
| **CrewAI** | API simpel, "role/task/crew" intuitif untuk research workflow | Abstraksi tinggi, kadang sulit di-debug |
| **AutoGen** (Microsoft) | Konversasi multi-agen kuat, banyak contoh akademik | Setup awal lebih kompleks |
| **smolagents** (HuggingFace) | Sangat ringan, code-agent paradigm | Fitur terbatas untuk handoff kompleks |
| **Pydantic AI** | Type-safe, modern, model-agnostic | Ekosistem baru |

**Rekomendasi**: Untuk replikasi 1:1 tutorial → **Jalur A** (paling sedikit perubahan kode). Untuk fleksibilitas jangka panjang → **LangGraph** atau **CrewAI**.

### 3.3 Olostep Web API → Free Alternatives

Olostep menyediakan 4 fungsi. Pecah satu-per-satu:

#### a. Search (cari URL relevan dari query)

| Tool | Free tier | Catatan |
|---|---|---|
| **DuckDuckGo Search** (lib `ddgs` / `duckduckgo-search`) | **Tanpa API key, tanpa batas resmi** | Rekomendasi #1 untuk full-free |
| **Tavily** | 1.000 search/bulan | API khusus AI agent, hasilnya sudah "agent-friendly" |
| **Brave Search API** | 2.000 query/bulan | Kualitas hasil bagus |
| **Serper.dev** | 2.500 query lifetime free | Wrapper Google Search |
| **Google Custom Search JSON** | 100 query/hari | Butuh setup CSE |
| **SearXNG** (self-host) | Unlimited | Metasearch open source, host di VPS gratis |

#### b. Scrape (ambil konten HTML → teks bersih)

| Tool | Lisensi | Catatan |
|---|---|---|
| **Trafilatura** | Open source | **Rekomendasi #1**: ekstraksi artikel terbersih untuk LLM |
| **BeautifulSoup + httpx/requests** | Open source | Manual, fleksibel |
| **Crawl4AI** | Open source | Designed for LLM/agent pipeline, output markdown |
| **Playwright** | Open source | Untuk halaman JS-heavy (SPA) |
| **newspaper3k** | Open source | Khusus artikel berita |
| **Jina Reader** (`r.jina.ai/<url>`) | Free dengan rate limit | Tinggal prepend URL, langsung output markdown bersih |
| **Firecrawl** | Free tier 500 credit | Hosted, kualitas bagus |

#### c. Answer API (search + ringkasan LLM)

Tidak perlu provider khusus — gabungkan **search lokal + LLM gratis** yang sudah dipilih di 3.1. Polanya:
```
query → DuckDuckGo (5 hasil) → Trafilatura (scrape tiap URL) → 
Gemini Flash (summarize + cite) → Answer
```

Alternatif hosted:
- **Tavily**: punya endpoint `answer` langsung
- **Perplexity API**: ada free tier terbatas

#### d. Search-with-Scrape (combo)

Sama dengan Answer minus tahap summarize. Lakukan di kode sendiri:
```python
hits = ddgs.text(query, max_results=8)
docs = [trafilatura.fetch_url(h["href"]) for h in hits]
```

### 3.4 Web UI: Reflex

Tidak perlu diganti — **Reflex sudah free & open source**. Jika ingin alternatif yang lebih ringan untuk deploy:
- **Streamlit** — paling simpel, free hosting di Streamlit Community Cloud
- **Gradio** — free hosting di HuggingFace Spaces
- **FastAPI + HTMX** — kontrol penuh, tetap sederhana
- **Chainlit** — khusus chatbot, gratis

---

## 4. Stack Final 100% Free yang Direkomendasikan

Untuk replikasi maksimal terhadap tutorial dengan **biaya 0**:

```
┌────────────────────────────────────────────────────────────┐
│  Web UI:        Reflex (atau Streamlit untuk deploy mudah) │
├────────────────────────────────────────────────────────────┤
│  Orkestrasi:    openai-agents SDK                          │
│                 → base_url di-override ke Groq/Gemini      │
├────────────────────────────────────────────────────────────┤
│  LLM:           Groq (Llama 3.3 70B) — primary             │
│                 Google Gemini 2.5 Flash — fallback         │
├────────────────────────────────────────────────────────────┤
│  Search:        ddgs (DuckDuckGo) — primary, no key        │
│                 Tavily — opsional untuk hasil "agent-grade"│
├────────────────────────────────────────────────────────────┤
│  Scrape:        Trafilatura — artikel teks bersih          │
│                 Playwright — halaman JS (kalau perlu)      │
│                 Jina Reader — quick fallback               │
├────────────────────────────────────────────────────────────┤
│  PDF Export:    reportlab / weasyprint / fpdf2 — semua free│
├────────────────────────────────────────────────────────────┤
│  Deploy:        HuggingFace Spaces (free, Docker support)  │
│                 atau Render free / Fly.io free / Railway   │
└────────────────────────────────────────────────────────────┘
```

### Pemetaan 1:1 dari tutorial → versi free

| Tutorial asli | Versi free |
|---|---|
| `openai.OpenAI()` + `gpt-5.4-mini` | `openai.OpenAI(base_url="https://api.groq.com/openai/v1", api_key=GROQ_KEY)` + `llama-3.3-70b-versatile` |
| `olostep.search(q)` | `DDGS().text(q, max_results=8)` |
| `olostep.scrape(url)` | `trafilatura.fetch_url(url)` + `trafilatura.extract(...)` |
| `olostep.search_with_scrape(q)` | Kombinasi 2 fungsi di atas |
| `olostep.answer(q)` | `search → scrape → LLM summarize` (helper fungsi sendiri) |
| OpenAI Agents SDK | **Tetap sama** — hanya endpoint LLM-nya yang diganti |
| Reflex UI | **Tetap sama** |
| PDF export | **Tetap sama** (library Python lokal) |

---

## 5. Pertimbangan Deployment Web Free

| Platform | Cocok untuk | Catatan |
|---|---|---|
| **HuggingFace Spaces** | Reflex/Gradio/Streamlit/Docker | 16GB RAM CPU free, 2 vCPU. **Rekomendasi #1** |
| **Render** | Web service Python | Free tier sleep setelah idle |
| **Fly.io** | Docker apps | Free tier 3 VM kecil |
| **Railway** | Docker/Python | Trial credit bulanan |
| **Streamlit Cloud** | Hanya app Streamlit | Paling cepat deploy untuk Streamlit |
| **Vercel + serverless API** | Frontend Next/SvelteKit + endpoint Python | Cocok jika rewrite UI |

**Penting**: API key Groq/Gemini/Tavily tetap disimpan di env var platform (jangan commit ke repo).

---

## 6. Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| Rate limit Groq/Gemini terkena saat traffic spike | Implementasi fallback rotation antar provider (`groq → gemini → openrouter`) |
| DuckDuckGo kadang throttle IP | Tambah retry + backoff; siapkan Tavily/Brave sebagai fallback |
| Scrape gagal (paywall, JS-heavy) | Cascade: Trafilatura → Jina Reader → Playwright headless |
| Free tier provider berubah/dicabut | Desain dengan abstraction layer (interface `LLMClient`, `SearchClient`, `ScrapeClient`) supaya gampang swap |
| Halusinasi LLM gratis lebih tinggi | Tetap pakai pola **Judge Agent** seperti tutorial; wajibkan kutipan URL untuk tiap klaim |
| Konteks panjang terbatas di model kecil | Gemini 2.5 Flash punya 1M konteks — gunakan untuk tahap final synthesis |

---

## 7. Kesimpulan

**Semua komponen berbayar di tutorial dapat disubstitusi dengan alternatif gratis tanpa kompromi besar pada arsitektur maupun kualitas hasil**, dengan rekomendasi inti:

1. **LLM** → Groq (Llama 3.3 70B) atau Google Gemini 2.5 Flash
2. **Search** → DuckDuckGo (`ddgs`)
3. **Scrape** → Trafilatura (+ Playwright untuk SPA + Jina Reader sebagai fallback)
4. **Agent framework** → tetap `openai-agents`, hanya override `base_url`
5. **Hosting** → HuggingFace Spaces

Pipeline tetap multi-agen (Manager / Judge / Analyst), tetap menghasilkan laporan terstruktur dengan sitasi, tetap exportable ke PDF, dan **biaya operasional = Rp 0** dalam batas free tier.

Langkah lanjutan yang bisa dikerjakan di folder ini:
- `requirements.txt` versi free
- Skeleton kode `agents.py`, `tools.py`, `app.py`
- Contoh `.env.example` dengan key gratis yang dibutuhkan
- Dockerfile siap-deploy ke HuggingFace Spaces

Kabari jika ingin saya lanjutkan ke skeleton kode atau ada bagian yang ingin didalami.
