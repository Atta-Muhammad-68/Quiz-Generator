import json
import os
import streamlit as st
from groq import Groq

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


def get_default_api_key() -> str:
    try:
        if "GROQ_API_KEY" in st.secrets:
            return str(st.secrets["GROQ_API_KEY"])
    except Exception:
        pass
    return os.getenv("GROQ_API_KEY", "")


st.set_page_config(page_title="AI Quiz Generator", page_icon="🧠", layout="centered")
st.title("🧠 AI Quiz Generator")
st.caption("Powered by Groq API (Free Tier)")

with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "Groq API Key",
        value=get_default_api_key(),
        type="password",
        help="Get a free key at console.groq.com/keys",
    )
    model = st.selectbox(
        "Free Model",
        options=[
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3.8-27b",
        ],
        index=0,
    )
    num_questions = st.slider("Number of Questions", min_value=3, max_value=10, value=5)
    difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)

topic = st.text_input(
    "Enter a topic for the quiz",
    placeholder="e.g., Python Programming, World History, Solar System...",
)


def generate_quiz(client: Groq, model_name: str, quiz_topic: str, count: int, level: str):
    prompt = f"""Generate a {level} multiple-choice quiz about "{quiz_topic}" with exactly {count} questions.

Return ONLY valid JSON matching this exact schema:
{{
  "questions": [
    {{
      "question": "Question text here?",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "answer": "Option A",
      "explanation": "Brief explanation of why this answer is correct."
    }}
  ]
}}

Rules:
- Each question must have exactly 4 distinct options.
- The "answer" field must match one of the strings in "options" verbatim.
- Do not include markdown fences or any text outside the JSON object.
"""
    completion = client.chat.completions.create(
        model=model_name,
        messages=[
            {
                "role": "system",
                "content": "You are a helpful quiz generator that outputs strictly valid JSON.",
            },
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.7,
    )
    content = completion.choices[0].message.content or "{}"
    data = json.loads(content)
    questions = data.get("questions", [])
    if not isinstance(questions, list) or not questions:
        raise ValueError("Model returned no valid questions.")
    return questions


if "quiz" not in st.session_state:
    st.session_state.quiz = None
if "submitted" not in st.session_state:
    st.session_state.submitted = False

if st.button("Generate Quiz", type="primary", use_container_width=True):
    if not api_key:
        st.error(
            "Please enter your Groq API key in the sidebar, add GROQ_API_KEY to Streamlit Secrets, "
            "or set it in a local .env file."
        )
    elif not topic.strip():
        st.warning("Please enter a topic first.")
    else:
        with st.spinner("Generating your quiz..."):
            try:
                client = Groq(api_key=api_key)
                st.session_state.quiz = generate_quiz(
                    client, model, topic.strip(), num_questions, difficulty
                )
                st.session_state.submitted = False
            except Exception as e:
                st.error(f"Failed to generate quiz: {e}")

if st.session_state.quiz:
    st.divider()
    with st.form("quiz_form"):
        user_answers = {}
        for i, q in enumerate(st.session_state.quiz):
            st.subheader(f"Q{i + 1}. {q['question']}")
            user_answers[i] = st.radio(
                label=f"Choose an answer for Q{i + 1}",
                options=q["options"],
                index=None,
                key=f"q_{i}",
                label_visibility="collapsed",
            )
            st.write("")

        submitted = st.form_submit_button("Submit Quiz", type="primary", use_container_width=True)
        if submitted:
            st.session_state.submitted = True

    if st.session_state.submitted:
        score = 0
        total = len(st.session_state.quiz)
        st.divider()
        st.header("Results")

        for i, q in enumerate(st.session_state.quiz):
            chosen = user_answers.get(i)
            correct = q["answer"]
            if chosen == correct:
                score += 1
                st.success(f"**Q{i + 1}: Correct!** ({correct})")
            else:
                st.error(f"**Q{i + 1}: Incorrect.** You chose: `{chosen}` | Correct answer: `{correct}`")
            st.caption(f"Explanation: {q['explanation']}")

        st.metric("Final Score", f"{score} / {total}", f"{(score / total) * 100:.0f}%")