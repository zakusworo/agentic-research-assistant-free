"""Export Markdown sederhana → PDF (pure-Python, reportlab).

Mendaftarkan font Unicode (DejaVu Sans di Linux, Arial/Segoe di Windows,
Helvetica di macOS) supaya karakter seperti em-dash, bullet, smart quotes
TIDAK tampil sebagai kotak hitam. Bila tidak ada font yang cocok, jatuh
balik ke Helvetica + substitusi karakter ke ASCII.
"""
from __future__ import annotations

import io
import os
import re
from typing import Optional

from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

# ----------------------------- font setup ------------------------------

_FONT_CANDIDATES: list[tuple[str, Optional[str]]] = [
    # (regular_path, bold_path or None)
    # Linux (Debian/Ubuntu/WSL)
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    # Linux (Arch/Fedora alternative)
    ("/usr/share/fonts/TTF/DejaVuSans.ttf",
     "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
    # Windows
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    # macOS
    ("/Library/Fonts/Arial Unicode.ttf", None),
    ("/System/Library/Fonts/Helvetica.ttc", None),
]


def _register_unicode_font() -> Optional[str]:
    """Coba register font Unicode dari sistem. Return nama font (atau None)."""
    for regular, bold in _FONT_CANDIDATES:
        if not regular or not os.path.exists(regular):
            continue
        try:
            pdfmetrics.registerFont(TTFont("UnicodeBody", regular))
            base_name = "UnicodeBody"
            if bold and os.path.exists(bold):
                try:
                    pdfmetrics.registerFont(TTFont("UnicodeBody-Bold", bold))
                    registerFontFamily(
                        base_name,
                        normal=base_name,
                        bold="UnicodeBody-Bold",
                        italic=base_name,
                        boldItalic="UnicodeBody-Bold",
                    )
                except Exception:
                    pass
            return base_name
        except Exception:
            continue
    return None


_UNICODE_FONT = _register_unicode_font()


# Substitusi karakter non-ASCII → ASCII, dipakai kalau tidak ada font Unicode.
_ASCII_SUBSTITUTIONS: dict[str, str] = {
    "—": "-",   # em-dash
    "–": "-",   # en-dash
    "−": "-",   # minus
    "•": "*",   # bullet
    "·": "*",
    "…": "...",
    "“": '"', "”": '"', "„": '"',
    "‘": "'", "’": "'", "‚": "'",
    " ": " ",  # non-breaking space
    "✓": "[v]", "✗": "[x]", "✅": "[OK]",
}


def _maybe_sanitize_ascii(text: str) -> str:
    if _UNICODE_FONT:
        return text
    for k, v in _ASCII_SUBSTITUTIONS.items():
        text = text.replace(k, v)
    return text


# ----------------------------- main API --------------------------------


def markdown_to_pdf_bytes(title: str, markdown_text: str) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=title,
    )
    styles = getSampleStyleSheet()
    body_font = _UNICODE_FONT or "Helvetica"

    h1 = ParagraphStyle(
        "h1",
        parent=styles["Heading1"],
        fontName=body_font,
        fontSize=18,
        spaceAfter=10,
        textColor="#1f2937",
    )
    h2 = ParagraphStyle(
        "h2",
        parent=styles["Heading2"],
        fontName=body_font,
        fontSize=14,
        spaceAfter=6,
        textColor="#374151",
    )
    h3 = ParagraphStyle(
        "h3", parent=styles["Heading3"], fontName=body_font, fontSize=12,
    )
    body = ParagraphStyle(
        "body",
        parent=styles["BodyText"],
        fontName=body_font,
        fontSize=10,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
        leading=14,
    )
    bullet = ParagraphStyle(
        "bullet", parent=body, leftIndent=14, bulletIndent=2, spaceAfter=4
    )

    story = [Paragraph(_inline(title), h1), Spacer(1, 10)]

    for raw_line in markdown_text.splitlines():
        line = raw_line.rstrip()
        if not line:
            story.append(Spacer(1, 4))
            continue
        if line.startswith("# "):
            story.append(Paragraph(_inline(line[2:]), h1))
        elif line.startswith("## "):
            story.append(Paragraph(_inline(line[3:]), h2))
        elif line.startswith("### "):
            story.append(Paragraph(_inline(line[4:]), h3))
        elif line.startswith(("- ", "* ")):
            marker = "•" if _UNICODE_FONT else "*"
            story.append(Paragraph(f"{marker} " + _inline(line[2:]), bullet))
        else:
            story.append(Paragraph(_inline(line), body))

    doc.build(story)
    return buf.getvalue()


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _inline(text: str) -> str:
    """Convert subset of markdown inline syntax → reportlab mini-HTML."""
    text = _maybe_sanitize_ascii(text)
    text = _escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)([^*\n]+?)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(r"`([^`]+)`", r'<font face="Courier">\1</font>', text)
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^)]+)\)",
        r'<link href="\2" color="blue">\1</link>',
        text,
    )
    return text
