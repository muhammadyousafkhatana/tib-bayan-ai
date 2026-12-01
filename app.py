
import streamlit as st
from PIL import Image
import fitz
from io import BytesIO

st.set_page_config(
    page_title="TIB BAYAAN AI",
    page_icon="🩺",
    layout="wide"
)

st.title("🩺 TIB BAYAAN AI")
st.subheader("Understand your medical documents.")
st.write(
    "Upload a medical report or prescription. "
    "Our system will help extract and explain its contents."
)

st.divider()

uploaded_file = st.file_uploader(
    "Upload your medical document",
    type=["png", "jpg", "jpeg", "pdf"]
)

if uploaded_file is not None:

    file_bytes = uploaded_file.getvalue()

    st.success("Document uploaded successfully!")

    st.write("**File name:**", uploaded_file.name)
    st.write("**File size:**", f"{len(file_bytes) / 1024:.2f} KB")

    st.subheader("Document Preview")

    if uploaded_file.type == "application/pdf":

        pdf = fitz.open(
            stream=file_bytes,
            filetype="pdf"
        )

        st.write("Total pages:", len(pdf))

        first_page = pdf[0]
        pix = first_page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))

        image = Image.open(BytesIO(pix.tobytes("png")))

        st.image(
            image,
            caption="First page of your medical document",
            use_container_width=True
        )

    else:

        image = Image.open(BytesIO(file_bytes))

        st.image(
            image,
            caption="Uploaded medical document",
            use_container_width=True
        )

    st.info(
        "Next step: Extract text from this document using OCR."
    )

else:
    st.info("Please upload a medical document to get started.")
