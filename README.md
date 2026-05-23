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

Asisten riset web otomatis berbasis tim agen AI. **Tidak butuh satu pun API berbayar** — semua provider LLM punya tier gratis yang sudah cukup untuk pemakaian harian.

Replikasi dan ekstensi dari tutorial [How to Build a Multi-Agent Research Assistant in Python](https://machinelearningmastery.com/how-to-build-a-multi-agent-research-assistant-in-python/), dengan tambahan **Digester**, **Visualizer (Mermaid diagram)**, language switcher, dan ekspor PDF.

| Lapis | Tutorial asli (berbayar) | Versi repo ini (gratis) |
|---|---|---|
| LLM | OpenAI GPT-5.4-mini | Groq Llama 3.3 70B · Gemini 2.5 Flash · OpenRouter `:free` |
| Orkestrasi agen | OpenAI Agents SDK | Custom async loop (semaphore + retry) di SDK `openai` |
| Search & scrape | Olostep Web API | DuckDuckGo + Trafilatura + Jina Reader |
| Visualisasi | – | Mermaid (flowchart / mindmap / timeline / pie) via mermaid.ink |
| Web UI | Reflex | Streamlit (dark theme) |
| PDF export | (library) | ReportLab |
| Hosting | – | HuggingFace Spaces / Docker / Render / Fly.io (semua gratis) |

---

## ✨ Fitur

- **🤖 Pipeline 5 agen + 1 paralel** — Planner → Analyst → Digester → Judge → (Writer ‖ Visualizer). Writer dan Visualizer jalan bersamaan supaya lebih cepat.
- **🔁 Iterasi Judge** — Judge memutuskan apakah temuan cukup; kalau tidak, picu sub-query lanjutan. Bisa diatur 0–3 iterasi via sidebar.
- **🌐 3 provider LLM gratis dalam satu klik** — Groq / Gemini / OpenRouter, switch via sidebar tanpa restart. Tanda `✓` untuk model yang sudah teruji reliable di pipeline ini.
- **🦆 Search bebas akun** — DuckDuckGo (tanpa API key) + Trafilatura untuk scrape; Jina Reader sebagai fallback untuk halaman JS-heavy.
- **📊 Visualisasi otomatis** — Visualizer agent menghasilkan 1-3 diagram Mermaid yang relevan dari temuan. Render via **mermaid.ink** (server-side) — bahkan kalau LLM menghasilkan syntax sedikit menyimpang, error tetap visible di dalam diagram, tidak pernah blank.
- **🇮🇩 / 🇬🇧 Bilingual** — output Bahasa Indonesia / English / auto-detect (ikut bahasa pertanyaan).
- **📄 Ekspor PDF** — laporan + sitasi `[n]` siap unduh.
- **🆓 Zero paid API** — fit di tier gratis semua komponen.
- **🛡️ Toleran terhadap rate-limit** — exponential backoff + parsing `try again in Xs` dari pesan provider.
- **🐛 Sanitizer Mermaid** — auto-fix kesalahan syntax umum LLM (prefix `+/-/*` di mindmap, karakter `&` tanpa quote, tab indentation).

---

## 🚀 Quickstart — 5 menit

### 1) Clone & install

```bash
git clone <url-repo-anda> multi-agent-research-free
cd multi-agent-research-free

python -m venv .venv
# Linux / macOS / WSL:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### 2) Ambil API key gratis (pilih salah satu, tanpa kartu kredit)

| Provider | Daftar di | Kuota free | Catatan |
|---|---|---|---|
| **Groq** ⭐ | <https://console.groq.com/keys> | ~14.400 req/hari | Llama 3.3 70B, inference super cepat — **default rekomendasi** |
| **Google Gemini** | <https://aistudio.google.com/apikey> | ~1500 req/hari | Konteks 1 juta token, instruction-following terbaik |
| **OpenRouter** | <https://openrouter.ai/keys> | Bervariasi per model | Satu key untuk banyak provider, banyak model `:free` |

### 3) Konfigurasi `.env`

```bash
cp .env.example .env
# Buka .env dengan editor, isi key untuk provider yang dipilih.
# Contoh minimal (pakai Groq):
#   LLM_PROVIDER=groq
#   GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxx
```

Bisa juga skip langkah ini dan isi API key langsung di sidebar Streamlit saat aplikasi jalan.

### 4) Jalankan

```bash
streamlit run app.py
```

Buka <http://localhost:8501> di browser.

---

## 📖 Step-by-step penggunaan

### A. Konfigurasi awal (sidebar kiri)

1. **Provider LLM** — pilih `groq` / `gemini` / `openrouter`.
2. **API key** — isi (kalau belum di `.env`). Key disimpan di session, tidak ditulis ke file.
3. **Model populer** — dropdown menampilkan model yang umum dipakai. Model dengan tanda **`✓`** sudah teruji reliable di pipeline ini.
4. **Custom model ID** _(opsional)_ — kalau mau pakai model di luar dropdown (mis. `qwen/qwen3-235b-a22b:free`), ketik di sini — akan override dropdown.
5. **Bahasa output** — `Auto-detect` mengikuti bahasa pertanyaan; `Bahasa Indonesia` / `English` memaksa.
6. **Iterasi Judge** — `0` = jalan sekali tanpa followup, `1-3` = Judge boleh trigger pencarian lanjutan kalau temuan dinilai kurang.
7. **Hasil per sub-query** — jumlah link yang di-scrape per sub-query (default 4, naikkan kalau topik perlu lebih luas).
8. **Konkurensi LLM** — biarkan ≤ 2 di free tier supaya tidak kena 429.

### B. Jalankan riset

1. Ketik pertanyaan di kotak utama. Contoh bagus:
   - "Apa dampak penambangan timah ilegal di Bangka Belitung terhadap ekonomi lokal dan lingkungan pesisir?"
   - "How does generative AI affect software engineering productivity in 2025?"
2. Klik **🚀 Jalankan Riset**.
3. Panel **📡 Progres Agen** menampilkan log real-time dari tiap agen (Planner → Analyst → Judge → Digester → Writer & Visualizer). Tunggu sampai status `✓ done`.

### C. Pahami hasil

Setelah pipeline selesai, akan muncul **4 tab + 4 metrik**:

| Metrik | Arti |
|---|---|
| **Sumber** | Jumlah halaman web yang berhasil di-scrape dan disitasi |
| **Kata** | Panjang laporan akhir |
| **Durasi** | Waktu pipeline end-to-end (detik) |
| **Diagram** | Jumlah diagram Mermaid yang dihasilkan |

| Tab | Isi |
|---|---|
| **📄 Laporan** | Markdown lengkap (Pendahuluan → Pembahasan → Kesimpulan + daftar Sumber). Tombol **📥 Unduh PDF** di bawah. |
| **📊 Visualisasi** | 1-3 diagram Mermaid (mindmap / flowchart / timeline / pie) + tombol "↗ Edit di mermaid.live" buat tweak manual. |
| **🔗 Sumber** | Daftar `[n]` → URL semua sumber yang disitasi, klik untuk membuka. |
| **🧪 Temuan** | Sub-query yang dijalankan + raw ringkasan per sub-query (debug-friendly). |

### D. Iterasi & refinement

- **Hasil terlalu dangkal** → naikkan **Iterasi Judge** ke 2-3 dan **Hasil per sub-query** ke 6-8.
- **Kena rate-limit (429)** → turunkan **Konkurensi LLM** ke 1, atau switch provider.
- **Bahasa campur** → set **Bahasa output** ke `Bahasa Indonesia` / `English` explicit.
- **Diagram terlihat kosong** → seharusnya tidak terjadi lagi setelah fix sanitizer + mermaid.ink. Kalau tetap kosong, klik **"↗ Edit di mermaid.live"** untuk lihat source asli dan error parser.

---

## 🔑 Daftar API key gratis (ringkasan)

| Provider | URL | Catatan singkat |
|---|---|---|
| **Groq** | <https://console.groq.com/keys> | Llama 3.3 70B · GPT-OSS · super cepat |
| **Google Gemini** | <https://aistudio.google.com/apikey> | Konteks 1jt token |
| **OpenRouter** | <https://openrouter.ai/keys> | Banyak model `:free` |

Tidak ada yang minta kartu kredit.

---

## 🌐 Deploy ke HuggingFace Spaces (gratis, ~3 menit)

1. Push repo ini ke akun GitHub Anda.
2. Buka <https://huggingface.co/new-space> → pilih **Docker** sebagai SDK → connect GitHub repo.
3. Di tab **Settings → Variables and secrets**, tambah secret:
   - `GROQ_API_KEY` = (key dari console.groq.com)
   - opsional: `LLM_PROVIDER=groq` (default)
4. Space akan otomatis build (Dockerfile sudah expose port 7860).
5. Selesai — Space online di `https://huggingface.co/spaces/<user>/<space-name>`.

> Resource free Space (CPU Basic) cukup karena semua inference dilakukan oleh API LLM gratis (Groq/Gemini), bukan di server Space.

---

## 🐳 Deploy via Docker (mesin sendiri / Render / Fly.io / Railway)

```bash
docker build -t magent-research .
docker run -p 7860:7860 \
    -e GROQ_API_KEY=$GROQ_API_KEY \
    -e LLM_PROVIDER=groq \
    magent-research
```

Buka <http://localhost:7860>.

---

## 🧠 Arsitektur

```
                       question (user)
                              │
                              ▼
                    ┌──────────────────┐
                    │     Planner      │  → 3-5 sub-query
                    └────────┬─────────┘
                             │
                ┌────────────┴────────────┐
                ▼                         ▼   (paralel per sub-query)
         ┌────────────┐            ┌────────────┐
         │  Analyst   │ ─uses─►    │   Tools    │
         │            │            │ search +   │
         │            │            │ scrape     │
         └─────┬──────┘            └────────────┘
               │ findings + cited sources
               ▼
         ┌────────────┐
         │  Digester  │  → ringkasan per sub-query
         └─────┬──────┘
               ▼
         ┌────────────┐
         │   Judge    │  → cukup? followup queries?
         └─────┬──────┘
               │ (loop max N iterasi)
               ▼
         ┌─────────────────────────────────┐
         │  Writer  ‖  Visualizer          │ (paralel)
         │  Markdown   Mermaid diagrams    │
         └─────────────────────────────────┘
               │
               ▼
         UI Streamlit  →  PDF  /  SVG diagrams
```

### Peran tiap agen

| Agen | Tugas | Output |
|---|---|---|
| **Planner** | Pecah pertanyaan jadi 3-5 sub-query independen | List query |
| **Analyst** | Per sub-query: ringkas hasil scrape jadi temuan dengan sitasi | Markdown + indeks sumber |
| **Digester** | Konsolidasi temuan jadi ringkasan ringkas | Single Markdown digest |
| **Judge** | Putuskan apakah temuan cukup. Kalau kurang → kembalikan followup queries | `{sufficient, followup_queries}` |
| **Writer** | Tulis laporan per-section: Pendahuluan / Pembahasan / Kesimpulan | Markdown final |
| **Visualizer** | Hasilkan 1-3 diagram Mermaid yang relevan | JSON `{title, type, mermaid}` |

### Struktur kode

| File | Isi |
|---|---|
| `src/llm.py` | Adapter OpenAI-compatible untuk Groq / Gemini / OpenRouter |
| `src/tools.py` | `search_web`, `scrape_url`, `search_and_scrape` (DDG + Trafilatura + Jina) |
| `src/agents.py` | Pipeline 5 agen + JSON-loose parsing + numbering sitasi + fallback diagram |
| `src/pdf_export.py` | Markdown sederhana → PDF (ReportLab) |
| `app.py` | UI Streamlit + sidebar provider switcher + sanitizer Mermaid + render via mermaid.ink |

---

## ⚙️ Customization

- **Ganti model default**: ubah env `GROQ_MODEL` / `GEMINI_MODEL` / `OPENROUTER_MODEL` di `.env`.
- **Tambah agen / ubah prompt**: edit `src/agents.py` (semua prompt ada di konstanta `*_SYS`).
- **Tambah search engine**: implementasikan adapter baru di `src/tools.py` (Tavily / Brave / SearXNG).
- **Self-host LLM**: jalankan Ollama (`ollama serve`), arahkan `base_url` di `src/llm.py` ke `http://localhost:11434/v1`.
- **Tema warna diagram**: edit konstanta `_MERMAID_INIT_DIRECTIVE` di `app.py`.
- **Render diagram offline (tanpa mermaid.ink)**: bisa pasang `mermaid-cli` lokal lalu ganti `render_mermaid` ke subprocess. Trade-off: butuh Node + Puppeteer.

---

## 🚧 Keterbatasan & Mitigasi

| Risiko | Cara mengatasi |
|---|---|
| Rate-limit DuckDuckGo (IP throttle) | Sudah ada Jina Reader fallback untuk scrape; swap ke Tavily kalau search-nya yang kena |
| Rate-limit LLM provider | Switch provider via sidebar (Groq ↔ Gemini ↔ OpenRouter); atau turunkan konkurensi |
| Halaman JS-heavy (SPA) | Jina Reader fallback handle mayoritas; kalau perlu tambah Playwright |
| Halusinasi LLM | Judge agent + sitasi paksa `[n]` mengurangi (tidak menghilangkan) risiko |
| mermaid.ink down | Klik tombol "↗ Edit di mermaid.live" untuk render manual di browser |
| Output reasoning-model kosong | Pipeline sudah baca `reasoning_content` / `reasoning` / `thinking` field; tapi sebaiknya pakai model dengan `✓` |

---

## 🐛 Troubleshooting

| Gejala | Solusi |
|---|---|
| **`429 Too Many Requests`** | Turunkan **Konkurensi LLM** ke 1, atau switch provider |
| **Diagram tab kosong** | Restart streamlit (cache stale) — bug ini sudah di-fix di versi terbaru via sanitizer + mermaid.ink |
| **`ModuleNotFoundError`** | Pastikan `.venv` aktif sebelum `streamlit run` |
| **Sumber 0 / Kata 0** | Cek API key valid di sidebar; cek juga `streamlit run` log untuk error scrape |
| **PDF gagal generate** | Biasanya karena karakter exotic di laporan. Coba ulang dengan model lain. |
| **Port 8501 occupied** | `lsof -i :8501` lalu `kill <PID>`, atau `streamlit run app.py --server.port=8502` |

---

## 📄 Lisensi

MIT. Lihat juga `ANALISIS.md` untuk catatan rinci substitusi komponen dari tutorial asli.
