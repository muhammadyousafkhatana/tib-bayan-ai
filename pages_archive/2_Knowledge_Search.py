
import streamlit as st

from modules.knowledge_retriever import MedicalKnowledgeRetriever


st.set_page_config(
    page_title="Medical Knowledge Search",
    page_icon="📚",
    layout="wide"
)


@st.cache_resource
def get_retriever():
    """Load the model and index only once per Streamlit session."""
    return MedicalKnowledgeRetriever()


st.title("📚 Medical Knowledge Search")

st.write(
    "Search the initial TIB BAYAAN AI medical knowledge base."
)

st.info(
    "This page retrieves educational reference material. "
    "It does not interpret an individual patient's medical report."
)

st.divider()

query = st.text_input(
    "Enter your medical question",
    placeholder="What does hemoglobin measure?"
)

top_k = st.selectbox(
    "Number of reference passages",
    [2, 3, 4, 5],
    index=2
)

st.caption(
    "Try English, Urdu script or Roman Urdu. "
    "We will evaluate retrieval quality in all three."
)

st.caption(
    "Example: What is CBC? | ہیموگلوبن کیا ہوتا ہے؟ | "
    "CBC test mein kya check hota hai?"
)

if st.button("Search Knowledge Base", type="primary"):

    if not query.strip():

        st.warning("Please enter a question first.")

    else:

        try:

            retriever = get_retriever()

            with st.spinner("Searching medical references..."):

                results = retriever.search(
                    query,
                    top_k=top_k
                )

            st.subheader("Retrieved References")

            if not results:

                st.warning("No reference passages were retrieved.")

            else:

                for number, result in enumerate(results, start=1):

                    with st.container(border=True):

                        st.markdown(
                            f"**{number}. {result['title']}**"
                        )

                        st.caption(
                            f"Topic: {result['topic']} | "
                            f"Similarity ranking score: "
                            f"{result['similarity_score']:.4f}"
                        )

                        st.write(result["content"])

                        st.markdown(
                            f"**Source:** "
                            f"[{result['source_title']}]"
                            f"({result['source_url']})"
                        )

                        st.caption(
                            "Review status: "
                            + result["review_status"]
                        )

            st.caption(
                "Similarity scores are ranking values, not "
                "probabilities, medical confidence scores or proof "
                "that a passage answers the question."
            )

        except Exception as error:

            st.error(f"Search failed: {error}")

            st.info(
                "Check that the knowledge index has been built "
                "and the required packages are installed."
            )
