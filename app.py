
import streamlit as st
from PIL import Image
import fitz
import tempfile
import os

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

            else:

                st.warning(
                    "No readable text was detected. "
                    "Try a clearer document image."
                )

            st.caption(
                "OCR output may contain mistakes. "
                "Always verify medical values against the original report."
            )
