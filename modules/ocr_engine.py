
from paddleocr import PaddleOCR


# Initialize OCR engine
ocr = PaddleOCR(
    use_doc_orientation_classify=False,
    use_doc_unwarping=False,
    use_textline_orientation=False,
    engine="paddle"
)


def extract_text(image_path):
    """
    Extract printed text from a medical document image.
    """

    results = ocr.predict(image_path)

    extracted_lines = []

    for result in results:
        data = result.json
        page_data = data.get("res", data)

        texts = page_data.get("rec_texts", [])
        scores = page_data.get("rec_scores", [])

        for index, text in enumerate(texts):
            if not text.strip():
                continue

            confidence = (
                float(scores[index])
                if index < len(scores)
                else None
            )

            extracted_lines.append({
                "text": text,
                "confidence": confidence
            })

    return extracted_lines
