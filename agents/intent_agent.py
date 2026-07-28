import ollama
from prompts.intent_prompt import INTENT_PROMPT

def classify_intent(question):
    """
    Classify user question into intent categories
    Returns: "rag", "calculation","procedure","follow_up,"rag and calculation combined"
    """

    prompt = INTENT_PROMPT.format(question=question)

    response = ollama.chat(
        model="mistral",
        messages = [{"role":"user", "content": prompt}]
    )
    intent = response["message"]["content"].strip().lower()

    # Validate response
    valid_intents = ["rag","calculation", "procedure","follow_up","rag and calculation combined","other"]
    if intent not in valid_intents:
        intent = "other"

    return intent