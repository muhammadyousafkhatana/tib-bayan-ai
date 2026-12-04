
import streamlit as st

from modules.knowledge_retriever import MedicalKnowledgeRetriever
from modules.explanation_engine import generate_explanation


st.set_page_config(
    page_title="TIB BAYAAN AI - Medical Explainer",
    page_icon="🩺",
    layout="wide"
)


@st.cache_resource
def get_retriever():
    return MedicalKnowledgeRetriever()


st.title("🩺 Medical Document Explainer")

st.write(
    "Understand medical terms and report information "
    "using retrieved educational references."
)

st.warning(
    "This tool provides educational explanations, not diagnoses "
    "or treatment recommendations."
)

st.divider()


# Language selection
language = st.selectbox(
    "Choose explanation language",
    ["English", "Urdu", "Roman Urdu"]
)


# Optional report context from the OCR page
available_results = st.session_state.get(
    "tib_validated_results",
    []
)

include_report = st.checkbox(
    "Include results from my recently processed CBC report",
    value=False
)

selected_results = []

if include_report:

    if not available_results:

        st.warning(
            "No processed report was found. First upload a report "
            "and run OCR on the main page."
        )

    else:

        available_tests = [
            item["Test"] for item in available_results
        ]

        selected_tests = st.multiselect(
            "Select the report results you want explained",
            options=available_tests
        )

        selected_results = [
            item for item in available_results
            if item["Test"] in selected_tests
        ]

    # st.info(
    #     "Privacy notice: selected test names, values, units and "
    #     "printed reference ranges will be sent to Groq's hosted "
    #     "AI service. The original report image and patient identity "
    #     "fields are not sent by this page. Do not select or submit "
    #     "identifiable patient information."
    # )

    # consent = st.checkbox(
    #     "I understand and consent to sending the selected "
    #     "test results to the hosted AI service."
    # )

        st.warning(
            "The question and retrieved educational passages will be sent "
            "to Groq's hosted AI service. If you select CBC results, those "
            "selected values will also be sent. Do not submit patient names, "
            "CNICs, phone numbers or other identifying details."
        )

        consent = st.checkbox(
            "I understand and consent to sending this information "
            "to the external AI service."
        )

else:
    consent = True


    


question = st.text_area(
    "What would you like to understand?",
    placeholder=(
        "Example: What does hemoglobin mean, "
        "and what does my reported result represent?"
    ),
    height=100
)


if st.button("Generate Simple Explanation", type="primary"):

    if not question.strip():

        st.warning("Please enter your question.")

    elif include_report and not selected_results:

        st.warning("Select at least one report result.")

    elif include_report and not consent:

        st.warning(
            "Please confirm the data-sharing notice before "
            "sending report values to the AI service."
        )
    elif not consent:
        st.warning(
            "Please provide consent before generating an explanation."
        )
        
    else:

        try:

            retriever = get_retriever()

            # Add selected test names to improve retrieval.
            search_query = question

            if selected_results:
                test_names = ", ".join(
                    item["Test"] for item in selected_results
                )

                search_query += " Medical tests: " + test_names

            with st.spinner("Retrieving trusted references..."):

                references = retriever.search(
                    search_query,
                    top_k=4
                )

            if not references:

                st.warning(
                    "No reference material was retrieved. "
                    "Please try a more specific question."
                )

            else:

                with st.spinner("Preparing your explanation..."):

                    answer = generate_explanation(
                        question=question,
                        retrieved_passages=references,
                        language=language,
                        report_results=selected_results
                    )

                st.divider()

                st.subheader("Simple Explanation")

                st.write(answer["simple_explanation"])

                st.subheader("Your Report")

                st.write(answer["report_context"])

                st.subheader("What to do next")

                st.write(answer["next_step"])

                st.subheader("Important cautions")

                for caution in answer["cautions"]:
                    st.markdown(f"- {caution}")

                st.divider()

                st.subheader("Educational Sources Used")

                for number, source in enumerate(references, start=1):

                    st.markdown(
                        f"{number}. [{source['source_title']}]"
                        f"({source['source_url']})"
                    )

                    st.caption(
                        f"Topic: {source['topic']} | "
                        f"Knowledge review status: "
                        f"{source['review_status']}"
                    )

                st.caption(
                    "The sources above were retrieved by the "
                    "application. Similarity scores are ranking "
                    "values, not evidence of clinical correctness."
                )

        except Exception as error:

            st.error(
                f"Explanation generation failed: {error}"
            )

            st.info(
                "Check your Groq API key, internet connection, "
                "model availability and knowledge index."
            )


st.divider()

st.caption(
    "TIB BAYAAN AI is an educational prototype. "
    "For diagnosis, treatment and medicine or dosage decisions, "
    "consult a qualified healthcare professional."
)
