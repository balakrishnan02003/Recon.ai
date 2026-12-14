"""One door to Mistral.

With MISTRAL_API_KEY set (a hosted server) the Mistral API is used.
Without it, the local Ollama model is used.
"""
import json
import os
import urllib.request

LOCAL_MODEL = "mistral"
API_URL = "https://api.mistral.ai/v1/chat/completions"
API_MODEL = "mistral-small-latest"


def ask(prompt, schema=None, num_ctx=None):
    """Return the model's reply. With a schema, the reply is JSON matching it."""
    messages = [{"role": "user", "content": prompt}]
    key = os.environ.get("MISTRAL_API_KEY")
    if not key:
        import ollama
        options = {"temperature": 0} | ({"num_ctx": num_ctx} if num_ctx else {})
        response = ollama.chat(model=LOCAL_MODEL, messages=messages, format=schema, options=options)
        return response["message"]["content"]

    body = {"model": os.environ.get("MISTRAL_MODEL", API_MODEL), "messages": messages, "temperature": 0}
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "reply", "strict": True, "schema": schema | {"additionalProperties": False}}}
    request = urllib.request.Request(API_URL, json.dumps(body).encode(), {
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)["choices"][0]["message"]["content"]
