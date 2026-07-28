INTENT_PROMPT = """
Classify the user's GST question into ONE or MORE categories:

- "knowledge_lookup": Needs information from GST documents (rates, rules, sections)
- "calculation": Needs mathematical computation
- "rag and calculation combined": Needs BOTH knowledge lookup AND calculation
- "procedure": Needs step-by-step process
- "follow_up": References previous conversation
- "other": Everything else

Examples:
"What are blocked credits?" -> knowledge_lookup
"What is 18% of 2500?" -> calculation
"How much GST on 5L car? -> rag and calculation combined (need rate from doc + calculate)
"How to file GSTR-1?" -> procedure
"What about the example" -> follow_up

User Question: {question}

Return ONLY the intent category.
"""