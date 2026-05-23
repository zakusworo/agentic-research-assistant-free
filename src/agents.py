"""Multi-agent research pipeline (free stack).

Empat peran agen, semua memakai satu LLM gratis (Groq / Gemini / OpenRouter):

    Planner  → memecah pertanyaan jadi sub-query
    Analyst  → cari + scrape + ringkas per sub-query
    Judge    → menilai kelengkapan, mengusulkan follow-up
    Writer   → menulis laporan akhir dengan sitasi

Output: dict {"report": markdown, "sources": [...], "question": str}
"""
from __future__ import annotations

import asyncio
import json
import re
from typing import Any, Callable

from openai import RateLimitError

from .llm import get_client
from .tools import search_and_scrape

LogFn = Callable[[dict[str, Any]], None] | None

# Default kecil supaya aman untuk free-tier TPM (Groq llama-3.3-70b = 12k TPM)
DEFAULT_LLM_CONCURRENCY = 2
DOC_SNIPPET_CHARS = 2000  # per dokumen di-trim segini sebelum masuk konteks LLM
MAX_RETRY_ON_RATE_LIMIT = 4


# ----------------------------- language --------------------------------

LANGUAGE_DIRECTIVES: dict[str, str] = {
    "auto": "Tulis seluruh output dalam bahasa yang sama dengan pertanyaan asli pengguna.",
    "id": "Tulis SEMUA output dalam Bahasa Indonesia formal, terlepas dari bahasa pertanyaan. Terjemahkan istilah asing bila perlu.",
    "en": "Write ALL output in formal English, regardless of the question's language. Translate non-English source quotes when needed.",
}

# Mapping nama bagian internal → label heading di laporan akhir.
SECTION_LABELS_ID = {
    "Ringkasan Eksekutif": "Ringkasan Eksekutif",
    "Temuan Utama": "Temuan Utama",
    "Analisis": "Analisis",
    "Keterbatasan": "Keterbatasan",
}
SECTION_LABELS_EN = {
    "Ringkasan Eksekutif": "Executive Summary",
    "Temuan Utama": "Key Findings",
    "Analisis": "Analysis",
    "Keterbatasan": "Limitations",
}

REPORT_LABELS = {
    "id": {"title": "Laporan Riset", "sources": "Sumber", "sections": SECTION_LABELS_ID},
    "en": {"title": "Research Report", "sources": "Sources", "sections": SECTION_LABELS_EN},
}


def _lang_block(output_language: str) -> str:
    return LANGUAGE_DIRECTIVES.get(output_language, LANGUAGE_DIRECTIVES["auto"])


def _report_labels(output_language: str) -> dict:
    return REPORT_LABELS["en"] if output_language == "en" else REPORT_LABELS["id"]


# ----------------------------- prompt ----------------------------------

PLANNER_SYS = """Kamu adalah Research Planner.
Pecah pertanyaan riset menjadi 3-5 sub-query pencarian web yang spesifik,
saling melengkapi, dan tidak redundan. Gunakan bahasa yang sama dengan pertanyaan.

Kembalikan HANYA JSON array string, tanpa penjelasan, tanpa code fence.
Contoh: ["query satu", "query dua", "query tiga"]"""

ANALYST_SYS = """Kamu adalah Research Analyst.
Diberi sub-query dan beberapa potongan teks dari hasil scrape, ekstrak
temuan-temuan substantif untuk menjawab sub-query secara mendalam.

Aturan ketat:
- Tiap klaim faktual WAJIB diikuti sitasi [n] sesuai nomor sumber.
- DILARANG menambahkan fakta, angka, nama, atau tanggal yang tidak ada di sumber.
- 8-14 bullet point. Setiap bullet 2-4 kalimat (bukan satu frasa pendek).
- Sebutkan angka spesifik, nama lembaga/orang, tanggal, dan konteks lokasi jika ada di sumber.
- Tangkap juga nuansa: perbedaan pendapat antar sumber, pengecualian, kritik, perubahan kebijakan.
- Bahasa sama dengan pertanyaan asli.

Format keluaran (apa adanya, tanpa markdown fence):
TEMUAN:
- <bullet substantif dengan sitasi [n]>
- ...

SUMBER YANG TERPAKAI: [n, m, ...]"""

DIGESTER_SYS = """Kamu adalah Research Digester.
Konsolidasikan semua temuan Tim Analyst menjadi SATU rangkuman riset yang
kompak namun informatif. Pertahankan SEMUA angka, nama lembaga/orang, tanggal,
dan sitasi [n] persis seperti di temuan asli.

Aturan:
- 600-900 kata, terstruktur dalam paragraf padat (BUKAN bullet).
- WAJIB pertahankan sitasi [n] persis seperti di input.
- DILARANG menambah fakta yang tidak ada di temuan asli.
- Bahasa sama dengan pertanyaan asli.
- Tanpa pengantar/penutup, langsung ke isi."""

JUDGE_SYS = """Kamu adalah Research Judge.
Evaluasi apakah temuan-temuan yang terkumpul sudah cukup menjawab
pertanyaan asli pengguna secara komprehensif.

Kembalikan HANYA JSON valid, tanpa code fence, tanpa penjelasan, format:
{
  "sufficient": true | false,
  "missing": ["aspek yang belum tertutup", ...],
  "followup_queries": ["query lanjutan", ...]
}

Jika sufficient=true, "missing" dan "followup_queries" boleh array kosong.
Maksimum 2 followup_queries."""

# Writer dipecah menjadi panggilan LLM per-bagian supaya tiap bagian
# mendapatkan token budget penuh & tidak dipotong-pendek di bagian akhir.
WRITER_SECTION_SPECS: list[dict[str, str]] = [
    {
        "name": "Ringkasan Eksekutif",
        "instr": (
            "Tulis 3-5 paragraf, MINIMUM 300 kata (target 350-450). "
            "Mencakup: (a) konteks pertanyaan dan mengapa penting; "
            "(b) jawaban utama dalam satu paragraf pertama yang padat; "
            "(c) 3-4 temuan paling penting beserta angka/nama/tanggal konkret dari sumber; "
            "(d) implikasi praktis untuk pembaca. "
            "Tetap dengan sitasi [n] untuk klaim faktual."
        ),
    },
    {
        "name": "Temuan Utama",
        "instr": (
            "Tulis 10-14 bullet point dalam format markdown (gunakan '- '). "
            "Setiap bullet WAJIB 2-4 kalimat lengkap, BUKAN frasa pendek. "
            "MINIMUM total 400 kata (target 450-550). "
            "Setiap bullet idealnya berisi: pernyataan temuan + detail spesifik dari sumber "
            "(angka/nama/tanggal/lokasi bila tersedia, atau detail kontekstual lain bila tidak) "
            "+ sitasi [n]. JIKA sumber tidak memuat angka konkret, tulis tetap dengan klaim "
            "kualitatif yang spesifik — JANGAN memaksakan angka atau memunculkan tahun "
            "sembarangan sebagai pengganti. "
            "Kelompokkan bullet secara tematik bila membantu pembaca."
        ),
    },
    {
        "name": "Analisis",
        "instr": (
            "Tulis 4-6 paragraf integratif, MINIMUM 400 kata (target 450-550). "
            "Bahas secara mendalam: (a) pola/hubungan antar temuan dari sub-query yang berbeda; "
            "(b) sebab-akibat — mengapa temuan ini terjadi; "
            "(c) perbandingan dengan konteks lain bila relevan; "
            "(d) implikasi untuk pemangku kepentingan (mahasiswa, pengelola, regulator, masyarakat); "
            "(e) tren atau perubahan dari waktu ke waktu jika ada di sumber. "
            "Setiap paragraf MINIMUM 3 kalimat. Semua klaim faktual dengan sitasi [n]. "
            "DILARANG menulis paragraf satu-kalimat."
        ),
    },
    {
        "name": "Keterbatasan",
        "instr": (
            "Tulis 3-4 paragraf jujur dan spesifik, MINIMUM 300 kata (target 350-400). "
            "Bahas: (a) gap dalam sumber yang berhasil ditemukan — sebut spesifik "
            "(mis. tidak ada data terbaru, tidak ada sumber primer/peer-reviewed, "
            "hanya sudut pandang tertentu); "
            "(b) keterbatasan metodologi: web scraping otomatis lewat DuckDuckGo + Trafilatura, "
            "tidak ada peer review, kemungkinan bias seleksi karena hanya sumber web terbuka, "
            "konten berbahasa selain Indonesia/Inggris mungkin terlewat; "
            "(c) aspek pertanyaan yang TIDAK terjawab oleh sumber yang tersedia; "
            "(d) saran riset lanjutan dengan sumber akademik, sumber primer, "
            "atau wawancara pakar untuk verifikasi. "
            "Setiap paragraf MINIMUM 3 kalimat substantif."
        ),
    },
]


VISUALIZER_SYS = """Kamu adalah Research Visualizer.
Dari rangkuman riset yang diberikan, buat 1-3 diagram Mermaid yang membantu
pembaca memvisualisasikan hubungan, proses, atau timeline kunci dari temuan.

PENTING: hampir selalu BISA dibuat minimal 1 diagram (mindmap entitas atau
flowchart alur). Jangan terlalu cepat menyerah — kembalikan array kosong
HANYA jika temuan benar-benar minim struktur.

Pilih tipe diagram yang paling sesuai:
- "flowchart" : proses, alur, atau hubungan sebab-akibat
- "mindmap"   : peta konsep, entitas, kategorisasi (paling aman jika ragu)
- "timeline"  : urutan kronologis (jika ada tanggal/tahun di sumber)
- "pie"       : distribusi/proporsi (HANYA jika ada angka persen di sumber)

Kembalikan HANYA satu objek JSON valid, tanpa code fence, tanpa penjelasan.
Format wajib:
{"diagrams": [{"title": "...", "type": "...", "mermaid": "..."}]}

CONTOH OUTPUT YANG BENAR (perhatikan \\n di dalam string mermaid — WAJIB
diescape sebagai \\n, JANGAN newline literal):

{"diagrams": [{"title": "Alur Akreditasi LAM Teknik", "type": "flowchart", "mermaid": "flowchart TD\\n  A[Pendaftaran] --> B[Asesmen Lapangan]\\n  B --> C[Penilaian]\\n  C --> D[Peringkat Akreditasi]"}]}

Aturan ketat:
- Maksimal 3 diagram. Kualitas > kuantitas.
- Mermaid code WAJIB syntactically valid.
- WAJIB escape semua newline di dalam string sebagai \\n (BUKAN newline literal).
- WAJIB escape karakter " di dalam string sebagai \\".
- Untuk flowchart: mulai dengan 'flowchart TD' atau 'flowchart LR'.
- Untuk mindmap: mulai dengan 'mindmap' dan pakai indentasi (spasi).
- Untuk timeline: mulai dengan 'timeline', baris kedua 'title ...'.
- Untuk pie: mulai dengan 'pie title ...' lalu 'Label : angka'.
- DILARANG pakai karakter ":" di dalam label node.
- DILARANG pakai tanda kurung "(", ")", "[", "]" di dalam label mindmap.
- Bahasa label sama dengan output pertanyaan asli."""


def _writer_section_system(section_name: str, section_instr: str) -> str:
    return (
        f"Kamu adalah Report Writer profesional.\n"
        f"Tugasmu HANYA menulis isi bagian '{section_name}' dari sebuah laporan riset.\n"
        f"JANGAN tulis bagian lain, judul laporan, atau daftar sumber.\n\n"
        f"Petunjuk konten:\n{section_instr}\n\n"
        f"Aturan WAJIB:\n"
        f"- Output yang kamu hasilkan adalah TEKS FINAL siap publikasi.\n"
        f"- DILARANG menulis monolog internal, draft, alternatif, atau proses berpikir.\n"
        f"- DILARANG menulis kalimat meta seperti 'Better approach:', 'Let me think...', "
        f"'We can use...', 'The instruction requires...', atau mengulang-ulang frasa.\n"
        f"- DILARANG mengulangi kalimat/frasa yang sama berulang kali. Jika tidak tahu fakta "
        f"spesifik, tulis pernyataan kualitatif singkat — JANGAN ngotot menerka angka.\n"
        f"- Bahasa sama dengan pertanyaan asli pengguna.\n"
        f"- WAJIB sitasi [n] untuk setiap klaim faktual sesuai indeks sumber yang diberikan.\n"
        f"- DILARANG menambah sumber baru di luar yang diberikan.\n"
        f"- DILARANG menulis lebih pendek dari batas minimum kata yang diminta.\n"
        f"- JANGAN tulis ulang heading '## {section_name}'. Langsung mulai dari konten."
    )


# ----------------------------- helpers ---------------------------------


_RETRY_AFTER_RE = re.compile(r"try again in ([\d.]+)s", re.IGNORECASE)


async def _chat(
    client,
    model: str,
    system: str,
    user: str,
    temperature: float = 0.3,
    max_tokens: int = 2000,
    log: LogFn = None,
) -> str:
    """Chat completion dengan retry-on-rate-limit (exponential backoff +
    parsing 'try again in Xs' dari pesan provider)."""
    last_err: Exception | None = None
    for attempt in range(MAX_RETRY_ON_RATE_LIMIT):
        try:
            resp = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            msg = resp.choices[0].message
            content = (msg.content or "").strip()
            # Beberapa "thinking models" (Kimi K2, R1, dll.) mengisi field
            # reasoning_content / reasoning / thinking, bukan content.
            if not content:
                for fld in ("reasoning_content", "reasoning", "thinking"):
                    val = getattr(msg, fld, None)
                    if val:
                        content = str(val).strip()
                        if content:
                            break
                if not content and hasattr(msg, "model_dump"):
                    try:
                        d = msg.model_dump()
                    except Exception:
                        d = {}
                    for fld in ("reasoning_content", "reasoning", "thinking"):
                        v = d.get(fld) if isinstance(d, dict) else None
                        if v:
                            content = str(v).strip()
                            if content:
                                break
            if not content:
                _emit(
                    log, type="warn", agent="LLM",
                    msg=(
                        f"Model `{model}` mengembalikan output kosong "
                        "— biasanya terjadi pada reasoning/thinking model "
                        "yang tidak mengisi field content."
                    ),
                )
            return content
        except RateLimitError as e:
            last_err = e
            m = _RETRY_AFTER_RE.search(str(e))
            wait = float(m.group(1)) + 0.5 if m else min(30.0, 3 * (2**attempt))
            _emit(
                log,
                type="warn",
                agent="LLM",
                msg=f"Rate limit (429), retry dalam {wait:.1f}s (percobaan {attempt+1}/{MAX_RETRY_ON_RATE_LIMIT})",
            )
            if attempt == MAX_RETRY_ON_RATE_LIMIT - 1:
                break
            await asyncio.sleep(wait)
    assert last_err is not None
    raise last_err


_FENCE_RE = re.compile(r"```(?:json|JSON)?\s*|\s*```", re.MULTILINE)


def _parse_json_loose(text: str) -> Any:
    """Toleran terhadap code fence dan teks pendamping.

    Strategi:
    1) Direct json.loads pada teks yang sudah dibuang code fence-nya.
    2) Jika gagal, slicing berdasarkan opener yang sesuai dengan karakter
       non-whitespace pertama (`{` → dict, `[` → list).
    3) Last resort: escape literal newline/tab di dalam string lalu coba lagi.
    """
    cleaned = _FENCE_RE.sub("", text).strip()
    if not cleaned:
        raise json.JSONDecodeError("Empty", text, 0)

    # 1) direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # 2) slicing — pilih opener berdasarkan brace pertama yang muncul
    #    (toleran terhadap teks preamble "Berikut hasilnya:\n{...}")
    pos_brace = cleaned.find("{")
    pos_brack = cleaned.find("[")
    if pos_brace == -1 and pos_brack == -1:
        raise json.JSONDecodeError("No JSON opener", cleaned[:200], 0)
    if pos_brace != -1 and (pos_brack == -1 or pos_brace < pos_brack):
        pairs = (("{", "}"), ("[", "]"))
    else:
        pairs = (("[", "]"), ("{", "}"))
    for opener, closer in pairs:
        start = cleaned.find(opener)
        end = cleaned.rfind(closer)
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                continue

    # 3) coba escape newline literal di dalam string (Mermaid sering melanggar)
    try:
        # heuristik kasar: escape SEMUA \n/\t/\r di body
        escaped = cleaned.replace("\r\n", "\\n").replace("\n", "\\n").replace("\t", "\\t")
        return json.loads(escaped)
    except json.JSONDecodeError:
        pass

    raise json.JSONDecodeError("Cannot parse JSON", cleaned[:200], 0)


def _emit(log: LogFn, **payload: Any) -> None:
    if log is not None:
        try:
            log(payload)
        except Exception:
            pass


def _fallback_diagrams(question: str, sub_queries: list[str]) -> list[dict[str, str]]:
    """Diagram mindmap dasar yang selalu bisa di-render kalau Visualizer gagal."""
    if not sub_queries:
        return []

    # Bersihkan teks supaya aman di Mermaid mindmap.
    # Karakter berbahaya: quote, kolon, kurung, brace, semicolon, tanda kutip,
    # backtick, dan tanda baca yang kadang dianggap node-shape modifier.
    def _safe(s: str, n: int = 45) -> str:
        s = re.sub(r"[\"'`:;()\[\]{}<>?!|/\\]", " ", s)
        s = re.sub(r"\s+", " ", s).strip()
        return (s[: n - 1] + "…") if len(s) > n else s

    root_label = _safe(question, 50) or "Topik Riset"
    branch_lines = []
    for i, q in enumerate(sub_queries[:6], 1):
        label = _safe(q, 45) or f"Aspek {i}"
        branch_lines.append(f"    {label}")
    branches = "\n".join(branch_lines)
    mermaid = f"mindmap\n  root(({root_label}))\n{branches}"
    return [
        {
            "title": "Peta Topik Riset (auto-generated)",
            "type": "mindmap",
            "mermaid": mermaid,
        }
    ]


def _strip_degenerate_tail(text: str) -> str:
    """Potong bagian akhir teks yang terjebak loop — simpan bagian awal yang
    biasanya masih waras."""
    if not text:
        return text
    paragraphs = text.split("\n\n")
    out: list[str] = []
    for p in paragraphs:
        low = p.lower()
        if _is_degenerate(p) or any(
            low.count(m) >= 2
            for m in (
                "we can use", "as numeric", "better approach", "we could",
                "let me think", "the instruction requires", "but we need",
            )
        ):
            break
        out.append(p)
    cleaned = "\n\n".join(out).strip()
    return cleaned if cleaned else text[:1500].strip()


_COT_MARKERS = (
    "we can use", "better approach:", "let me think", "the instruction requires",
    "we could say", "we need to", "as numeric.", "but we need",
    "we might use", "we can also use", "we could use",
)


def _is_degenerate(text: str) -> bool:
    """Deteksi output yang terjebak loop (chain-of-thought leak / repetition).

    Tanda-tanda:
    - frasa khas reasoning leak (English meta-discourse di output Indonesia)
    - kalimat/frasa singkat berulang ≥4 kali
    - substring 25 karakter berulang ≥5 kali
    """
    from collections import Counter

    if not text:
        return False
    low = text.lower()
    # 1) Frasa khas chain-of-thought leak (jalan untuk teks panjang maupun pendek)
    cot_hits = sum(low.count(m) for m in _COT_MARKERS)
    if cot_hits >= 2:
        return True
    if len(text) < 200:
        return False
    # 2) Cek pengulangan kalimat (split per .!?;\n)
    segments = re.split(r"[.!?;\n]+", text)
    segments = [s.strip() for s in segments if 8 < len(s.strip()) < 220]
    if len(segments) >= 6:
        most_count = Counter(segments).most_common(1)[0][1]
        if most_count >= 4:
            return True
    # 3) Sliding 25-char window — kalau ada yang muncul ≥5x = loop berat
    sample = text[-3000:] if len(text) > 3000 else text
    seen: Counter[str] = Counter()
    for i in range(0, max(1, len(sample) - 25), 12):
        seen[sample[i : i + 25]] += 1
    if seen and seen.most_common(1)[0][1] >= 5:
        return True
    return False


# ----------------------------- pipeline --------------------------------


async def run_research(
    question: str,
    max_iterations: int = 1,
    results_per_query: int = 4,
    llm_concurrency: int = DEFAULT_LLM_CONCURRENCY,
    output_language: str = "auto",
    log: LogFn = None,
) -> dict[str, Any]:
    """Jalankan pipeline multi-agen end-to-end.

    `llm_concurrency` membatasi berapa panggilan LLM bersamaan supaya
    tidak menabrak rate-limit free-tier (default 2, aman untuk Groq 12k TPM).

    `output_language`: "auto" (ikut bahasa pertanyaan), "id", atau "en".
    """
    client, model = get_client()
    llm_sem = asyncio.Semaphore(max(1, llm_concurrency))
    lang_directive = _lang_block(output_language)

    def with_lang(sys_prompt: str) -> str:
        return f"{sys_prompt}\n\nINSTRUKSI BAHASA OUTPUT:\n{lang_directive}"

    _emit(log, type="start", msg=f"Memulai riset: {question} [lang={output_language}]", model=model)

    # 1) Planner
    _emit(log, type="agent", agent="Planner", msg="Menyusun sub-query…")
    async with llm_sem:
        plan_raw = await _chat(
            client, model, with_lang(PLANNER_SYS), question,
            temperature=0.4, max_tokens=400, log=log,
        )
    try:
        sub_queries = _parse_json_loose(plan_raw)
        if not isinstance(sub_queries, list) or not sub_queries:
            raise ValueError
        sub_queries = [str(q).strip() for q in sub_queries if str(q).strip()][:5]
    except Exception:
        sub_queries = [question]
    _emit(log, type="plan", agent="Planner", msg=f"{len(sub_queries)} sub-query", queries=sub_queries)

    # state sumber global
    all_sources: list[dict[str, Any]] = []
    url_to_idx: dict[str, int] = {}
    findings: list[tuple[str, str]] = []

    async def _process_sub_query(q: str) -> str | None:
        _emit(log, type="agent", agent="Analyst", msg=f"Search + scrape: {q}")
        hits = await search_and_scrape(q, max_results=results_per_query)
        if not hits:
            _emit(log, type="warn", agent="Analyst", msg=f"Tidak ada sumber untuk: {q}")
            return None

        local: list[dict[str, Any]] = []
        for h in hits:
            url = h["url"]
            if url not in url_to_idx:
                url_to_idx[url] = len(all_sources) + 1
                all_sources.append(
                    {"idx": url_to_idx[url], "title": h["title"] or url, "url": url}
                )
            local.append({"idx": url_to_idx[url], **h})

        ctx = "\n\n".join(
            f"[{s['idx']}] {s['title']} ({s['url']})\n{s['content'][:DOC_SNIPPET_CHARS]}"
            for s in local
        )
        prompt = (
            f"Pertanyaan asli: {question}\n"
            f"Sub-query: {q}\n\n"
            f"Sumber yang tersedia (gunakan nomor [n] untuk sitasi):\n{ctx}"
        )
        async with llm_sem:
            finding = await _chat(
                client, model, with_lang(ANALYST_SYS), prompt,
                temperature=0.2, max_tokens=1200, log=log,
            )
        _emit(log, type="finding", agent="Analyst", query=q, text=finding)
        return finding

    # batch pertama: paralel, tapi semaphore membatasi konkurensi LLM
    first_batch = await asyncio.gather(*(_process_sub_query(q) for q in sub_queries))
    findings.extend((q, f) for q, f in zip(sub_queries, first_batch) if f)

    # 3) Judge loop
    for it in range(max_iterations):
        _emit(log, type="agent", agent="Judge", msg=f"Evaluasi kelengkapan (iter {it + 1})…")
        digest = "\n\n".join(f"Sub-query: {q}\n{f}" for q, f in findings) or "(belum ada temuan)"
        async with llm_sem:
            judge_raw = await _chat(
                client,
                model,
                with_lang(JUDGE_SYS),
                f"Pertanyaan asli: {question}\n\nTemuan sejauh ini:\n{digest}",
                temperature=0.2,
                max_tokens=400,
                log=log,
            )
        try:
            verdict = _parse_json_loose(judge_raw)
            assert isinstance(verdict, dict)
        except Exception:
            verdict = {"sufficient": True, "missing": [], "followup_queries": []}
        _emit(log, type="judge", agent="Judge", verdict=verdict)

        followups = verdict.get("followup_queries") or []
        followups = [str(q).strip() for q in followups if str(q).strip()][:2]
        if verdict.get("sufficient") or not followups:
            break

        new_batch = await asyncio.gather(*(_process_sub_query(q) for q in followups))
        findings.extend((q, f) for q, f in zip(followups, new_batch) if f)

    # 4) Digester — konsolidasi temuan ke rangkuman padat supaya tiap
    #    Writer per-bagian tidak perlu menelan semua findings mentah.
    src_block = "\n".join(f"[{s['idx']}] {s['title']} — {s['url']}" for s in all_sources)
    findings_block = "\n\n".join(f"Sub-query: {q}\n{f}" for q, f in findings) or "(tidak ada)"
    _emit(log, type="agent", agent="Digester", msg="Konsolidasi temuan…")
    async with llm_sem:
        digest = await _chat(
            client, model, with_lang(DIGESTER_SYS),
            f"Pertanyaan asli: {question}\n\nTemuan Tim Analyst:\n{findings_block}\n\n"
            f"Daftar Sumber:\n{src_block}",
            temperature=0.2, max_tokens=1500, log=log,
        )

    writer_context = (
        f"Pertanyaan asli pengguna: {question}\n\n"
        f"Rangkuman riset terkonsolidasi:\n{digest}\n\n"
        f"Daftar Sumber (WAJIB pakai indeks ini untuk sitasi [n]):\n{src_block}"
    )

    async def _write_section(spec: dict[str, str]) -> tuple[str, str]:
        _emit(log, type="agent", agent="Writer", msg=f"Menulis bagian: {spec['name']}…")
        sys_prompt = _writer_section_system(spec["name"], spec["instr"])
        async with llm_sem:
            text = await _chat(
                client, model, with_lang(sys_prompt), writer_context,
                temperature=0.3, max_tokens=2200, log=log,
            )
        # Pertahanan terhadap chain-of-thought leak / repetition loop
        if _is_degenerate(text):
            _emit(
                log, type="warn", agent="Writer",
                msg=f"⚠️ Output '{spec['name']}' terdeteksi degenerate, retry…",
            )
            strong_sys = sys_prompt + (
                "\n\n=== PERINGATAN TAMBAHAN ===\n"
                "Percobaan sebelumnya gagal karena output mengulang frasa atau bocor reasoning. "
                "Tulis HANYA versi final yang rapi, dalam satu pass, tanpa monolog/draft. "
                "Setiap kalimat HARUS unik (tidak mengulang). "
                "Jika sumber tidak menyediakan angka, gunakan klaim kualitatif spesifik dengan sitasi [n]."
            )
            async with llm_sem:
                retry_text = await _chat(
                    client, model, with_lang(strong_sys), writer_context,
                    temperature=0.2, max_tokens=2200, log=log,
                )
            if not _is_degenerate(retry_text) and retry_text.strip():
                text = retry_text
            else:
                # Sanitasi minimal: buang potongan yang jelas-jelas mengulang
                text = _strip_degenerate_tail(text)
        word_count = len(re.findall(r"\b\w+\b", text))
        _emit(
            log, type="section", agent="Writer",
            msg=f"✓ {spec['name']} ({word_count} kata)",
        )
        return spec["name"], text

    async def _visualize() -> list[dict[str, str]]:
        _emit(log, type="agent", agent="Visualizer", msg="Membuat diagram…")
        async with llm_sem:
            raw = await _chat(
                client, model, with_lang(VISUALIZER_SYS),
                f"Pertanyaan asli: {question}\n\nRangkuman riset:\n{digest}",
                temperature=0.3, max_tokens=1500, log=log,
            )
        if not raw.strip():
            _emit(log, type="warn", agent="Visualizer",
                  msg="Output LLM kosong — pakai fallback diagram.")
            return _fallback_diagrams(question, sub_queries)

        diags: list = []
        try:
            data = _parse_json_loose(raw)
            if isinstance(data, dict):
                diags = data.get("diagrams") or []
            elif isinstance(data, list):
                # LLM kadang skip wrapper "diagrams" dan langsung kirim array
                diags = data
        except Exception as e:
            preview = raw.strip().replace("\n", " ")[:180]
            _emit(log, type="warn", agent="Visualizer",
                  msg=f"Gagal parse JSON ({type(e).__name__}). Preview: {preview}")

        cleaned: list[dict[str, str]] = []
        for d in diags[:3]:
            if not isinstance(d, dict):
                continue
            code = (d.get("mermaid") or d.get("code") or "").strip()
            if not code:
                continue
            cleaned.append(
                {
                    "title": str(d.get("title") or "Diagram"),
                    "type": str(d.get("type") or "flowchart"),
                    "mermaid": code,
                }
            )

        if not cleaned:
            _emit(log, type="warn", agent="Visualizer",
                  msg="Tidak ada diagram valid — pakai fallback mindmap dari sub-query.")
            cleaned = _fallback_diagrams(question, sub_queries)
        _emit(log, type="diagrams", agent="Visualizer", msg=f"✓ {len(cleaned)} diagram")
        return cleaned

    # Writer per-section + Visualizer jalan paralel, semaphore membatasi konkurensi
    writer_coros = [_write_section(spec) for spec in WRITER_SECTION_SPECS]
    all_results = await asyncio.gather(*writer_coros, _visualize())
    section_results = all_results[:-1]
    diagrams = all_results[-1]
    sections_out = dict(section_results)

    labels = _report_labels(output_language)
    title_line = f"# {labels['title']}: {question.strip()}"
    body_blocks = [title_line]
    for spec in WRITER_SECTION_SPECS:
        display = labels["sections"].get(spec["name"], spec["name"])
        body_blocks.append(f"## {display}\n\n{sections_out.get(spec['name'], '').strip()}")
    body_blocks.append(f"## {labels['sources']}\n\n{src_block}")
    report = "\n\n".join(body_blocks)

    _emit(log, type="done", msg="Selesai.")
    return {
        "report": report,
        "sources": all_sources,
        "question": question,
        "sub_queries": sub_queries,
        "findings": findings,
        "diagrams": diagrams,
    }
