from agents.intent_agent import classify_intent
from pipeline.qa_pipeline import ask as rag_ask
from tools.calculator import calculate_gst
from tools.procedure import get_procedure

# As intent agent is making decision. This is an agent.
def route_question(question, session_id=None):
    """
    Route question to appropriate tool(s) based on intent
    """

    intent = classify_intent(question)

    if intent == "rag and calculation combined":
        rag_result = rag_ask(question, session_id)
        rag_answer = rag_result["answer"]

        calc_result = calculate_gst(question)

        combined_answer = f"""
        {rag_answer}

        Calculation:
        {calc_result['answer']}
        """

        return {
            "answer": combined_answer,
            "intent": "rag and calculation combined",
            "tools_used": ["RAG Pipeline", "Calculator"],
            "session_id": session_id
        }
    
    elif intent == "knowledge_lookup":
        result = rag_ask(question,session_id)
        result["intent"] = "knowledge_lookup"
        result["tools_used"] = ["RAG Pipeline"]
        return result
    
    elif intent == "calculation":
        result = calculate_gst(question)
        result["intent"] = "calculation"
        result["tools_used"] = ["Calculator"]
        return result
    
    elif intent == "procedure":
        result = get_procedure(question)
        result["intent"] = "procedure"
        result["tools_used"] = ["Procedure Guide"]
        return result
    
    elif intent == "follow_up":
        result = rag_ask(question, session_id)
        result["intent"] = "follow_up"
        result["tools_used"] = ["RAG Pipeline (with history)"]
        return result
    
    else:
        return {
            "answer": "I can help with GST questions. Please ask queries related to GST",
            "intent": "other",
            "tools_used": []
        }