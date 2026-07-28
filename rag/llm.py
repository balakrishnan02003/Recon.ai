import ollama
from prompts.gst_prompt import GST_SYSTEM_PROMPT

def generate_answer(question, context, history=[]):
    """
    sends qn + retrieved context to LLM (Mistral)"""

    prompt = f"""
    {GST_SYSTEM_PROMPT}
    Context: {context}
    ---
    Question: {question}
    ---

    Answer:

    """
    # Build messages with history
    messages = []

    # Add past conversation turns
    for role, msg in history:
        messages.append({"role":role, "content":msg})

    # Add current question
    messages.append({"role":"user", "content":prompt})
    response = ollama.chat(
        model = "mistral",
        messages = messages
    )
    return response["message"]["content"]

# response looks like:
# {
#     "model": "mistral",
#     "created_at": "2026-06-23T11:51:44Z",
#     "message": {
#         "role": "assistant",           # ← LLM is responding
#         "content": "Blocked credits..."  # ← the actual answer
#     },
#     "done": True,
#     "total_duration": 1234567,
#     "load_duration": 567,
#     "prompt_eval_count": 45,
#     "eval_count": 120
# }