from modules.report_parser import parse_cbc_results
import streamlit as st
from PIL import Image
import fitz
import tempfile
import os

import csv
import io
import json

from modules.result_validator import add_range_comparison

from modules.ocr_engine import extract_text


st.set_page_config(
    page_title="TIB BAYAAN AI",
    page_icon="🩺",
    layout="wide"
)

st.title("🩺 TIB BAYAAN AI")
st.subheader("Understand your medical documents.")

st.write(
    "Upload a printed medical report "
    "to extract its text using OCR."
)

st.divider()

uploaded_file = st.file_uploader(
    "Upload your medical document",
    type=["png", "jpg", "jpeg", "pdf"]
)


if uploaded_file:

    file_bytes = uploaded_file.getvalue()

    st.success("Document uploaded successfully!")

    st.write("File:", uploaded_file.name)

    pages_to_process = []

    with tempfile.TemporaryDirectory() as temp_dir:

        if uploaded_file.type == "application/pdf":

            pdf = fitz.open(stream=file_bytes, filetype="pdf")

            st.write("Total pages:", len(pdf))

            for page_number, page in enumerate(pdf):

                pix = page.get_pixmap(
                    matrix=fitz.Matrix(2, 2),
                    alpha=False
                )

                image_path = os.path.join(
                    temp_dir,
                    f"page_{page_number + 1}.png"
                )

                pix.save(image_path)

                pages_to_process.append(image_path)

            st.image(
                Image.open(pages_to_process[0]),
                caption="First page preview",
                use_container_width=True
            )

        else:

            image_path = os.path.join(
                temp_dir,
                uploaded_file.name
            )

            with open(image_path, "wb") as file:
                file.write(file_bytes)

            pages_to_process.append(image_path)

            st.image(
                Image.open(image_path),
                caption="Uploaded document",
                use_container_width=True
            )

        st.divider()

        if st.button("Extract Text Using OCR"):

            all_text = []

            progress = st.progress(0)

            for index, page_path in enumerate(pages_to_process):

                with st.spinner(
                    f"Reading page {index + 1}..."
                ):

                    lines = extract_text(page_path)

                    all_text.extend(lines)

                progress.progress(
                    (index + 1) / len(pages_to_process)
                )

            st.subheader("Extracted Medical Document Text")

            if all_text:

                print("all_text: \n ", all_text)

                for item in all_text:

                    st.write(item["text"])

                text_output = "\n".join(
                    item["text"] for item in all_text
                )

                st.download_button(
                    "Download Extracted Text",
                    text_output,
                    file_name="extracted_report.txt",
                    mime="text/plain"
                )

                st.divider()

                st.subheader("Structured CBC Results")

                parsed_results = parse_cbc_results(all_text)

                print("parsed result: \n ", parsed_results)
                


                if parsed_results:

                    validated_results = add_range_comparison(parsed_results)
                    st.session_state["tib_validated_results"] = validated_results

                    st.subheader("Structured CBC Results")

                    st.dataframe(
                        validated_results,
                        width="stretch",
                        hide_index=True
                    )

                    st.info(
                        "Comparisons use only the reference ranges printed "
                        "on the uploaded report. They are not diagnoses."
                    )

                    # Prepare CSV export
                    csv_buffer = io.StringIO()

                    fieldnames = list(validated_results[0].keys())

                    writer = csv.DictWriter(
                        csv_buffer,
                        fieldnames=fieldnames
                    )

                    writer.writeheader()
                    writer.writerows(validated_results)

                    # Prepare JSON export
                    json_data = json.dumps(
                    validated_results,
                    indent=4,
                    ensure_ascii=False
                    )

                    col1, col2 = st.columns(2)

                    with col1:

                        st.download_button(
                            "Download CSV",
                            data=csv_buffer.getvalue(),
                            file_name="tibbayaan_cbc_results.csv",
                            mime="text/csv"
                        )

                    with col2:

                        st.download_button(
                        "Download JSON",
                        data=json_data,
                        file_name="tibbayaan_cbc_results.json",
                        mime="application/json"
                        )

                else:

                    st.warning(
                        "No recognized CBC results were found. "
                        "Please check the extracted OCR text."
                    )

            else:

                st.warning(
                    "No readable text was detected. "
                    "Try a clearer document image."
                )

                st.caption(
                    "OCR output may contain mistakes. "
                    "Always verify medical values against the original report."
                )
