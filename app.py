from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path

import streamlit as st

from modules.export_formatter import make_csv, make_json, to_user_friendly_records


# -----------------------------------------------------------------------------
# Page configuration and visual identity
# -----------------------------------------------------------------------------
# st.set_page_config(
#     page_title="TIB BAYAAN AI | Understand your medical report",
#     page_icon="🩺",
#     layout="wide",
#     initial_sidebar_state="collapsed",
# )

st.set_page_config(
    page_title="TIB BAYAAN AI | Understand your medical report",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Custom large header inside the app
st.markdown(
    """
    <div style="display: flex; align-items: center; gap: 15px; padding-bottom: 20px;">
        <span style="font-size: 60px;">🩺</span>
        <div>
            <h1 style="margin: 0; font-size: 48px; line-height: 1.1;">TIB BAYAAN AI</h1>
            <p style="margin: 0; font-size: 22px; color: gray;">Understand your medical report</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


ROOT = Path(__file__).resolve().parent
MAX_FILE_MB = 15
MAX_PDF_PAGES = 5


# -----------------------------------------------------------------------------
# Lazy-loaded backend resources
# -----------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def get_retriever():
    from modules.knowledge_retriever import MedicalKnowledgeRetriever

    return MedicalKnowledgeRetriever()


def reset_analysis():
    st.session_state.pop("tib_analysis", None)
    st.session_state.pop("tib_analysis_error", None)
    st.session_state.pop("tib_chat_history", None)
    # Consent applies to a particular upload/mode, not future documents.
    st.session_state["tib_consent"] = False
    st.session_state["tib_prescription_consent"] = False


def extract_uploaded_document(uploaded_file):
    """OCR an image or up to five PDF pages using the existing OCR module."""
    import pymupdf

    from modules.ocr_engine import extract_text

    raw_bytes = uploaded_file.getvalue()
    suffix = Path(uploaded_file.name).suffix.lower()
    text_items = []
    preview_bytes = None

    with tempfile.TemporaryDirectory(prefix="tibbayaan_") as temp_dir:
        image_paths = []

        if suffix == ".pdf":
            pdf = pymupdf.open(stream=raw_bytes, filetype="pdf")
            try:
                if len(pdf) == 0:
                    raise ValueError("The PDF does not contain any pages.")
                if len(pdf) > MAX_PDF_PAGES:
                    raise ValueError(
                        f"This first version supports up to {MAX_PDF_PAGES} PDF pages. "
                        "Please upload the pages containing the medicine names and directions, or the laboratory results you want read."
                    )

                for page_number, page in enumerate(pdf):
                    pixmap = page.get_pixmap(
                        matrix=pymupdf.Matrix(2, 2),
                        alpha=False,
                    )
                    png_bytes = pixmap.tobytes("png")
                    if page_number == 0:
                        preview_bytes = png_bytes

                    image_path = Path(temp_dir) / f"page_{page_number + 1}.png"
                    pixmap.save(str(image_path))
                    image_paths.append(str(image_path))
            finally:
                pdf.close()

        elif suffix in {".png", ".jpg", ".jpeg"}:
            from PIL import Image

            image_path = Path(temp_dir) / f"uploaded{suffix}"
            image_path.write_bytes(raw_bytes)

            # Validate that the bytes are a decodable image before OCR.
            with Image.open(image_path) as image:
                image.verify()

            preview_bytes = raw_bytes
            image_paths.append(str(image_path))

        else:
            raise ValueError("Please upload a JPG, PNG or PDF file.")

        for page_index, image_path in enumerate(image_paths, start=1):
            st.write(f"Reading page {page_index} of {len(image_paths)}…")
            page_items = extract_text(image_path)
            if page_items:
                text_items.extend(page_items)

    if not text_items:
        raise ValueError(
            "We could not read any text. Try a sharper, well-lit image "
            "with the whole report visible."
        )

    return text_items, preview_bytes


def build_explanation_question(records):
    """Create an instruction limited to the CBC values found in this upload."""
    test_names = ", ".join(
        str(item.get("Test", "")) for item in records if item.get("Test")
    )
    return (
        "Write one short paragraph explaining ONLY this uploaded CBC report. "
        "Use the extracted test results, the reference ranges printed on this "
        "report, and retrieved educational references relevant to these tests. "
        "Do not discuss tests that are not listed. Do not diagnose or recommend "
        "treatment. Keep it understandable for a person without medical training. "
        f"Tests found in this upload: {test_names}."
    )


def retrieve_references(records):
    """Retrieve educational passages for tests actually detected in this upload."""
    retriever = get_retriever()
    test_names = list(dict.fromkeys(
        str(item.get("Test", "")).strip()
        for item in records
        if item.get("Test")
    ))
    if not test_names:
        return []

    query = (
        "Educational meaning and purpose of only these CBC tests present in "
        "the uploaded report: " + "; ".join(test_names) + ". "
        "Explain these test names and the meaning of their printed laboratory "
        "reference ranges. Do not include unrelated CBC tests."
    )
    return retriever.search(query, top_k=5)


def run_prescription_analysis(uploaded_file, language):
    """Read a printed prescription and match only exact generic formulations."""
    from modules.prescription_analyzer import analyze_prescription

    progress = st.progress(0, text="Preparing your prescription…")
    text_items, preview_bytes = extract_uploaded_document(uploaded_file)
    progress.progress(55, text="Reading printed medicine names and directions…")

    medicines = analyze_prescription(text_items, language=language)
    progress.progress(100, text="Prescription reading is ready.")

    return {
        "document_type": "prescription",
        "file_name": uploaded_file.name,
        "language": language,
        "preview": preview_bytes,
        "ocr_items": text_items,
        "medicines": medicines,
    }


def run_full_analysis(uploaded_file, language, document_type="CBC report"):
    """Route one upload through the selected supported document workflow."""
    if document_type == "Printed prescription":
        return run_prescription_analysis(uploaded_file, language)

    from modules.report_parser import parse_cbc_results
    from modules.result_validator import add_range_comparison
    from modules.explanation_engine import generate_explanation

    progress = st.progress(0, text="Preparing your report…")

    text_items, preview_bytes = extract_uploaded_document(uploaded_file)
    progress.progress(30, text="Reading the report is complete. Organizing CBC results…")

    parsed = parse_cbc_results(text_items)
    from modules.report_type_detector import detect_other_report_type
    likely_type = detect_other_report_type(text_items)

    if likely_type:
        detail = (
            "This document appears to include a "
            f"{likely_type} section. " if parsed else
            f"This document appears to be a {likely_type}. "
        )
        raise ValueError(
            detail
            + "TIB BAYAAN AI currently supports printed CBC reports only. "
            "We have not interpreted this non-CBC section. Please upload a "
            "CBC-only report. Support for other lab report types is planned "
            "for a later update."
        )

    if not parsed:
        raise ValueError(
            "We could read text from this document, but could not identify a "
            "supported CBC report. This version currently supports printed CBC "
            "reports only. No medical interpretation was generated."
        )

    validated = add_range_comparison(parsed)
    progress.progress(48, text="Finding trusted educational information…")

    references = retrieve_references(validated)
    if not references:
        raise ValueError(
            "The report was read, but no supporting educational references "
            "were retrieved. Please try again later."
        )

    progress.progress(68, text="Preparing your explanation…")

    explanation = generate_explanation(
        question=build_explanation_question(validated),
        retrieved_passages=references,
        language=language,
        report_results=validated,
    )

    progress.progress(100, text="Your report has been processed.")

    return {
        "document_type": "CBC report",
        "file_name": uploaded_file.name,
        "language": language,
        "preview": preview_bytes,
        "ocr_items": text_items,
        "results": validated,
        "references": references,
        "explanation": explanation,
    }


def render_prescription_results(analysis):
    """Show an easy-to-read prescription summary, one table, and one final warning."""
    medicines = analysis.get("medicines", [])
    st.markdown(
        '<div class="section-kicker">Prescription reading</div>'
        '<div class="section-title">Your prescription, explained simply</div>'
        '<div class="section-copy">We have listed the medicine details that could be read and matched. '
        'Possible meanings of common printed short forms are shown for understanding.</div>',
        unsafe_allow_html=True,
    )

    matched = sum(
        item.get("Identification status") in {
            "Exact product/formulation reference matched",
            "Generic formulation reference matched",
        }
        for item in medicines
    )
    unmatched = max(0, len(medicines) - matched)
    if medicines:
        summary = (
            f"We read {len(medicines)} possible medicine entr{'y' if len(medicines) == 1 else 'ies'} "
            f"from this prescription. {matched} had an exact match in the available medicine references, "
            f"and {unmatched} need a pharmacist or prescriber to confirm. "
            "The table below shows what was read, possible shorthand meanings and official product information "
            "when an exact match was available."
        )
    else:
        summary = (
            "We could not separate any medicine entry confidently from this document. "
            "Try a clearer, well-lit photo of a printed prescription, or ask a pharmacist to read it."
        )

    with st.container(border=True):
        st.markdown("**Prescription summary**")
        st.write(summary)

    if medicines:
        display_rows = []
        for item in medicines:
            medicine_name = item.get("Medicine read from prescription", "Medicine not confidently read")
            strength = item.get("Strength read", "")
            form = item.get("Form read", "")
            medicine_label = " ".join(
                part for part in [medicine_name, strength, form] 
                if part and part != "Not confidently read"
            )
            directions = item.get("Directions written on prescription", "Not confidently read")
            shorthand = item.get("Possible meaning of short forms", "No common short form detected")
            if shorthand == "No recognized common short forms found.":
                shorthand = "No common short form detected"

            display_rows.append({
                "Medicine": medicine_label,
                "What it is generally used for": item.get(
                    "General use from official information",
                    "No matching official product information was found. Ask a pharmacist to confirm."
                ),
                "Directions written by doctor": directions,
                "Short forms in simple words": shorthand,
            })

        st.markdown(
            '<div class="section-kicker">Medicine details</div>'
            '<div class="section-title">What each medicine entry says</div>'
            '<div class="section-copy">Only medicines we could separate from the uploaded prescription are shown. Read the directions against the original prescription.</div>',
            unsafe_allow_html=True,
        )
        st.dataframe(
            display_rows,
            width="stretch",
            hide_index=True,
            column_config={
                "Medicine": st.column_config.TextColumn("Medicine", width="medium"),
                "What it is generally used for": st.column_config.TextColumn("What it is generally used for", width="large"),
                "Directions written by doctor": st.column_config.TextColumn("Directions written by doctor", width="large"),
                "Short forms in simple words": st.column_config.TextColumn("Short forms in simple words", width="large"),
            },
        )

        # Download only the four patient-facing columns shown above.
        export_rows = display_rows
        csv_buffer = io.StringIO()
        writer = csv.DictWriter(csv_buffer, fieldnames=list(export_rows[0].keys()))
        writer.writeheader()
        writer.writerows(export_rows)
        json_data = json.dumps({
            "document": "printed prescription",
            "summary": summary,
            "medicines": export_rows,
        }, ensure_ascii=False, indent=2)

        dl1, dl2 = st.columns(2)
        dl1.download_button(
            "↓ Download medicine summary (CSV)",
            data=csv_buffer.getvalue(),
            file_name="tibbayaan_prescription_summary.csv",
            mime="text/csv",
            width="stretch",
            help="A simple table of the medicine details read from this prescription.",
        )
        dl2.download_button(
            "↓ Download medicine summary (JSON)",
            data=json_data,
            file_name="tibbayaan_prescription_summary.json",
            mime="application/json",
            width="stretch",
        )

        source_links = []
        seen_sources = set()
        for item in medicines:
            url = item.get("Source URL", "")
            if url and url not in seen_sources:
                source_links.append((item.get("Source title", "DRAP product information"), url))
                seen_sources.add(url)
        with st.expander("Official medicine information sources"):
            if source_links:
                for title, url in source_links:
                    st.markdown(f"- [{title}]({url})")
            else:
                st.write("No exact product leaflet was matched in the local catalogue.")
            st.markdown(
                "[Search the DRAP Registered Drugs Index](https://eapp.dra.gov.pk/WebProductIndex.php)"
            )

    if analysis.get("preview"):
        with st.expander("View the original prescription"):
            st.image(analysis["preview"], caption=analysis["file_name"], width="stretch")

    with st.expander("View text read from the prescription"):
        st.text("\n".join(item.get("text", "") for item in analysis.get("ocr_items", [])))

    # Exactly one medical-safety warning, placed at the end of this section.
    st.warning(
        "Please confirm every medicine name, strength, dosage form and written direction "
        "with your pharmacist or prescribing doctor before using the medicine. Short-form "
        "meanings are possibilities only; abbreviations can be ambiguous. This app does not "
        "calculate, recommend or change doses. The current OCR works with printed text; "
        "handwritten prescriptions are not reliably supported."
    )

def retrieve_followup_references(question, records):
    """Search references using the question plus only test names in this report."""
    retriever = get_retriever()
    report_tests = ", ".join(
        str(item.get("Test", "")).strip()
        for item in (records or [])
        if item.get("Test")
    )
    query = (
        "Follow-up about this uploaded CBC report. Only these report tests: "
        f"{report_tests}. User question: {question}"
    )
    return retriever.search(query, top_k=5)


def confidence_number(value):
    try:
        text = str(value).strip().replace("%", "")
        score = float(text)
        return score * 100 if score <= 1 else score
    except (TypeError, ValueError):
        return None


def inject_styles():
    import base64
    hero_path = ROOT / "assets" / "medical-hero.png"
    hero_b64 = ""
    if hero_path.exists():
        hero_b64 = base64.b64encode(hero_path.read_bytes()).decode("ascii")

    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@400;500;600;700;800&display=swap');
    :root { --ink:#183B3A; --muted:#6B7E7C; --teal:#167D72; --mint:#EAF6F2; --line:#E2ECE8; }
    html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
    .stApp { background:#F6F9F8; color:var(--ink); }
    [data-testid="stHeader"] { background:rgba(246,249,248,.92); }
    [data-testid="stMainBlockContainer"] { max-width:1240px; padding-top:1.25rem; padding-bottom:4rem; }
    #MainMenu, footer { visibility:hidden; }
    .brandbar { display:flex; align-items:center; justify-content:space-between; padding:8px 2px 22px; }
    .brand { display:flex; align-items:center; gap:11px; color:#173D39; font-weight:800; letter-spacing:.11em; font-size:15px; }
    .brandmark { width:39px; height:39px; display:grid; place-items:center; border-radius:13px; color:white; background:linear-gradient(145deg,#1C9B87,#11665F); font-size:20px; box-shadow:0 7px 18px #167d7226; }
    .navhint { color:#71827F; font-size:13px; font-weight:600; }
    .hero { background:linear-gradient(110deg,#E9F6F1 0%,#F3FAF7 55%,#E4F2EE 100%); border:1px solid #DDEDE7; border-radius:26px; padding:34px 36px; overflow:hidden; position:relative; }
    .eyebrow { color:#167D72; font-size:11px; font-weight:800; letter-spacing:.16em; text-transform:uppercase; margin-bottom:13px; }
    .hero-title { font-family:'Manrope',sans-serif; color:#153B37; font-size:clamp(30px,4vw,48px); line-height:1.12; font-weight:800; letter-spacing:-.045em; margin:0 0 14px; }
    .hero-copy { color:#5E7771; font-size:15px; line-height:1.7; max-width:480px; margin:0 0 20px; }
    .trustline { display:flex; flex-wrap:wrap; gap:16px; color:#4C7169; font-size:12px; font-weight:600; margin-top:18px; }
    .trustline span:before { content:'✓'; color:#168A77; font-weight:900; margin-right:6px; }
    .hero-image img { border-radius:19px; box-shadow:0 16px 40px #214c4220; object-fit:cover; }
    .section-kicker { color:#168274; text-transform:uppercase; letter-spacing:.14em; font-size:10px; font-weight:800; margin-bottom:7px; }
    .section-title { color:#183B3A; font-family:'Manrope',sans-serif; font-size:24px; font-weight:800; letter-spacing:-.035em; margin:0 0 5px; }
    .section-copy { color:#71827F; font-size:13px; margin:0 0 17px; }
    .step-card { background:white; border:1px solid var(--line); border-radius:17px; padding:17px 18px; min-height:112px; }
    .step-num { display:inline-grid; place-items:center; width:27px; height:27px; border-radius:9px; background:#EAF6F2; color:#167D72; font-size:12px; font-weight:800; margin-bottom:10px; }
    .step-title { font-size:14px; font-weight:800; color:#204440; margin-bottom:4px; }
    .step-desc { font-size:12px; color:#7A8C88; line-height:1.5; }
    .upload-panel { background:white; border:1px solid var(--line); border-radius:20px; padding:22px; box-shadow:0 8px 26px #1a55440a; }
    .result-card { background:white; border:1px solid var(--line); border-radius:16px; padding:17px 18px; }
    .result-label { color:#71827F; font-size:12px; font-weight:600; }
    .result-value { color:#193E39; font-size:26px; font-weight:800; font-family:'Manrope',sans-serif; margin:6px 0; }
    .result-note { font-size:11px; font-weight:700; }
    .normal { color:#16866F; } .lowhigh { color:#B7791F; } .review { color:#64748B; }
    .soft-note { background:#F0F7F4; border:1px solid #DDECE5; border-radius:14px; padding:13px 15px; color:#56716A; font-size:12px; line-height:1.6; }
    div.stButton > button[kind="primary"] { background:linear-gradient(135deg,#168878,#11665F); color:white; border:0; border-radius:12px; padding:.72rem 1.2rem; font-weight:800; box-shadow:0 7px 16px #167d7224; }
    div.stButton > button[kind="primary"]:hover { background:#105F58; border:0; color:white; }
    div.stButton > button { border-radius:11px; }
    [data-testid="stFileUploader"] { background:#F8FCFA; border:1.5px dashed #A8CEC0; border-radius:15px; padding:12px; }
    [data-testid="stFileUploader"] section { border:0; }
    [data-testid="stMetric"] { background:white; border:1px solid var(--line); border-radius:14px; padding:13px 15px; }
    [data-testid="stMetricLabel"] { color:#71827F; }
    [data-testid="stMetricValue"] { color:#183B3A; }
    [data-testid="stChatMessage"] { background:white; border:1px solid var(--line); border-radius:15px; }
    [data-testid="stExpander"] { background:white; border:1px solid var(--line); border-radius:13px; }
    .footer-note { text-align:center; color:#84938F; font-size:11px; padding:24px 0 0; }
    @media(max-width:700px) {
      [data-testid="stMainBlockContainer"] { padding-left:1rem; padding-right:1rem; }
      .hero { padding:24px 20px; border-radius:19px; }
      .hero-title { font-size:31px; }
      .brandbar { padding-bottom:15px; }
      .navhint { display:none; }
    }
    </style>
    """, unsafe_allow_html=True)


# def render_brandbar():
#     st.markdown("""
#     <div class="brandbar">
#       <div class="brand"><div class="brandmark">✚</div><span>TIB BAYAAN <span style="color:#168878">AI</span></span></div>
#       <div class="navhint">CBC REPORT EXPLAINER&nbsp;&nbsp; · &nbsp;&nbsp;ENGLISH / اردو / ROMAN URDU</div>
#     </div>
#     """, unsafe_allow_html=True)


def render_steps():
    cols = st.columns(3, gap="medium")
    steps = [
        ("01", "Upload your document", "Choose a clear photo or PDF of a printed CBC report or prescription."),
        ("02", "We read the document", "We extract CBC results or visible medicine details and directions."),
        ("03", "Understand it simply", "Get a plain-language explanation and ask follow-up questions."),
    ]
    for col, (num, title, desc) in zip(cols, steps):
        with col:
            st.markdown(
                f'<div class="step-card"><div class="step-num">{num}</div>'
                f'<div class="step-title">{title}</div><div class="step-desc">{desc}</div></div>',
                unsafe_allow_html=True,
            )


def render_results(analysis):
    results = analysis["results"]
    explanation = analysis["explanation"]
    references = analysis["references"]

    within = sum(
        item.get("Printed-range comparison") == "Within printed range"
        for item in results
    )
    below = sum(
        item.get("Printed-range comparison") == "Below printed range"
        for item in results
    )
    above = sum(
        item.get("Printed-range comparison") == "Above printed range"
        for item in results
    )
    uncertain = sum(
        (confidence_number(item.get("OCR confidence")) is None)
        or (confidence_number(item.get("OCR confidence")) < 90)
        or item.get("Reference range") == "Not detected"
        for item in results
    )

    st.markdown(
        '<div class="section-kicker">Your results</div>'
        '<div class="section-title">Your report at a glance</div>'
        '<div class="section-copy">Here is what we could read from your uploaded report.</div>',
        unsafe_allow_html=True,
    )
    metric_cols = st.columns(4)
    metric_cols[0].metric("Results found", len(results))
    metric_cols[1].metric("Within lab range", within)
    metric_cols[2].metric("Outside lab range", below + above)
    metric_cols[3].metric("Need checking", uncertain)

    st.markdown(
        '<div class="soft-note">These are comparisons with the ranges printed '
        'by your laboratory, not medical diagnoses. Please check the extracted '
        'values against your original report.</div>',
        unsafe_allow_html=True,
    )
    st.write("")

    if analysis.get("preview"):
        with st.expander("View original uploaded report", expanded=False):
            st.image(
                analysis["preview"],
                caption=analysis["file_name"],
                width="stretch",
            )

    st.markdown(
        '<div class="section-kicker">Extracted information</div>'
        '<div class="section-title">Your CBC results</div>'
        '<div class="section-copy">We have removed technical OCR details. '
        'Please compare the values with your original report.</div>',
        unsafe_allow_html=True,
    )

    friendly_results = to_user_friendly_records(results)
    st.dataframe(
        friendly_results,
        width="stretch",
        hide_index=True,
        column_config={
            "Test name": st.column_config.TextColumn("Test name"),
            "Your result": st.column_config.TextColumn("Your result"),
            "Lab's reference range": st.column_config.TextColumn(
                "Lab's reference range"
            ),
            "What this means": st.column_config.TextColumn("What this means"),
        },
    )

    csv_data = make_csv(results)
    json_data = make_json(
        results,
        summary=explanation.get("summary") or explanation.get("simple_explanation", ""),
    )
    dl1, dl2 = st.columns(2)
    dl1.download_button(
        "↓  Download easy-to-read CSV",
        data=csv_data,
        file_name="tibbayaan_my_report.csv",
        mime="text/csv",
        width="stretch",
        help="A simple table that can be opened in Excel or other spreadsheet apps.",
    )
    dl2.download_button(
        "↓  Download easy-to-read JSON",
        data=json_data,
        file_name="tibbayaan_my_report.json",
        mime="application/json",
        width="stretch",
        help="A simple digital copy of your report results and summary.",
    )

    with st.expander("View the original text read from your report"):
        st.text("\n".join(item.get("text", "") for item in analysis["ocr_items"]))

    with st.expander("Educational information sources"):
        st.caption(
            "These sources provide general educational information. "
            "The knowledge base is limited and requires clinical review."
        )
        seen = set()
        for source in references:
            url = source.get("source_url", "")
            if url and url not in seen:
                seen.add(url)
                st.markdown(
                    f"- [{source.get('source_title', 'Reference')}]({url})"
                )

    # The report-specific AI summary is intentionally the final result section.
    summary = explanation.get("summary") or explanation.get("simple_explanation", "")
    st.markdown(
        '<div class="section-kicker">Your report, in simple words</div>'
        '<div class="section-title">A short explanation just for this report</div>',
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        st.write(summary)
        # st.caption(
        #     "Educational information only. This summary is not a diagnosis "
        #     "or a substitute for advice from a qualified healthcare professional."
        # )

    # Optional follow-ups remain tied to this specific uploaded report.
    st.markdown(
        '<div class="section-kicker">Optional help</div>'
        '<div class="section-title">Have another question? (Optional)</div>'
        '<div class="section-copy">Ask about a result or test name in this same report. '
        'The answer will use the report above and relevant educational sources.</div>',
        unsafe_allow_html=True,
    )

    if "tib_chat_history" not in st.session_state:
        st.session_state["tib_chat_history"] = []

    for message in st.session_state["tib_chat_history"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("sources"):
                with st.expander("Sources for this answer"):
                    for source in message["sources"]:
                        st.markdown(
                            f"- [{source.get('source_title', 'Reference')}]"
                            f"({source.get('source_url', '')})"
                        )

    followup_question = st.chat_input(
        "For example: What does this platelet result mean?",
        key="tib_report_followup",
    )

    if followup_question:
        st.session_state["tib_chat_history"].append({
            "role": "user",
            "content": followup_question,
        })
        with st.chat_message("user"):
            st.markdown(followup_question)

        try:
            from modules.explanation_engine import generate_followup_answer

            with st.chat_message("assistant"):
                with st.spinner("Checking your report and trusted references…"):
                    followup_refs = retrieve_followup_references(
                        followup_question,
                        results,
                    )
                    prior_history = st.session_state["tib_chat_history"][:-1]
                    if not followup_refs:
                        answer_text = (
                            "I could not find enough supporting information to answer "
                            "that question reliably from this report. Please ask about "
                            "one of the test names or values shown above."
                        )
                    else:
                        answer_text = generate_followup_answer(
                            question=followup_question,
                            retrieved_passages=followup_refs,
                            language=analysis["language"],
                            report_results=results,
                            conversation_history=prior_history,
                        )
                st.markdown(answer_text)
                if followup_refs:
                    with st.expander("Sources for this answer"):
                        seen_urls = set()
                        for source in followup_refs:
                            source_url = source.get("source_url", "")
                            if source_url and source_url not in seen_urls:
                                seen_urls.add(source_url)
                                st.markdown(
                                    f"- [{source.get('source_title', 'Reference')}]"
                                    f"({source_url})"
                                )
            st.session_state["tib_chat_history"].append({
                "role": "assistant",
                "content": answer_text,
                "sources": followup_refs,
            })
        except Exception as exc:
            st.error(f"Could not answer that question: {exc}")
            st.session_state["tib_chat_history"].append({
                "role": "assistant",
                "content": "I couldn't answer that just now. Please try again or ask about a specific result in this report.",
                "sources": [],
            })


# -----------------------------------------------------------------------------
# Website-style 
# -----------------------------------------------------------------------------

inject_styles()
# render_brandbar()

hero_col, image_col = st.columns([1.05, 0.95], gap="large", vertical_alignment="center")
with hero_col:
    st.markdown("""
    # <div class="eyebrow">A clearer way to understand medical documents</div>
    <div class="hero-title">Your report.<br>In words you understand.</div>
    <div class="hero-copy">Medical reports can feel confusing. Upload a printed CBC report or prescription. Tib Bayan AI reads the document and explains supported information in simple language.</div>
    <div class="trustline"><span>Simple explanations</span><span>Three languages</span><span>Easy to use</span></div>
    """, unsafe_allow_html=True)
with image_col:
    hero_path = ROOT / "assets" / "medical-hero.png"
    if hero_path.exists():
        st.image(str(hero_path), width="stretch")
    else:
        st.markdown('<div class="hero"><div class="hero-title">Understand your health report with confidence.</div></div>', unsafe_allow_html=True)

st.write("")
render_steps()
st.write("")
st.markdown('<div class="section-kicker">Get started</div><div class="section-title">Upload a medical document</div><div class="section-copy">It takes just a few steps. You do not need to type a question to begin.</div>', unsafe_allow_html=True)

upload_col, info_col = st.columns([1.2, 0.8], gap="large")
with upload_col:
    with st.container(border=True):
        document_type = st.radio(
            "What are you uploading?",
            ["CBC report", "Printed prescription"],
            horizontal=True,
            key="tib_document_type",
            on_change=reset_analysis,
        )
        upload_label = "Choose your CBC report" if document_type == "CBC report" else "Choose your printed prescription"
        uploaded_file = st.file_uploader(
            upload_label,
            type=["jpg", "jpeg", "png", "pdf"],
            max_upload_size=MAX_FILE_MB,
            key="tib_upload",
            on_change=reset_analysis,
            help=f"JPG, PNG or PDF · Maximum {MAX_FILE_MB} MB · Up to {MAX_PDF_PAGES} PDF pages",
        )
        language = st.selectbox("Explanation language", ["English", "Urdu", "Roman Urdu"], key="tib_language")
        if uploaded_file is not None:
            st.success(f"Ready to read: {uploaded_file.name}")
            st.caption(f"{uploaded_file.size / 1024:.0f} KB · Processed in this session.")

        if document_type == "CBC report":
            consent = st.checkbox(
                "I agree to send the extracted CBC results and relevant references to the hosted AI service for a short explanation.",
                key="tib_consent",
            )
        else:
            consent = st.checkbox(
                "I understand this is an OCR reading only. I will verify every medicine name and written direction with a pharmacist or prescriber.",
                key="tib_prescription_consent",
            )

        button_label = "Analyze my CBC report  →" if document_type == "CBC report" else "Read my prescription  →"
        analyze_clicked = st.button(
            button_label,
            type="primary",
            width="stretch",
            disabled=(uploaded_file is None or not consent),
        )
        if analyze_clicked and uploaded_file is not None:
            file_hash = hashlib.sha256(uploaded_file.getvalue()).hexdigest()
            try:
                with st.status("Tib Bayan AI is reading your document…", expanded=True) as status:
                    analysis = run_full_analysis(uploaded_file, language, document_type)
                    status.update(label="Your document is ready", state="complete", expanded=False)
                analysis["file_hash"] = file_hash
                st.session_state["tib_analysis"] = analysis
                st.session_state["tib_last_hash"] = file_hash
                st.session_state["tib_chat_history"] = []
                st.session_state.pop("tib_analysis_error", None)
            except Exception as exc:
                st.session_state.pop("tib_analysis", None)
                st.session_state["tib_analysis_error"] = str(exc)

with info_col:
    st.markdown("""
    <div class="upload-panel">
      <div class="section-kicker">Designed for everyone</div>
      <div class="section-title" style="font-size:20px">No medical jargon required.</div>
      <p style="font-size:13px;line-height:1.7;color:#6B7E7C">Tib Bayan AI helps people understand printed CBC reports and read basic information from printed prescriptions in simple language.</p>
      <div style="border-top:1px solid #E7EFEB;padding-top:13px;margin-top:13px">
        <div style="font-weight:800;color:#214640;font-size:13px;margin-bottom:7px">What you can upload</div>
        <div style="font-size:12px;color:#71827F;line-height:1.9">✓ Printed CBC report or prescription<br>✓ PDF, JPG or PNG<br>✓ Up to 5 pages · 15 MB maximum<br>✓ Handwriting is not supported yet</div>
      </div>
      <div style="border-top:1px solid #E7EFEB;padding-top:13px;margin-top:13px">
        <div style="font-weight:800;color:#214640;font-size:13px;margin-bottom:7px">Prescription support</div>
        <div style="font-size:12px;color:#71827F;line-height:1.7">Printed prescriptions only. We show medicine details, possible meanings of common short forms, and official product information when an exact match is available. Dose instructions are never invented or changed.</div>
      </div>
      <div style="border-top:1px solid #E7EFEB;padding-top:13px;margin-top:13px">
        <div style="font-weight:800;color:#214640;font-size:13px;margin-bottom:7px">Available languages</div>
        <div style="font-size:12px;color:#71827F">English &nbsp; · &nbsp; اردو &nbsp; · &nbsp; Roman Urdu</div>
      </div>
    </div>
    """, unsafe_allow_html=True)

if st.session_state.get("tib_analysis_error"):
    st.error(st.session_state["tib_analysis_error"])
    st.info("Try a clearer, well-lit image of the printed document. Handwritten prescriptions are not supported in this version.")

if st.session_state.get("tib_analysis"):
    st.write("")
    st.divider()
    current_analysis = st.session_state["tib_analysis"]
    if current_analysis.get("document_type") == "prescription":
        render_prescription_results(current_analysis)
    else:
        render_results(current_analysis)

st.markdown("""
<div class="footer-note">
  <b style="color:#55756C">TIB BAYAAN AI</b> &nbsp; · &nbsp; is for printed CBC reports and limited printed-prescription reading.<br>
  It does not diagnose medical conditions, prescribe medicines or replace a qualified healthcare professional.
</div>
""", unsafe_allow_html=True)
