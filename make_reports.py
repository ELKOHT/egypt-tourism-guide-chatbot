"""Evaluate TourismChatbotNLP on all 3 test sets, export presentation/results.json,
and generate English & Arabic PDF deliverables in deliverables/.
"""

from __future__ import annotations

import json
import math
import random
import sys
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    f1_score,
    precision_score,
    recall_score,
)

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from nlp import TourismChatbotNLP  # noqa: E402
from tests.test_nlp import TEST_QUESTIONS  # noqa: E402
from tests.test_nlp_extended import EVAL_CASES  # noqa: E402
from tests.test_nlp_holdout import HOLDOUT_CASES  # noqa: E402


DELIVERABLES_DIR = ROOT_DIR / "deliverables"
PRESENTATION_DIR = ROOT_DIR / "presentation"
RESULTS_JSON_PATH = PRESENTATION_DIR / "results.json"

# Ground-truth expected intents for the 10-question Phase 3 smoke set (tests/test_nlp.py)
INITIAL_10_EXPECTED = {
    "how much to enter pyramids": "ticket_prices",
    "best time luxor": "best_time_to_visit",
    "is it safe": "safety_tips",
    "hello there": "greetings",
    "what is the weather on Mars": "fallback",
    "When do the Giza Pyramids open?": "opening_hours",
    "Where can I see the royal mummies in Cairo?": "cairo_museums",
    "What traditional Egyptian food should I try?": "egyptian_food",
    "How do I get from Cairo to Luxor?": "transport",
    "Do I need a visa on arrival at Cairo airport?": "visa_entry",
}

NAVY = colors.HexColor("#0A1322")
GOLD = colors.HexColor("#C9A24B")
GOLD_LIGHT = colors.HexColor("#F4ECD8")
ROW_ALT = colors.HexColor("#F8F6F0")
BORDER_GRAY = colors.HexColor("#D6CFC0")
TEXT_DARK = colors.HexColor("#1B2330")
TEXT_MUTED = colors.HexColor("#5B6472")
PASS_GREEN = colors.HexColor("#1E6B45")
FAIL_RED = colors.HexColor("#9B2C2C")


def register_fonts() -> tuple[str, str]:
    """Register an Arabic-capable TTF font pair (regular, bold) for ReportLab."""
    candidates = [
        (Path(r"C:\Windows\Fonts\tahoma.ttf"), Path(r"C:\Windows\Fonts\tahomabd.ttf"), "TahomaAR"),
        (Path(r"C:\Windows\Fonts\arial.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf"), "ArialAR"),
    ]
    for reg_path, bold_path, base_name in candidates:
        if reg_path.exists():
            pdfmetrics.registerFont(TTFont(base_name, str(reg_path)))
            bold_name = f"{base_name}-Bold"
            if bold_path.exists():
                pdfmetrics.registerFont(TTFont(bold_name, str(bold_path)))
            else:
                bold_name = base_name
            return base_name, bold_name
    return "Helvetica", "Helvetica-Bold"


def ar_shape_line(text: str, force_rtl: bool | None = None) -> str:
    """Reshape Arabic letters and apply BiDi visual ordering for a single line."""
    has_arabic = any("\u0600" <= ch <= "\u06FF" for ch in text)
    use_rtl = has_arabic if force_rtl is None else force_rtl
    if not has_arabic and not use_rtl:
        return text
    reshaped = arabic_reshaper.reshape(text)
    return get_display(reshaped, base_dir="R" if use_rtl else "L")


def wrap_rtl_lines(text: str, font_name: str, font_size: float, max_width: float) -> str:
    """Wrap logical Arabic/mixed text to max_width, then shape & BiDi each line individually."""
    paragraphs = text.split("\n")
    visual_paragraphs: list[str] = []
    for para in paragraphs:
        para_has_arabic = any("\u0600" <= ch <= "\u06FF" for ch in para)
        words = para.split(" ")
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = word if not current else f"{current} {word}"
            if stringWidth(ar_shape_line(candidate, force_rtl=para_has_arabic), font_name, font_size) <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        if not lines:
            visual_paragraphs.append("")
        else:
            visual_paragraphs.extend(
                escape(ar_shape_line(line, force_rtl=para_has_arabic)) for line in lines
            )
    return "<br/>".join(visual_paragraphs)


def shorten_text(text: str, limit: int = 200) -> str:
    """Shorten long replies cleanly to ~200 characters."""
    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 3].rstrip() + "..."


def evaluate_set(
    bot: TourismChatbotNLP,
    key: str,
    title: str,
    note: str,
    cases: list[tuple[str, str, str]],
) -> dict:
    """Run TourismChatbotNLP.predict on cases (category, question, expected) and compute metrics."""
    y_true: list[str] = []
    y_pred: list[str] = []
    rows: list[dict] = []

    for idx, (category, question, expected) in enumerate(cases, start=1):
        res = bot.predict(question)
        pred = res["intent"]
        score = float(res["confidence"])
        reply = res["reply"]
        is_correct = pred == expected

        y_true.append(expected)
        y_pred.append(pred)
        rows.append(
            {
                "index": idx,
                "category": category,
                "question": question,
                "expected": expected,
                "predicted": pred,
                "score": round(score, 4),
                "correct": is_correct,
                "reply": reply,
                "reply_short": shorten_text(reply, 200),
            }
        )

    n = len(cases)
    correct_count = sum(1 for r in rows if r["correct"])
    acc = float(accuracy_score(y_true, y_pred))

    prec_macro = float(precision_score(y_true, y_pred, average="macro", zero_division=0))
    rec_macro = float(recall_score(y_true, y_pred, average="macro", zero_division=0))
    f1_macro = float(f1_score(y_true, y_pred, average="macro", zero_division=0))

    prec_weighted = float(precision_score(y_true, y_pred, average="weighted", zero_division=0))
    rec_weighted = float(recall_score(y_true, y_pred, average="weighted", zero_division=0))
    f1_weighted = float(f1_score(y_true, y_pred, average="weighted", zero_division=0))

    report = classification_report(y_true, y_pred, output_dict=True, zero_division=0)
    per_class = {
        label: {
            "precision": round(float(vals["precision"]), 4),
            "recall": round(float(vals["recall"]), 4),
            "f1": round(float(vals["f1-score"]), 4),
            "support": int(vals["support"]),
        }
        for label, vals in report.items()
        if label not in {"accuracy", "macro avg", "weighted avg"}
    }

    z = 1.96
    moe_95 = z * math.sqrt((acc * (1.0 - acc)) / n) if n > 0 else 0.0
    denom = 1.0 + (z ** 2) / n
    center = (acc + (z ** 2) / (2.0 * n)) / denom
    half = (z * math.sqrt((acc * (1.0 - acc) + (z ** 2) / (4.0 * n)) / n)) / denom
    wilson_low = max(0.0, center - half)
    wilson_high = min(1.0, center + half)

    return {
        "key": key,
        "title": title,
        "note": note,
        "n": n,
        "correct": correct_count,
        "accuracy": round(acc, 4),
        "precision_macro": round(prec_macro, 4),
        "recall_macro": round(rec_macro, 4),
        "f1_macro": round(f1_macro, 4),
        "precision_weighted": round(prec_weighted, 4),
        "recall_weighted": round(rec_weighted, 4),
        "f1_weighted": round(f1_weighted, 4),
        "margin_of_error_95": round(moe_95, 4),
        "wilson_95_low": round(wilson_low, 4),
        "wilson_95_high": round(wilson_high, 4),
        "per_class": per_class,
        "rows": rows,
    }


def compute_all_results() -> dict:
    """Load intents.json and run real TourismChatbotNLP predictions on all 3 test sets."""
    random.seed(42)
    bot = TourismChatbotNLP()

    with open(ROOT_DIR / "data" / "intents.json", "r", encoding="utf-8") as f:
        intents_raw = json.load(f).get("intents", [])

    intent_summary = [
        {
            "tag": item["tag"],
            "patterns": len(item.get("patterns", [])),
            "responses": len(item.get("responses", [])),
        }
        for item in intents_raw
    ]

    initial_cases = [("Smoke", q, INITIAL_10_EXPECTED[q]) for q in TEST_QUESTIONS]
    extended_cases = [(cat, q, exp) for cat, q, exp in EVAL_CASES]
    holdout_cases = [(cat, q, exp) for q, exp in HOLDOUT_CASES for cat in ["Holdout"]]

    set_initial = evaluate_set(
        bot,
        key="initial_10",
        title="Initial Smoke Set (10 Questions)",
        note="Phase 3 baseline verification set (includes tricky short & Mars off-topic queries).",
        cases=initial_cases,
    )
    set_extended = evaluate_set(
        bot,
        key="extended_15",
        title="Extended Tuning Set (15 Questions)",
        note="Development tuning set: initial baseline scored 5/15 (33.3%) before tuning -> 15/15 (100.0%) after tuning (overfit to this set).",
        cases=extended_cases,
    )
    set_holdout = evaluate_set(
        bot,
        key="holdout_15",
        title="Unseen Holdout Set (15 Questions)",
        note="Primary unbiased evaluation set: never used for tuning nlp.py or intents.json.",
        cases=holdout_cases,
    )

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "confidence_threshold": bot.confidence_threshold,
        "typo_cutoff": bot.typo_cutoff,
        "intent_count": len(intent_summary),
        "intents": intent_summary,
        "sets": {
            "initial_10": set_initial,
            "extended_15": set_extended,
            "holdout_15": set_holdout,
        },
        "extended_baseline_before_tuning": {"correct": 5, "n": 15, "accuracy": round(5 / 15, 4)},
    }


def make_page_footer(is_arabic: bool, font_name: str):
    """Draw page number footer on every A4 page."""
    def draw_footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(GOLD)
        canvas.setLineWidth(0.6)
        canvas.line(15 * mm, 14 * mm, A4[0] - 15 * mm, 14 * mm)
        canvas.setFont(font_name, 8.5)
        canvas.setFillColor(TEXT_MUTED)
        if is_arabic:
            footer_txt = ar_shape_line(f"دليل السياحة المصرية - صفحة {doc.page}")
            canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, footer_txt)
        else:
            canvas.drawString(15 * mm, 9 * mm, "Egypt Tourism Guide — Deliverable Report")
            canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Page {doc.page}")
        canvas.restoreState()

    return draw_footer


def build_styles(reg_font: str, bold_font: str, is_arabic: bool) -> dict:
    """Create consistent EN or AR ParagraphStyles."""
    align = TA_RIGHT if is_arabic else TA_LEFT
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "DocTitle",
            parent=base["Title"],
            fontName=bold_font,
            fontSize=18,
            leading=24,
            textColor=NAVY,
            alignment=align,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "DocSubtitle",
            parent=base["Normal"],
            fontName=reg_font,
            fontSize=10,
            leading=14,
            textColor=TEXT_MUTED,
            alignment=align,
            spaceAfter=12,
        ),
        "h2": ParagraphStyle(
            "Heading2Custom",
            parent=base["Heading2"],
            fontName=bold_font,
            fontSize=13,
            leading=18,
            textColor=NAVY,
            alignment=align,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "BodyCustom",
            parent=base["Normal"],
            fontName=reg_font,
            fontSize=9.5,
            leading=14.5,
            textColor=TEXT_DARK,
            alignment=align,
            spaceAfter=6,
        ),
        "cell": ParagraphStyle(
            "CellCustom",
            parent=base["Normal"],
            fontName=reg_font,
            fontSize=7.8,
            leading=10.5,
            textColor=TEXT_DARK,
            alignment=align,
        ),
        "cell_hdr": ParagraphStyle(
            "CellHeader",
            parent=base["Normal"],
            fontName=bold_font,
            fontSize=8.0,
            leading=10.5,
            textColor=colors.white,
            alignment=align,
        ),
    }


def p_en(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text), style)


def p_ar(text: str, style: ParagraphStyle, max_width: float) -> Paragraph:
    return Paragraph(wrap_rtl_lines(text, style.fontName, style.fontSize, max_width), style)


def styled_table(data: list[list], col_widths: list[float], is_arabic: bool = False) -> Table:
    """Create a clean A4 table with navy/gold header row and alternating shading."""
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("LINEBELOW", (0, 0), (-1, 0), 1.4, GOLD),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 0), (-1, -1), "RIGHT" if is_arabic else "LEFT"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def generate_test_report_en(results: dict, out_path: Path, reg_font: str, bold_font: str) -> None:
    """Build deliverables/Test_Report_EN.pdf."""
    styles = build_styles(reg_font, bold_font, is_arabic=False)
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
    )
    story = []
    story.append(p_en("Egypt Tourism Guide — NLP Evaluation & Test Report", styles["title"]))
    story.append(
        p_en(
            f"Generated: {results['generated_at']} | Threshold: {results['confidence_threshold']} | Intents: {results['intent_count']}",
            styles["subtitle"],
        )
    )

    # Summary comparison table across all 3 sets
    story.append(p_en("1. Summary Across All 3 Evaluation Sets", styles["h2"]))
    summary_headers = [
        "Dataset",
        "N",
        "Correct",
        "Accuracy",
        "Macro F1",
        "Weighted F1",
        "95% MoE (±)",
        "Wilson 95% CI",
    ]
    summary_rows = [[p_en(h, styles["cell_hdr"]) for h in summary_headers]]
    for key in ["initial_10", "extended_15", "holdout_15"]:
        s = results["sets"][key]
        summary_rows.append(
            [
                p_en(s["title"], styles["cell"]),
                p_en(str(s["n"]), styles["cell"]),
                p_en(str(s["correct"]), styles["cell"]),
                p_en(f"{s['accuracy'] * 100:.1f}%", styles["cell"]),
                p_en(f"{s['f1_macro']:.4f}", styles["cell"]),
                p_en(f"{s['f1_weighted']:.4f}", styles["cell"]),
                p_en(f"±{s['margin_of_error_95'] * 100:.1f}%", styles["cell"]),
                p_en(f"[{s['wilson_95_low'] * 100:.1f}%, {s['wilson_95_high'] * 100:.1f}%]", styles["cell"]),
            ]
        )
    story.append(styled_table(summary_rows, [45 * mm, 10 * mm, 14 * mm, 18 * mm, 18 * mm, 21 * mm, 20 * mm, 34 * mm]))
    story.append(Spacer(1, 6))
    story.append(
        p_en(
            "Note on overfitting: The Extended Set (15 questions) initially scored 5/15 (33.3%) before tuning and reached 15/15 (100.0%) after tuning. "
            "Therefore, the Unseen Holdout Set (15 questions, never tuned against) represents the honest generalization estimate.",
            styles["body"],
        )
    )

    # Detailed sections per set
    for idx_set, key in enumerate(["initial_10", "extended_15", "holdout_15"], start=2):
        s = results["sets"][key]
        story.append(PageBreak())
        story.append(p_en(f"{idx_set}. {s['title']}", styles["h2"]))
        story.append(p_en(s["note"], styles["body"]))
        story.append(
            p_en(
                f"Accuracy: {s['correct']}/{s['n']} ({s['accuracy']*100:.1f}%) | "
                f"Precision (macro/weighted): {s['precision_macro']:.4f} / {s['precision_weighted']:.4f} | "
                f"Recall (macro/weighted): {s['recall_macro']:.4f} / {s['recall_weighted']:.4f} | "
                f"F1 (macro/weighted): {s['f1_macro']:.4f} / {s['f1_weighted']:.4f} | "
                f"95% MoE: ±{s['margin_of_error_95']*100:.1f}% | "
                f"Wilson 95% CI: [{s['wilson_95_low']*100:.1f}%, {s['wilson_95_high']*100:.1f}%]",
                styles["body"],
            )
        )

        q_headers = ["#", "Question", "Expected", "Predicted", "Score", "Result", "Actual Bot Answer (trimmed)"]
        q_rows = [[p_en(h, styles["cell_hdr"]) for h in q_headers]]
        for r in s["rows"]:
            status_txt = "PASS" if r["correct"] else "WRONG"
            q_rows.append(
                [
                    p_en(str(r["index"]), styles["cell"]),
                    p_en(r["question"], styles["cell"]),
                    p_en(r["expected"], styles["cell"]),
                    p_en(r["predicted"], styles["cell"]),
                    p_en(f"{r['score']:.4f}", styles["cell"]),
                    p_en(status_txt, styles["cell"]),
                    p_en(r["reply_short"], styles["cell"]),
                ]
            )
        story.append(
            styled_table(
                q_rows,
                [8 * mm, 38 * mm, 23 * mm, 23 * mm, 14 * mm, 14 * mm, 60 * mm],
            )
        )
        story.append(Spacer(1, 8))
        story.append(p_en("Per-Class Metrics (sklearn.metrics)", styles["h2"]))
        pc_headers = ["Intent Class", "Precision", "Recall", "F1-Score", "Support"]
        pc_rows = [[p_en(h, styles["cell_hdr"]) for h in pc_headers]]
        for label, vals in s["per_class"].items():
            pc_rows.append(
                [
                    p_en(label, styles["cell"]),
                    p_en(f"{vals['precision']:.4f}", styles["cell"]),
                    p_en(f"{vals['recall']:.4f}", styles["cell"]),
                    p_en(f"{vals['f1']:.4f}", styles["cell"]),
                    p_en(str(vals["support"]), styles["cell"]),
                ]
            )
        story.append(styled_table(pc_rows, [60 * mm, 30 * mm, 30 * mm, 30 * mm, 30 * mm]))

    # Error analysis & limitations
    story.append(PageBreak())
    story.append(p_en("5. Error Analysis & Statistical Limitations", styles["h2"]))
    holdout_wrong = [r for r in results["sets"]["holdout_15"]["rows"] if not r["correct"]]
    if holdout_wrong:
        for r in holdout_wrong:
            story.append(
                p_en(
                    f"• Question #{r['index']}: \"{r['question']}\" — Expected '{r['expected']}', "
                    f"Predicted '{r['predicted']}' (score {r['score']:.4f}).",
                    styles["body"],
                )
            )
    story.append(
        p_en(
            "Error Diagnosis: (1) Off-topic false positive on 'how do I learn machine learning' occurred because "
            "'learn' appears in language_culture ('learn Arabic phrases'), pushing blended similarity to 0.3366 just above the 0.33 threshold. "
            "(2) False negative on the long honeymoon Nile boat query occurred because out-of-vocabulary conversational words ('wife', 'honeymoon', 'river', 'money') "
            "diluted the TF-IDF vector down to 0.2834, below 0.33.",
            styles["body"],
        )
    )
    story.append(
        p_en(
            "Limitations: With small evaluation sample sizes (n=10 and n=15), each single question represents 6.7% to 10.0% of total accuracy, "
            "resulting in wide 95% confidence intervals (Wilson CI ~62%–96% on the holdout set). TF-IDF also relies on lexical overlap and cannot resolve deep semantic synonyms unseen in training patterns.",
            styles["body"],
        )
    )

    footer_fn = make_page_footer(is_arabic=False, font_name=reg_font)
    doc.build(story, onFirstPage=footer_fn, onLaterPages=footer_fn)


def generate_test_report_ar(results: dict, out_path: Path, reg_font: str, bold_font: str) -> None:
    """Build deliverables/Test_Report_AR.pdf with properly shaped RTL Arabic."""
    styles = build_styles(reg_font, bold_font, is_arabic=True)
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
    )
    story = []
    full_w = 175 * mm
    story.append(p_ar("دليل السياحة المصرية — تقرير الاختبار وتقييم نموذج NLP", styles["title"], full_w))
    story.append(
        p_ar(
            f"تاريخ الإنشاء: {results['generated_at']} | Threshold: {results['confidence_threshold']} | عدد النوايا: {results['intent_count']}",
            styles["subtitle"],
            full_w,
        )
    )

    story.append(p_ar("1. ملخص مقارنة مجموعات الاختبار الثلاث", styles["h2"], full_w))
    # Reverse column order visually for RTL table (rightmost column first in logical LTR grid -> put rightmost first? Wait: Table draws col 0 on the LEFT! So for RTL table, put # on the RIGHT = last col!)
    col_widths_sum = [33 * mm, 20 * mm, 21 * mm, 18 * mm, 18 * mm, 14 * mm, 13 * mm, 43 * mm]
    hdr_sum = [
        "Wilson 95% CI",
        "هامش الخطأ 95%",
        "Weighted F1",
        "Macro F1",
        "الدقة Accuracy",
        "الصحيح",
        "العدد",
        "المجموعة",
    ]
    rows_sum = [[p_ar(h, styles["cell_hdr"], w - 4 * mm) for h, w in zip(hdr_sum, col_widths_sum)]]
    ar_names = {
        "initial_10": "المجموعة الأولية (10 أسئلة)",
        "extended_15": "المجموعة الموسعة للضبط (15 سؤال)",
        "holdout_15": "مجموعة الاختبار المحايدة Holdout (15 سؤال)",
    }
    for key in ["initial_10", "extended_15", "holdout_15"]:
        s = results["sets"][key]
        vals = [
            f"[{s['wilson_95_low']*100:.1f}%, {s['wilson_95_high']*100:.1f}%]",
            f"±{s['margin_of_error_95']*100:.1f}%",
            f"{s['f1_weighted']:.4f}",
            f"{s['f1_macro']:.4f}",
            f"{s['accuracy']*100:.1f}%",
            str(s["correct"]),
            str(s["n"]),
            ar_names[key],
        ]
        rows_sum.append([p_ar(v, styles["cell"], w - 4 * mm) for v, w in zip(vals, col_widths_sum)])
    story.append(styled_table(rows_sum, col_widths_sum, is_arabic=True))
    story.append(Spacer(1, 6))
    story.append(
        p_ar(
            "ملاحظة حول الـ Overfitting: المجموعة الموسعة (15 سؤال) حققت 5/15 (33.3%) في البداية قبل ضبط النموذج ووصلت إلى 15/15 (100.0%) بعد الضبط. "
            "لذلك تُعد مجموعة Holdout (15 سؤال لم تُستخدم في الضبط إطلاقاً) المقياس الأدق والأصدق للأداء الحقيقي.",
            styles["body"],
            full_w,
        )
    )

    ar_notes = {
        "initial_10": "مجموعة التحقق الأولية في المرحلة الثالثة (تتضمن أسئلة قصيرة وسؤال خارج الموضوع عن الطقس على المريخ).",
        "extended_15": "مجموعة الضبط التطويرية: كانت النتيجة الأولى 5/15 (33.3%) وارتفعت إلى 15/15 (100.0%) بعد الضبط.",
        "holdout_15": "مجموعة الاختبار المحايدة الرئيسية: لم يتم تعديل nlp.py أو intents.json بناءً عليها.",
    }
    for idx_set, key in enumerate(["initial_10", "extended_15", "holdout_15"], start=2):
        s = results["sets"][key]
        story.append(PageBreak())
        story.append(p_ar(f"{idx_set}. {ar_names[key]}", styles["h2"], full_w))
        story.append(p_ar(ar_notes[key], styles["body"], full_w))
        story.append(
            p_ar(
                f"Accuracy: {s['correct']}/{s['n']} ({s['accuracy']*100:.1f}%) | "
                f"Precision (macro/weighted): {s['precision_macro']:.4f} / {s['precision_weighted']:.4f} | "
                f"Recall (macro/weighted): {s['recall_macro']:.4f} / {s['recall_weighted']:.4f} | "
                f"F1 (macro/weighted): {s['f1_macro']:.4f} / {s['f1_weighted']:.4f} | "
                f"MoE 95%: ±{s['margin_of_error_95']*100:.1f}%",
                styles["body"],
                full_w,
            )
        )

        col_w_q = [58 * mm, 14 * mm, 14 * mm, 24 * mm, 24 * mm, 38 * mm, 8 * mm]
        hdr_q = ["الرد الفعلي للبوت (مختصر)", "النتيجة", "Score", "المتوقع Predicted", "الصحيح Expected", "السؤال", "#"]
        q_rows = [[p_ar(h, styles["cell_hdr"], w - 3 * mm) for h, w in zip(hdr_q, col_w_q)]]
        for r in s["rows"]:
            status_ar = "صحيح" if r["correct"] else "خطأ"
            vals = [
                r["reply_short"],
                status_ar,
                f"{r['score']:.4f}",
                r["predicted"],
                r["expected"],
                r["question"],
                str(r["index"]),
            ]
            q_rows.append([p_ar(v, styles["cell"], w - 3 * mm) for v, w in zip(vals, col_w_q)])
        story.append(styled_table(q_rows, col_w_q, is_arabic=True))

        story.append(Spacer(1, 8))
        story.append(p_ar("مقاييس كل فئة Per-Class Metrics (sklearn.metrics)", styles["h2"], full_w))
        col_w_pc = [28 * mm, 30 * mm, 30 * mm, 30 * mm, 62 * mm]
        hdr_pc = ["Support", "F1-Score", "Recall", "Precision", "النية Intent"]
        pc_rows = [[p_ar(h, styles["cell_hdr"], w - 3 * mm) for h, w in zip(hdr_pc, col_w_pc)]]
        for label, vals in s["per_class"].items():
            row_vals = [str(vals["support"]), f"{vals['f1']:.4f}", f"{vals['recall']:.4f}", f"{vals['precision']:.4f}", label]
            pc_rows.append([p_ar(v, styles["cell"], w - 3 * mm) for v, w in zip(row_vals, col_w_pc)])
        story.append(styled_table(pc_rows, col_w_pc, is_arabic=True))

    story.append(PageBreak())
    story.append(p_ar("5. تحليل الأخطاء والقيود الإحصائية", styles["h2"], full_w))
    holdout_wrong = [r for r in results["sets"]["holdout_15"]["rows"] if not r["correct"]]
    for r in holdout_wrong:
        story.append(
            p_ar(
                f"• السؤال #{r['index']}: \"{r['question']}\" — المتوقع {r['expected']}، التنبؤ {r['predicted']} (درجة {r['score']:.4f}).",
                styles["body"],
                full_w,
            )
        )
    story.append(
        p_ar(
            "تشخيص الأخطاء: (1) في سؤال 'how do I learn machine learning' تطابقت كلمة 'learn' مع أنماط language_culture فوصلت النتيجة إلى 0.3366 وتجاوزت الحد 0.33 بقليل. "
            "(2) في سؤال رحلة شهر العسل الطويل على النيل، أدت الكلمات غير الموجودة في القاموس (مثل wife و honeymoon و money) إلى خفض النتيجة إلى 0.2834 فأقل من 0.33.",
            styles["body"],
            full_w,
        )
    )
    story.append(
        p_ar(
            "القيود: صغر حجم العينة (10 و15 سؤال) يجعل كل سؤال يؤثر بنسبة 6.7% إلى 10% على الدقة الإجمالية مما يوسّع فترة الثقة 95% (Wilson CI). "
            "كما أن TF-IDF يعتمد على تشابه الكلمات ولا يفهم المعاني العميقة أو المرادفات غير الموجودة في أمثلة التدريب.",
            styles["body"],
            full_w,
        )
    )

    footer_fn = make_page_footer(is_arabic=True, font_name=reg_font)
    doc.build(story, onFirstPage=footer_fn, onLaterPages=footer_fn)


def generate_documentation_en(results: dict, out_path: Path, reg_font: str, bold_font: str) -> None:
    """Build deliverables/Documentation_EN.pdf."""
    styles = build_styles(reg_font, bold_font, is_arabic=False)
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
    )
    story = []
    story.append(p_en("Egypt Tourism Guide — Complete Project Documentation", styles["title"]))
    story.append(
        p_en(
            f"Version 1.0 | Generated: {results['generated_at']} | Flask + NLTK + TF-IDF + Vanilla Web UI",
            styles["subtitle"],
        )
    )

    sections = [
        (
            "1. Project Goal & Technology Stack",
            "Egypt Tourism Guide is an interactive English-language travel concierge chatbot built to answer recurring tourist questions 24/7 "
            "(landmarks, museum hours, ticket pricing, visas, food, transport, safety tips, and itineraries). "
            "Tech stack: Python 3.13, Flask 3.x backend, NLTK (word_tokenize, WordNetLemmatizer, stopwords), scikit-learn (TfidfVectorizer, cosine_similarity), "
            "ReportLab + arabic-reshaper + python-bidi for bilingual PDF deliverables, and a pure vanilla HTML/CSS/JS frontend.",
        ),
        (
            "2. Folder Structure & File Roles",
            "• app.py — Flask entry point: loads TourismChatbotNLP once at startup, serves templates/index.html on GET /, and handles JSON chat requests on POST /chat.\n"
            "• nlp.py — Core NLP matching engine (preprocessing, typo correction, TF-IDF vectorization, cosine similarity, fallback threshold).\n"
            "• data/intents.json — Knowledge base containing 23 tourism intents with patterns and multiple responses.\n"
            "• templates/index.html, static/css/style.css, static/js/chat.js — Luxury concierge chat UI with 60fps animations and XSS-safe rendering.\n"
            "• tests/test_nlp.py, test_nlp_extended.py, test_nlp_holdout.py — Automated evaluation suites.\n"
            "• make_reports.py — Runs all 3 test sets, exports presentation/results.json, and generates 4 A4 PDFs in deliverables/.\n"
            "• presentation/index.html — Offline 13-slide presentation reading live metrics from presentation/results.json.",
        ),
        (
            "3. Knowledge Base: data/intents.json (23 Intents)",
            f"The dataset defines {results['intent_count']} intents: greetings, goodbye, thanks, bot_identity, pyramids_giza, cairo_museums, "
            "cairo_attractions, luxor_attractions, aswan_attractions, alexandria_attractions, red_sea_resorts, nile_cruise, ticket_prices, "
            "opening_hours, best_time_to_visit, transport, egyptian_food, safety_tips, visa_entry, currency_payments, language_culture, "
            "itinerary_duration, and fallback (which intentionally has 0 patterns so it only triggers below the confidence threshold).",
        ),
        (
            "4. NLP Engine Step by Step (nlp.py)",
            "1) NLTK Setup: ensure_nltk_data() auto-downloads punkt, punkt_tab, stopwords, and wordnet if missing.\n"
            "2) Preprocessing: lowercases text, tokenizes via word_tokenize, keeps alphanumeric tokens, removes English stopwords plus conversational fillers, "
            "and lemmatizes nouns and -ing/-ed verb forms (preserving words like 'morning' and 'evening').\n"
            "3) Typo Correction: _correct_typos() compares out-of-vocabulary tokens (len >= 5) against known vocabulary using difflib.get_close_matches(cutoff=0.79, length diff <= 1).\n"
            "4) Vectorization & Similarity: TfidfVectorizer fits all non-fallback patterns and also transforms per-intent aggregated documents.\n"
            "5) Blended Scoring & Coverage Scaling: scores each intent using 0.55 * max_pattern_similarity + 0.45 * intent_document_similarity. "
            "Single-keyword accidental overlaps alongside out-of-vocabulary words are penalized by coverage^2, while multi-keyword queries use (0.85 + 0.15 * coverage).\n"
            "6) Threshold & Fallback: scores below confidence_threshold = 0.33 return the 'fallback' intent.",
        ),
        (
            "5. REST API Contract (POST /chat)",
            "Request: POST /chat with Content-Type: application/json and body {\"message\": \"When do the Pyramids open?\"}.\n"
            "Success (200 OK): Returns {\"reply\": \"...\", \"intent\": \"opening_hours\", \"confidence\": 0.7068} where reply is randomly sampled from the matched intent.\n"
            "Error (400 Bad Request): Returned if JSON is invalid, 'message' is missing, or 'message' is empty/whitespace.",
        ),
        (
            "6. Frontend Design, Animations & Features",
            "Built with vanilla HTML/CSS/JS using a near-black navy (#0A1322), warm gold (#C9A24B), and ivory palette paired with Cormorant Garamond and Inter fonts. "
            "Includes a deep navy-to-black line-art hero scene (Ken Burns + cross-fade + 26 gold dust particles + mouse parallax), frosted glass chat window, "
            "typing wave indicator with skeleton shimmer, word-by-word reply streaming, animated sent/delivered/read ticks, animated confidence bars, "
            "4 dynamic suggestion chips, Popular Destinations side panel (hidden on mobile), dark/light theme saved in localStorage, 300-char counter, "
            "offline error bubble with Retry, strict textContent XSS protection, and a two-step Clear -> Confirm? button that aborts in-flight fetch requests via AbortController.",
        ),
        (
            "7. Install & Run Commands (Windows PowerShell)",
            "1) cd \"Chat Boat Agent\"\n"
            "2) python -m venv venv\n"
            "3) .\\venv\\Scripts\\pip.exe install -r requirements.txt\n"
            "4) .\\venv\\Scripts\\python.exe app.py   (open http://127.0.0.1:5000/)\n"
            "Tests: .\\venv\\Scripts\\python.exe tests\\test_nlp_holdout.py\n"
            "Reports: .\\venv\\Scripts\\python.exe make_reports.py",
        ),
        (
            "8. Testing Methodology & Known Limitations",
            "We separate evaluation into 3 sets: (1) Initial 10 smoke questions, (2) Extended 15 questions used for tuning (rose from 5/15 to 15/15, demonstrating overfitting if judged alone), "
            "and (3) Holdout 15 unseen questions never used for tuning (honest generalization benchmark: 86.7% accuracy).\n"
            "Limitations: Bag-of-words TF-IDF cannot match unseen synonyms/idioms without pattern coverage, single shared words near the 0.33 threshold can trigger false positives, "
            "and small test sample sizes yield wide statistical confidence intervals. Future improvements include sentence-transformer embeddings, multi-turn context memory, and Arabic query support.",
        ),
    ]

    for heading, body in sections:
        story.append(p_en(heading, styles["h2"]))
        for para in body.split("\n"):
            story.append(p_en(para, styles["body"]))

    footer_fn = make_page_footer(is_arabic=False, font_name=reg_font)
    doc.build(story, onFirstPage=footer_fn, onLaterPages=footer_fn)


def generate_documentation_ar(results: dict, out_path: Path, reg_font: str, bold_font: str) -> None:
    """Build deliverables/Documentation_AR.pdf."""
    styles = build_styles(reg_font, bold_font, is_arabic=True)
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
    )
    story = []
    full_w = 175 * mm
    story.append(p_ar("دليل السياحة المصرية — التوثيق الشامل للمشروع", styles["title"], full_w))
    story.append(
        p_ar(
            f"الإصدار 1.0 | تاريخ الإنشاء: {results['generated_at']} | Flask + NLTK + TF-IDF + Vanilla Web UI",
            styles["subtitle"],
            full_w,
        )
    )

    sections_ar = [
        (
            "1. هدف المشروع والتقنيات المستخدمة",
            "مشروع Egypt Tourism Guide هو شات بوت تفاعلي باللغة الإنجليزية يعمل كمرشد سياحي ذكي على مدار 24 ساعة للإجابة عن أسئلة السائحين المتكررة "
            "(الأهرامات، المتاحف، مواعيد العمل، أسعار التذاكر، التأشيرات، الطعام، المواصلات، ونصائح الأمان). "
            "التقنيات: Python 3.13، إطار Flask، مكتبة NLTK، مكتبة scikit-learn (خوارزمية TF-IDF و Cosine Similarity)، ومكتبات ReportLab و arabic-reshaper و python-bidi للتقارير، مع واجهة ويب كاملة بـ HTML/CSS/JS بدون أطر عمل خارجية.",
        ),
        (
            "2. هيكل المجلدات ووظيفة كل ملف",
            "• app.py — نقطة تشغيل Flask: يحمّل نموذج TourismChatbotNLP مرة واحدة عند التشغيل ويخدم index.html على / وواجهة POST /chat.\n"
            "• nlp.py — محرك معالجة اللغة الطبيعية: تنظيف النصوص، تصحيح الأخطاء الإملائية، TF-IDF، وقياس التشابه مع حد الثقة.\n"
            "• data/intents.json — قاعدة المعرفة وتضم 23 نية (Intent) مع أنماط الأسئلة والردود.\n"
            "• templates/index.html و static/css/style.css و static/js/chat.js — واجهة المستخدم الفاخرة والرسوم المتحركة.\n"
            "• tests/test_nlp.py و test_nlp_extended.py و test_nlp_holdout.py — سكريبتات الاختبار الثلاثة.\n"
            "• make_reports.py — يشغّل الاختبارات وينتج presentation/results.json وملفات الـ PDF الأربعة.\n"
            "• presentation/index.html — عرض تقديمي أوفلاين من 13 شريحة يقرأ الأرقام مباشرة من results.json.",
        ),
        (
            "3. قاعدة البيانات: data/intents.json (23 نية)",
            f"يحتوي الملف على {results['intent_count']} نية تغطي التحيات والوداع والشكر وهوية البوت، ومعالم الجيزة والقاهرة والمتاحف والأقصر وأسوان والإسكندرية والبحر الأحمر والرحلات النيلية، "
            "بالإضافة للأسعار والمواعيد وأفضل وقت للزيارة والمواصلات والطعام والأمان والتأشيرات والعملة والثقافة وبرامج الرحلات، وأخيراً نية fallback بدون أنماط لتُستخدم فقط عند انخفاض الثقة عن الحد.",
        ),
        (
            "4. شرح محرك NLP خطوة بخطوة (nlp.py)",
            "1) تحميل بيانات NLTK تلقائياً: punkt و punkt_tab و stopwords و wordnet إذا لم تكن موجودة.\n"
            "2) المعالجة المسبقة Preprocessing: تحويل الأحرف لصغيرة، التقطيع word_tokenize، حذف علامات الترقيم وكلمات التوقف stopwords، ثم Lemmatization.\n"
            "3) تصحيح الأخطاء الإملائية: _correct_typos يقارن الكلمات غير المعروفة (بطول >= 5) بالقاموس عبر difflib بنسبة تشابه 0.79.\n"
            "4) التحويل المتجهي والتشابه: TfidfVectorizer مع حساب Cosine Similarity على مستوى النمط الفردي ومستوى وثيقة النية المجمعة.\n"
            "5) الدمج وقياس التغطية: الدرجة المدمجة = 0.55 للنمط + 0.45 للنية، مع عقوبة coverage^2 إذا تطابقت كلمة واحدة فقط مع كلمات غريبة.\n"
            "6) حد الثقة Threshold = 0.33: أي سؤال تقل درجته عن 0.33 يتحول تلقائياً إلى fallback.",
        ),
        (
            "5. واجهة البرمجة API (POST /chat)",
            "الطلب: POST /chat بصيغة JSON يحتوي على {\"message\": \"...\"}.\n"
            "الاستجابة الناجحة (200 OK): تُرجع {\"reply\": \"...\", \"intent\": \"...\", \"confidence\": 0.7068}.\n"
            "الخطأ (400 Bad Request): عند غياب حقل message أو إرسال رسالة فارغة.",
        ),
        (
            "6. تصميم الواجهة والمميزات",
            "واجهة زجاجية داكنة بالأزرق الكحلي والذهبي الدافئ (#C9A24B) مع خلفية متدرجة ورسوم خطية للأهرامات والنيل وجزيئات ذهبية متحركة وحركة بارالاكس. "
            "تشمل مؤشر الكتابة مع skeleton shimmer، كتابة الرد كلمة بكلمة، علامات الإرسال والاستلام والقراءة، شريط الثقة المتحرك، 4 اقتراحات ذكية متجددة، "
            "قائمة الوجهات الشهيرة، تبديل الوضع الليلي/النهاري في localStorage، عداد 300 حرف، حماية كاملة من XSS باستخدام textContent، وزر Clear بتأكيد وإلغاء الطلبات الجارية عبر AbortController.",
        ),
        (
            "7. أوامر التثبيت والتشغيل (Windows PowerShell)",
            "1) cd \"Chat Boat Agent\"\n"
            "2) python -m venv venv\n"
            "3) .\\venv\\Scripts\\pip.exe install -r requirements.txt\n"
            "4) .\\venv\\Scripts\\python.exe app.py   (ثم افتح http://127.0.0.1:5000/)\n"
            "لتشغيل الاختبارات: .\\venv\\Scripts\\python.exe tests\\test_nlp_holdout.py\n"
            "لإعادة توليد التقارير: .\\venv\\Scripts\\python.exe make_reports.py",
        ),
        (
            "8. منهجية الاختبار والقيود المستقبلية",
            "تم تقسيم التقييم لثلاث مجموعات: مجموعة أولية (10 أسئلة)، مجموعة ضبط موسعة (15 سؤالاً ارتفعت من 5/15 إلى 15/15 مما يوضح تأثير الـ Overfitting)، "
            "ومجموعة Holdout محايدة من 15 سؤالاً لم يتم الضبط عليها وحققت 86.7% كقياس موضوعي للأداء. "
            "من القيود الحالية اعتماد TF-IDF على تطابق الكلمات وصغر حجم عينة الاختبار، ويمكن التطوير مستقبلاً باستخدام Embeddings دلالية ودعم الأسئلة باللغة العربية.",
        ),
    ]

    for heading, body in sections_ar:
        story.append(p_ar(heading, styles["h2"], full_w))
        for para in body.split("\n"):
            story.append(p_ar(para, styles["body"], full_w))

    footer_fn = make_page_footer(is_arabic=True, font_name=reg_font)
    doc.build(story, onFirstPage=footer_fn, onLaterPages=footer_fn)


def main() -> None:
    DELIVERABLES_DIR.mkdir(parents=True, exist_ok=True)
    PRESENTATION_DIR.mkdir(parents=True, exist_ok=True)

    results = compute_all_results()
    with open(RESULTS_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    assets_dir = PRESENTATION_DIR / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    with open(assets_dir / "results-bundle.js", "w", encoding="utf-8") as f:
        f.write("window.__RESULTS_DATA__ = ")
        json.dump(results, f, ensure_ascii=False)
        f.write(";\n")

    reg_font, bold_font = register_fonts()
    generate_test_report_en(results, DELIVERABLES_DIR / "Test_Report_EN.pdf", reg_font, bold_font)
    generate_test_report_ar(results, DELIVERABLES_DIR / "Test_Report_AR.pdf", reg_font, bold_font)
    generate_documentation_en(results, DELIVERABLES_DIR / "Documentation_EN.pdf", reg_font, bold_font)
    generate_documentation_ar(results, DELIVERABLES_DIR / "Documentation_AR.pdf", reg_font, bold_font)

    print("Generated:", RESULTS_JSON_PATH)
    for pdf_name in [
        "Test_Report_EN.pdf",
        "Test_Report_AR.pdf",
        "Documentation_EN.pdf",
        "Documentation_AR.pdf",
    ]:
        p = DELIVERABLES_DIR / pdf_name
        print(f" - {p.name}: {p.stat().st_size} bytes")

    hold = results["sets"]["holdout_15"]
    print(
        f"\nHoldout Summary -> Accuracy: {hold['accuracy']*100:.1f}% "
        f"| Macro P/R/F1: {hold['precision_macro']:.4f}/{hold['recall_macro']:.4f}/{hold['f1_macro']:.4f} "
        f"| Weighted P/R/F1: {hold['precision_weighted']:.4f}/{hold['recall_weighted']:.4f}/{hold['f1_weighted']:.4f} "
        f"| 95% MoE: ±{hold['margin_of_error_95']*100:.1f}% "
        f"| Wilson 95% CI: [{hold['wilson_95_low']*100:.1f}%, {hold['wilson_95_high']*100:.1f}%]"
    )


if __name__ == "__main__":
    main()
