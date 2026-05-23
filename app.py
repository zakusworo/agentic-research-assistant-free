"""Streamlit UI — Multi-Agent Research Assistant (Free Stack)."""
from __future__ import annotations

import asyncio
import base64
import html
import json
import os
import re
import time
import traceback

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from src.agents import run_research
from src.llm import PROVIDERS
from src.pdf_export import markdown_to_pdf_bytes

load_dotenv()

# --------------------------------------------------------------------- #
# Konstanta
# --------------------------------------------------------------------- #

# Tested-good models (pipeline ini sudah diuji menghasilkan output reliable).
# Ditandai dengan "✓" di dropdown.
RECOMMENDED_MODELS: dict[str, set[str]] = {
    "groq": {
        "llama-3.3-70b-versatile",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
    },
    "gemini": {
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-2.5-pro",
    },
    "openrouter": {
        "meta-llama/llama-3.3-70b-instruct:free",
        "deepseek/deepseek-chat-v3.1:free",
        "openai/gpt-oss-120b:free",
        "openai/gpt-oss-20b:free",
        "qwen/qwen3-235b-a22b:free",
    },
}

# Urutan: tested-good di atas, sisanya di bawah.
MODEL_OPTIONS: dict[str, list[str]] = {
    "groq": [
        # ✓ tested
        "llama-3.3-70b-versatile",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
        # lainnya
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "qwen/qwen3-32b",
        "llama-3.1-8b-instant",
        "deepseek-r1-distill-llama-70b",
    ],
    "gemini": [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-2.5-pro",
        "gemini-2.0-flash-lite",
    ],
    "openrouter": [
        # ✓ tested
        "meta-llama/llama-3.3-70b-instruct:free",
        "deepseek/deepseek-chat-v3.1:free",
        "openai/gpt-oss-120b:free",
        "openai/gpt-oss-20b:free",
        "qwen/qwen3-235b-a22b:free",
        # lainnya
        "google/gemini-2.0-flash-exp:free",
        "nvidia/llama-3.1-nemotron-70b-instruct:free",
    ],
}
UI_TEXT = {
    "id": {
        # --- UI language toggle itself ---
        "ui_lang_label": "🌐 Bahasa UI",
        # --- Hero ---
        "hero_subtitle": (
            "Riset web otomatis dengan tim agen AI · Stack 100% gratis · "
            "Tanpa API berbayar"
        ),
        # --- Sidebar section headers ---
        "sidebar_config": "⚙️ Konfigurasi",
        "sidebar_output_lang": "🌐 Bahasa Output",
        "sidebar_params": "🎛️ Parameter Riset",
        # --- Sidebar widgets ---
        "provider_label": "Provider LLM",
        "provider_help": "Pilih provider gratis. Groq paling cepat, Gemini paling besar konteks.",
        "api_key_help": "Dapatkan gratis di {console}",
        "model_label": "Model populer",
        "model_help": "✓ = teruji menghasilkan output reliable di pipeline ini.",
        "custom_model_label": "atau ketik custom model ID",
        "custom_model_placeholder": "contoh: openai/gpt-oss-120b:free",
        "custom_model_help": "Jika diisi, ID di sini akan menimpa pilihan dropdown di atas.",
        "model_caption_custom": "⚙️ Pakai model **custom**: `{model}`",
        "model_caption_tested": "✓ Pakai model **teruji**: `{model}`",
        "model_caption_default": "⚙️ Pakai model: `{model}` _(belum diuji ekstensif)_",
        "tips_expander": "ℹ️ Tips memilih model",
        "tips_md": (
            "**✓ Rekomendasi** (output reliable):\n"
            "- `llama-3.3-70b-versatile` / `:free` — default, paling konsisten\n"
            "- `gemini-2.5-flash` — konteks 1M token, instruction-following terbaik\n"
            "- `openai/gpt-oss-120b` / `:free` — open-weights OpenAI\n"
            "- `deepseek-chat-v3.1:free` — reasoning + bahasa kuat\n\n"
            "**❌ Hindari untuk pipeline ini:**\n"
            "- **Kimi K2 thinking / R1 distill bare** — output di field `reasoning_content`, sering tampak kosong.\n"
            "- **Nemotron** — output kaku untuk Bahasa Indonesia.\n"
            "- **Model <8B** — gagal handle JSON multi-step.\n\n"
            "Pipeline sudah meng-handle \"thinking models\" sebisanya "
            "(membaca `reasoning_content` jika `content` kosong), tapi "
            "kualitas output tetap tergantung model."
        ),
        "lang_radio_label": "Bahasa laporan",
        "lang_auto": "Auto-detect (ikut bahasa pertanyaan)",
        "lang_id": "Bahasa Indonesia",
        "lang_en": "English",
        "iter_judge_label": "Iterasi Judge",
        "iter_judge_help": "Berapa kali Judge memicu pencarian lanjutan.",
        "results_per_query_label": "Hasil per sub-query",
        "results_per_query_help": "Default rendah supaya aman dari rate-limit free-tier.",
        "llm_concurrency_label": "Konkurensi LLM",
        "llm_concurrency_help": "Free tier TPM terbatas — biarkan ≤2 supaya tidak kena 429.",
        "api_keys_expander": "🔑 API key gratis",
        # --- Main form ---
        "question_heading": "💬 Pertanyaan Riset",
        "question_label": "Pertanyaan riset",
        "placeholder": (
            "Contoh: Apa dampak penambangan timah ilegal di Bangka Belitung "
            "terhadap ekonomi lokal dan lingkungan pesisir?"
        ),
        "btn_run": "Jalankan Riset",
        "spinner": "Pipeline berjalan...",
        "fill_key": "Isi API key di sidebar terlebih dahulu.",
        "progress": "Progres Agen",
        # --- Metrics ---
        "metric_sources": "Sumber",
        "metric_words": "Kata",
        "metric_time": "Durasi",
        "metric_diagram": "Diagram",
        # --- Tabs ---
        "report": "Laporan",
        "viz": "Visualisasi",
        "sources": "Sumber",
        "findings": "Temuan",
        # --- Report tab ---
        "download": "Unduh PDF",
        "file_name": "laporan_riset.pdf",
        "title_prefix": "Laporan Riset",
        "pdf_failed": "Gagal membuat PDF:",
        # --- Visualization tab ---
        "no_diagrams": "Tidak ada diagram yang dihasilkan untuk topik ini.",
        "render_failed": "Gagal render diagram:",
        "see_mermaid": "Lihat kode Mermaid",
        # --- Sources tab ---
        "no_sources": "Tidak ada sumber yang tersimpan.",
        # --- Findings tab ---
        "sub_queries_run": "**Sub-query yang dijalankan ({n}):**",
        "finding_prefix": "Temuan",
        # --- Runtime errors ---
        "pipeline_failed": "Gagal menjalankan pipeline:",
        "error_detail": "Detail error",
    },
    "en": {
        # --- UI language toggle itself ---
        "ui_lang_label": "🌐 UI Language",
        # --- Hero ---
        "hero_subtitle": (
            "Automated web research with a team of AI agents · 100% free stack · "
            "No paid API"
        ),
        # --- Sidebar section headers ---
        "sidebar_config": "⚙️ Configuration",
        "sidebar_output_lang": "🌐 Output Language",
        "sidebar_params": "🎛️ Research Parameters",
        # --- Sidebar widgets ---
        "provider_label": "LLM Provider",
        "provider_help": "Pick a free provider. Groq is fastest, Gemini has the largest context.",
        "api_key_help": "Get one free at {console}",
        "model_label": "Popular model",
        "model_help": "✓ = tested to produce reliable output in this pipeline.",
        "custom_model_label": "or type a custom model ID",
        "custom_model_placeholder": "e.g. openai/gpt-oss-120b:free",
        "custom_model_help": "If filled, this overrides the dropdown above.",
        "model_caption_custom": "⚙️ Using **custom** model: `{model}`",
        "model_caption_tested": "✓ Using **tested** model: `{model}`",
        "model_caption_default": "⚙️ Using model: `{model}` _(not extensively tested)_",
        "tips_expander": "ℹ️ Tips for choosing a model",
        "tips_md": (
            "**✓ Recommended** (reliable output):\n"
            "- `llama-3.3-70b-versatile` / `:free` — default, most consistent\n"
            "- `gemini-2.5-flash` — 1M token context, best instruction-following\n"
            "- `openai/gpt-oss-120b` / `:free` — open-weights OpenAI\n"
            "- `deepseek-chat-v3.1:free` — strong reasoning + language\n\n"
            "**❌ Avoid for this pipeline:**\n"
            "- **Kimi K2 thinking / R1 distill bare** — outputs land in `reasoning_content`, often look empty.\n"
            "- **Nemotron** — stiff prose for non-English.\n"
            "- **Models <8B** — fail at multi-step JSON.\n\n"
            "The pipeline handles \"thinking models\" where it can "
            "(reading `reasoning_content` when `content` is empty), but "
            "output quality still depends on the model."
        ),
        "lang_radio_label": "Report language",
        "lang_auto": "Auto-detect (matches the question)",
        "lang_id": "Bahasa Indonesia",
        "lang_en": "English",
        "iter_judge_label": "Judge iterations",
        "iter_judge_help": "How many times the Judge may trigger follow-up searches.",
        "results_per_query_label": "Results per sub-query",
        "results_per_query_help": "Default is low to stay safe under free-tier rate limits.",
        "llm_concurrency_label": "LLM concurrency",
        "llm_concurrency_help": "Free-tier TPM is limited — keep ≤2 to avoid 429s.",
        "api_keys_expander": "🔑 Free API keys",
        # --- Main form ---
        "question_heading": "💬 Research Question",
        "question_label": "Research question",
        "placeholder": (
            "Example: What is the impact of illegal tin mining in Bangka Belitung "
            "on local economy and coastal environment?"
        ),
        "btn_run": "Run Research",
        "spinner": "Pipeline running...",
        "fill_key": "Please enter your API key in the sidebar first.",
        "progress": "Agent Progress",
        # --- Metrics ---
        "metric_sources": "Sources",
        "metric_words": "Words",
        "metric_time": "Duration",
        "metric_diagram": "Diagrams",
        # --- Tabs ---
        "report": "Report",
        "viz": "Visualization",
        "sources": "Sources",
        "findings": "Findings",
        # --- Report tab ---
        "download": "Download PDF",
        "file_name": "research_report.pdf",
        "title_prefix": "Research Report",
        "pdf_failed": "Failed to build PDF:",
        # --- Visualization tab ---
        "no_diagrams": "No diagrams were generated for this topic.",
        "render_failed": "Failed to render diagram:",
        "see_mermaid": "View Mermaid source",
        # --- Sources tab ---
        "no_sources": "No sources were captured.",
        # --- Findings tab ---
        "sub_queries_run": "**Sub-queries executed ({n}):**",
        "finding_prefix": "Finding",
        # --- Runtime errors ---
        "pipeline_failed": "Pipeline failed:",
        "error_detail": "Error detail",
    },
}


def t(lang: str, key: str) -> str:
    """Lookup a UI string by language. Falls back to ID then to the key
    itself so a missing translation never crashes the page."""
    table = UI_TEXT.get("en" if lang == "en" else "id", UI_TEXT["id"])
    return table.get(key) or UI_TEXT["id"].get(key) or key


def output_language_options(ui_lang: str) -> list[tuple[str, str]]:
    """Labels for the 'output language' radio, translated to UI language."""
    return [
        ("auto", t(ui_lang, "lang_auto")),
        ("id", t(ui_lang, "lang_id")),
        ("en", t(ui_lang, "lang_en")),
    ]


AGENT_COLORS = {
    "Planner": "#6366f1",
    "Analyst": "#0ea5e9",
    "Judge": "#f59e0b",
    "Digester": "#8b5cf6",
    "Writer": "#10b981",
    "Visualizer": "#ec4899",
    "LLM": "#ef4444",
    "sistem": "#64748b",
    "start": "#64748b",
    "done": "#10b981",
}


# --------------------------------------------------------------------- #
# Mermaid renderer
# --------------------------------------------------------------------- #

_MERMAID_INIT_DIRECTIVE = (
    "%%{init: {'theme':'base', 'themeVariables': {"
    "'primaryColor':'#eef2ff',"
    "'primaryTextColor':'#1e1b4b',"
    "'primaryBorderColor':'#6366f1',"
    "'lineColor':'#6366f1',"
    "'secondaryColor':'#ddd6fe',"
    "'tertiaryColor':'#fae8ff',"
    "'background':'#ffffff',"
    "'mainBkg':'#eef2ff',"
    "'fontFamily':'Inter, system-ui, sans-serif'"
    "}}}%%"
)


def _sanitize_mermaid(code: str) -> str:
    """Perbaiki kesalahan Mermaid yang umum diproduksi LLM.

    Bug yang paling sering bikin render kosong:
    1. Prefix `+/-/*/•` di awal baris mindmap (LLM kira itu bullet point) —
       padahal Mermaid mindmap memperlakukan tiap baris sebagai node, jadi
       prefix itu jadi bagian dari nama node yang INVALID.
    2. Tab indentation (Mermaid mindmap wajib space).
    3. Karakter `&` di dalam label bracket tanpa quote — kadang bikin
       parser gagal di versi tertentu.
    """
    if not code or not code.strip():
        return code
    lines = code.splitlines()
    # tentukan tipe diagram dari baris pertama yang non-kosong
    diagram_type = ""
    for ln in lines:
        if ln.strip():
            diagram_type = ln.strip().split()[0].lower()
            break

    out: list[str] = []
    for line in lines:
        # ganti tab → 2 space supaya indentasi konsisten
        line = line.replace("\t", "  ")
        rstripped = line.rstrip()
        if not rstripped:
            out.append("")
            continue
        leading = len(rstripped) - len(rstripped.lstrip())
        indent = rstripped[:leading]
        body = rstripped[leading:]
        # untuk mindmap: buang prefix bullet `+ - * • ·` yang invalid
        if diagram_type == "mindmap":
            body = re.sub(r"^[+\-*•·]+\s*", "", body)
            # quote label `Name[Foo & Bar]` → `Name["Foo & Bar"]` supaya `&`
            # tidak dianggap separator oleh parser
            def _quote_amp(m: "re.Match[str]") -> str:
                inner = m.group(2)
                if "&" in inner and '"' not in inner:
                    return f'{m.group(1)}["{inner}"]'
                return m.group(0)
            body = re.sub(r"(\w+)\[([^\[\]\"]+)\]", _quote_amp, body)
        if body:
            out.append(indent + body)
    return "\n".join(out)


def _mermaid_ink_url(code: str, fmt: str = "svg") -> str:
    """Build mermaid.ink URL (server-side renderer). Inject theme directive
    supaya hasil punya warna konsisten dengan UI kita."""
    if not code.lstrip().startswith("%%{init"):
        code = _MERMAID_INIT_DIRECTIVE + "\n" + code
    b64 = base64.urlsafe_b64encode(code.encode("utf-8")).decode("ascii").rstrip("=")
    return f"https://mermaid.ink/{fmt}/{b64}"


def render_mermaid(code: str, height: int = 520) -> None:
    """Render Mermaid via mermaid.ink (server-side) — paling reliable.

    Kenapa server-side, bukan JS client-side?
    - Mermaid 10/11 di iframe Streamlit kadang produce SVG 0×0 untuk mindmap
      (silent failure), terlihat sebagai kotak kosong.
    - mermaid.ink memakai mermaid-cli yang me-render parse-error sebagai SVG
      visible (text merah di dalam diagram), jadi user selalu melihat sesuatu.
    - Tidak butuh JS engine di iframe → tahan terhadap CSP/sandbox quirks.

    Kalau gambar gagal dimuat (jaringan / mermaid.ink down), tampilkan source
    code beserta tombol "Buka di mermaid.live" sebagai escape hatch.
    """
    code = _sanitize_mermaid(code)
    diagram_type = (code.strip().split(None, 1)[0] if code.strip() else "").lower()
    if diagram_type.startswith("mindmap"):
        height = max(height, 620)

    ink_svg = _mermaid_ink_url(code, "svg")
    ink_png = _mermaid_ink_url(code, "img")

    # mermaid.live editor URL — base64 dari JSON {code, mermaid}
    live_payload = json.dumps({"code": code, "mermaid": {"theme": "default"}})
    live_b64 = base64.urlsafe_b64encode(live_payload.encode("utf-8")).decode("ascii").rstrip("=")
    live_url = f"https://mermaid.live/edit#base64:{live_b64}"

    eid = f"mm{abs(hash(code)) % 10**8}"
    safe_code = html.escape(code)

    html_block = f"""
    <div style="background:#ffffff;padding:18px;border-radius:14px;
                border:1px solid #334155;box-shadow:0 2px 10px rgba(0,0,0,0.4);
                min-height:260px;text-align:center;position:relative;">
      <div id="{eid}_loading"
           style="position:absolute;inset:0;display:flex;align-items:center;
                  justify-content:center;color:#64748b;font-size:0.9em;
                  pointer-events:none;">
        ⏳ Memuat diagram dari mermaid.ink…
      </div>
      <img id="{eid}_img"
           src="{ink_svg}"
           alt="Diagram Mermaid"
           style="max-width:100%;height:auto;position:relative;z-index:1;"
           onload="(function(el){{var l=document.getElementById('{eid}_loading');if(l)l.remove();}})(this);"
           onerror="this.onerror=function(){{var l=document.getElementById('{eid}_loading');if(l)l.innerHTML='⚠️ Gagal memuat diagram — cek source code di bawah.';this.style.display='none';}};this.src='{ink_png}';" />
    </div>
    <div style="margin-top:8px;text-align:right;font-size:0.8em;">
      <a href="{live_url}" target="_blank"
         style="color:#a5b4fc;text-decoration:none;margin-right:12px;">
         ↗ Edit di mermaid.live
      </a>
      <a href="{ink_svg}" target="_blank"
         style="color:#a5b4fc;text-decoration:none;">
         ↗ Buka SVG
      </a>
    </div>
    """
    components.html(html_block, height=height, scrolling=True)


# --------------------------------------------------------------------- #
# Page config + CSS
# --------------------------------------------------------------------- #

st.set_page_config(
    page_title="Multi-Agent Research Assistant",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
  /* ===== DARK THEME ===== */
  .stApp {
      background: linear-gradient(180deg, #0b1220 0%, #0f172a 60%, #1e1b4b 100%);
      color: #e2e8f0;
  }

  /* universal text colors */
  .stApp, .stApp p, .stApp li, .stApp span,
  .stApp label, .stApp div, .stMarkdown {
      color: #e2e8f0;
  }
  .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6 {
      color: #f1f5f9;
  }
  .stApp a, .stApp a:visited {
      color: #a5b4fc;
  }
  .stApp a:hover { color: #c4b5fd; }

  /* hero card */
  .hero {
      background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 50%, #db2777 100%);
      color: white;
      padding: 28px 32px;
      border-radius: 18px;
      box-shadow: 0 10px 30px rgba(124,58,237,0.35);
      margin-bottom: 24px;
  }
  .hero h1 { color: white !important; margin: 0 0 6px 0; font-size: 2rem; }
  .hero p  { color: rgba(255,255,255,0.92) !important; margin: 0; font-size: 0.98rem; }
  .hero .chips { margin-top: 14px; display: flex; flex-wrap: wrap; gap: 8px; }
  .hero .chip {
      background: rgba(255,255,255,0.15);
      color: white !important;
      padding: 4px 12px; border-radius: 999px; font-size: 0.78rem;
      border: 1px solid rgba(255,255,255,0.28);
  }

  /* sidebar polish */
  [data-testid="stSidebar"] {
      background: #0f172a;
      border-right: 1px solid #334155;
  }
  [data-testid="stSidebar"] * { color: #e2e8f0; }
  [data-testid="stSidebar"] h2,
  [data-testid="stSidebar"] h3 { color: #f1f5f9; }
  [data-testid="stSidebar"] label { color: #cbd5e1; }

  /* primary button gradient */
  .stButton > button[kind="primary"] {
      background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
      border: none;
      color: white !important;
      font-weight: 600;
      padding: 10px 22px;
      border-radius: 10px;
      box-shadow: 0 4px 18px rgba(99,102,241,0.45);
      transition: transform 0.15s ease, box-shadow 0.15s ease;
  }
  .stButton > button[kind="primary"]:hover {
      transform: translateY(-1px);
      box-shadow: 0 6px 24px rgba(139,92,246,0.6);
  }

  /* form inputs — dark style */
  .stTextInput input, .stTextArea textarea, .stSelectbox > div > div {
      background-color: #1e293b !important;
      color: #f1f5f9 !important;
      border: 1px solid #334155 !important;
  }
  .stTextInput input:focus, .stTextArea textarea:focus {
      border-color: #8b5cf6 !important;
      box-shadow: 0 0 0 1px #8b5cf6 !important;
  }
  /* slider track */
  .stSlider [data-baseweb="slider"] [role="slider"] {
      background: #a78bfa;
  }

  /* metric cards */
  [data-testid="stMetric"] {
      background: linear-gradient(135deg, #1e293b 0%, #334155 100%);
      padding: 16px 18px;
      border-radius: 12px;
      border: 1px solid #475569;
      box-shadow: 0 2px 8px rgba(0,0,0,0.3);
  }
  [data-testid="stMetricLabel"] * { color: #94a3b8 !important; }
  [data-testid="stMetricValue"]   { color: #f8fafc !important; }

  /* expander */
  .streamlit-expanderHeader, [data-testid="stExpander"] summary {
      background: #1e293b !important;
      color: #e2e8f0 !important;
      border-radius: 8px;
  }
  [data-testid="stExpander"] {
      border: 1px solid #334155 !important;
      border-radius: 10px;
      background: #1e293b;
  }

  /* agent log items */
  .log-line {
      padding: 8px 14px;
      margin: 4px 0;
      background: #1e293b;
      border-left: 3px solid #475569;
      border-radius: 6px;
      font-size: 0.88rem;
      font-family: ui-monospace, "SF Mono", Menlo, monospace;
      color: #cbd5e1;
  }
  .log-line .badge {
      display: inline-block;
      padding: 2px 9px;
      border-radius: 999px;
      color: white !important;
      font-size: 0.72rem;
      font-weight: 700;
      margin-right: 10px;
      letter-spacing: 0.3px;
  }

  /* tabs polish */
  .stTabs [data-baseweb="tab-list"] {
      gap: 4px;
      background: transparent;
      border-bottom: 1px solid #334155;
  }
  .stTabs [data-baseweb="tab"] {
      background: #1e293b;
      color: #94a3b8 !important;
      border-radius: 8px 8px 0 0;
      padding: 10px 18px;
      border: 1px solid #334155;
      border-bottom: none;
  }
  .stTabs [aria-selected="true"] {
      background: linear-gradient(135deg, #4338ca 0%, #7c3aed 100%) !important;
      color: white !important;
      font-weight: 600;
      border-color: transparent !important;
  }

  /* alerts (info / warning / error) — keep readable */
  [data-testid="stAlert"] {
      background-color: #1e293b !important;
      border-left: 4px solid #8b5cf6;
      color: #e2e8f0 !important;
  }
  [data-testid="stAlert"] * { color: #e2e8f0 !important; }

  /* code blocks */
  .stCode, code, pre {
      background: #0b1220 !important;
      color: #e2e8f0 !important;
  }

  /* report headings inside markdown */
  .stMarkdown h1 { color: #f1f5f9; }
  .stMarkdown h2 {
      color: #c4b5fd;
      border-bottom: 2px solid #334155;
      padding-bottom: 6px;
      margin-top: 28px;
  }
  .stMarkdown h3 { color: #a5b4fc; }
  .stMarkdown strong { color: #f1f5f9; }
  .stMarkdown blockquote {
      border-left: 4px solid #8b5cf6;
      background: #1e293b;
      padding: 8px 14px;
      color: #cbd5e1;
  }
</style>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------- #
# UI language (must run BEFORE hero/sidebar so all labels honour it)
# --------------------------------------------------------------------- #

if "ui_lang" not in st.session_state:
    st.session_state["ui_lang"] = os.getenv("UI_LANG", "id").lower()
    if st.session_state["ui_lang"] not in ("id", "en"):
        st.session_state["ui_lang"] = "id"

with st.sidebar:
    ui_lang = st.radio(
        t(st.session_state["ui_lang"], "ui_lang_label"),
        options=["id", "en"],
        format_func=lambda c: "🇮🇩 Bahasa Indonesia" if c == "id" else "🇬🇧 English",
        horizontal=True,
        key="ui_lang",
    )
    st.markdown("---")

# --------------------------------------------------------------------- #
# Hero header
# --------------------------------------------------------------------- #

st.markdown(
    f"""
<div class="hero">
  <h1>🔎 Multi-Agent Research Assistant</h1>
  <p>{html.escape(t(ui_lang, 'hero_subtitle'))}</p>
  <div class="chips">
    <span class="chip">🧠 Groq / Gemini / OpenRouter</span>
    <span class="chip">🦆 DuckDuckGo Search</span>
    <span class="chip">📄 Trafilatura + Jina</span>
    <span class="chip">📊 Mermaid Diagrams</span>
    <span class="chip">🆓 Zero paid API</span>
  </div>
</div>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------- #

with st.sidebar:
    st.header(t(ui_lang, "sidebar_config"))

    provider = st.selectbox(
        t(ui_lang, "provider_label"),
        list(PROVIDERS.keys()),
        index=list(PROVIDERS.keys()).index(os.getenv("LLM_PROVIDER", "groq")),
        help=t(ui_lang, "provider_help"),
    )
    cfg = PROVIDERS[provider]

    api_key = st.text_input(
        cfg["env_key"],
        type="password",
        value=os.getenv(cfg["env_key"], ""),
        help=t(ui_lang, "api_key_help").format(console=cfg["console"]),
    )

    options = MODEL_OPTIONS.get(provider, [])
    rec_set = RECOMMENDED_MODELS.get(provider, set())
    current_model = os.getenv(cfg["env_model"], cfg["default_model"])
    default_idx = options.index(current_model) if current_model in options else 0

    def _fmt_model(name: str) -> str:
        return f"✓ {name}" if name in rec_set else name

    choice = st.selectbox(
        t(ui_lang, "model_label"),
        options,
        index=default_idx,
        format_func=_fmt_model,
        help=t(ui_lang, "model_help"),
    )
    custom_model = st.text_input(
        t(ui_lang, "custom_model_label"),
        value=current_model if current_model not in options else "",
        placeholder=t(ui_lang, "custom_model_placeholder"),
        help=t(ui_lang, "custom_model_help"),
    )
    model = custom_model.strip() or choice
    if custom_model.strip():
        st.caption(t(ui_lang, "model_caption_custom").format(model=model))
    elif model in rec_set:
        st.caption(t(ui_lang, "model_caption_tested").format(model=model))
    else:
        st.caption(t(ui_lang, "model_caption_default").format(model=model))

    with st.expander(t(ui_lang, "tips_expander")):
        st.markdown(t(ui_lang, "tips_md"))

    os.environ["LLM_PROVIDER"] = provider
    if api_key:
        os.environ[cfg["env_key"]] = api_key
    os.environ[cfg["env_model"]] = model

    st.markdown("---")
    st.subheader(t(ui_lang, "sidebar_output_lang"))
    out_lang_opts = output_language_options(ui_lang)
    out_lang_label_to_code = {label: code for code, label in out_lang_opts}
    lang_label = st.radio(
        t(ui_lang, "lang_radio_label"),
        options=[label for _, label in out_lang_opts],
        index=0,
        label_visibility="collapsed",
    )
    output_language = out_lang_label_to_code[lang_label]

    st.markdown("---")
    st.subheader(t(ui_lang, "sidebar_params"))
    max_iter = st.slider(
        t(ui_lang, "iter_judge_label"), 0, 3, 1,
        help=t(ui_lang, "iter_judge_help"),
    )
    results_per_query = st.slider(
        t(ui_lang, "results_per_query_label"), 3, 8, 4,
        help=t(ui_lang, "results_per_query_help"),
    )
    llm_concurrency = st.slider(
        t(ui_lang, "llm_concurrency_label"), 1, 4, 2,
        help=t(ui_lang, "llm_concurrency_help"),
    )

    st.markdown("---")
    with st.expander(t(ui_lang, "api_keys_expander")):
        for name, info in PROVIDERS.items():
            st.markdown(f"- [{name.title()}]({info['console']})")

# --------------------------------------------------------------------- #
# Main form
# --------------------------------------------------------------------- #

st.subheader(t(ui_lang, "question_heading"))
question = st.text_area(
    t(ui_lang, "question_label"),
    height=110,
    placeholder=t(ui_lang, "placeholder"),
    label_visibility="collapsed",
)

col_run, col_info = st.columns([1, 3])
with col_run:
    run = st.button(
        f"🚀 {t(ui_lang, 'btn_run')}",
        type="primary",
        disabled=not (question.strip() and api_key),
        use_container_width=True,
    )
with col_info:
    if not api_key:
        st.info(t(ui_lang, "fill_key"))

# --------------------------------------------------------------------- #
# Runner
# --------------------------------------------------------------------- #

if run:
    st.markdown("---")
    st.subheader(f"📡 {t(ui_lang, 'progress')}")
    log_lines: list[str] = []
    log_placeholder = st.empty()

    def push_log(ev: dict) -> None:
        agent = ev.get("agent") or ev.get("type", "sistem")
        msg = ev.get("msg", "")
        if ev.get("type") == "plan":
            msg = " · ".join(ev.get("queries", []))
        elif ev.get("type") == "judge":
            v = ev.get("verdict", {})
            msg = f"sufficient={v.get('sufficient')} · followup={v.get('followup_queries')}"
        elif ev.get("type") == "finding":
            n_lines = len(ev.get("text", "").splitlines())
            summary_word = "ringkasan" if ui_lang == "id" else "summary"
            lines_word = "baris" if ui_lang == "id" else "lines"
            msg = f"[{ev.get('query')}] ✓ {summary_word} ({n_lines} {lines_word})"
        color = AGENT_COLORS.get(agent, "#64748b")
        log_lines.append(
            f'<div class="log-line">'
            f'<span class="badge" style="background:{color};">{html.escape(agent)}</span>'
            f'{html.escape(msg)}</div>'
        )
        log_placeholder.markdown("\n".join(log_lines[-40:]), unsafe_allow_html=True)

    t_start = time.time()
    try:
        with st.spinner(t(ui_lang, "spinner")):
            result = asyncio.run(
                run_research(
                    question.strip(),
                    max_iterations=max_iter,
                    results_per_query=results_per_query,
                    llm_concurrency=llm_concurrency,
                    output_language=output_language,
                    log=push_log,
                )
            )
    except Exception as e:
        st.error(f"{t(ui_lang, 'pipeline_failed')} {e}")
        with st.expander(t(ui_lang, "error_detail")):
            st.code(traceback.format_exc())
        st.stop()

    elapsed = time.time() - t_start

    # ----- metric row -----
    st.markdown("---")
    word_count = len(result["report"].split())
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(t(ui_lang, "metric_sources"), len(result["sources"]))
    m2.metric(t(ui_lang, "metric_words"), f"{word_count:,}")
    m3.metric(t(ui_lang, "metric_time"), f"{elapsed:.0f} s")
    m4.metric(t(ui_lang, "metric_diagram"), len(result.get("diagrams") or []))

    # ----- tabs -----
    tab_report, tab_viz, tab_sources, tab_findings = st.tabs(
        [
            f"📄 {t(ui_lang, 'report')}",
            f"📊 {t(ui_lang, 'viz')}",
            f"🔗 {t(ui_lang, 'sources')}",
            f"🧪 {t(ui_lang, 'findings')}",
        ]
    )

    with tab_report:
        st.markdown(result["report"])

        try:
            pdf_bytes = markdown_to_pdf_bytes(
                title=f"{t(ui_lang, 'title_prefix')}: {question.strip()[:80]}",
                markdown_text=result["report"],
            )
            st.download_button(
                f"📥 {t(ui_lang, 'download')}",
                data=pdf_bytes,
                file_name=t(ui_lang, "file_name"),
                mime="application/pdf",
                use_container_width=False,
            )
        except Exception as e:
            st.warning(f"{t(ui_lang, 'pdf_failed')} {e}")

    with tab_viz:
        diagrams = result.get("diagrams") or []
        if not diagrams:
            st.info(t(ui_lang, "no_diagrams"))
        for i, diag in enumerate(diagrams, 1):
            st.markdown(
                f"### Diagram {i} — {diag.get('title', '')}  "
                f"<span style='font-size:0.8em;color:#64748b'>"
                f"({diag.get('type','')})</span>",
                unsafe_allow_html=True,
            )
            try:
                render_mermaid(diag["mermaid"], height=480)
            except Exception as e:
                st.warning(f"{t(ui_lang, 'render_failed')} {e}")
            with st.expander(t(ui_lang, "see_mermaid")):
                st.code(diag["mermaid"], language="mermaid")

    with tab_sources:
        if not result["sources"]:
            st.info(t(ui_lang, "no_sources"))
        for s in result["sources"]:
            st.markdown(
                f"**[{s['idx']}]** [{s['title']}]({s['url']})  \n"
                f"<span style='color:#64748b;font-size:0.85em'>{s['url']}</span>",
                unsafe_allow_html=True,
            )

    with tab_findings:
        sub_queries = result.get("sub_queries", [])
        findings = result.get("findings", [])
        st.markdown(t(ui_lang, "sub_queries_run").format(n=len(sub_queries)))
        for q in sub_queries:
            st.markdown(f"- `{q}`")
        st.markdown("---")
        for i, (q, f) in enumerate(findings, 1):
            with st.expander(f"{t(ui_lang, 'finding_prefix')} {i}: {q}"):
                st.markdown(f)
