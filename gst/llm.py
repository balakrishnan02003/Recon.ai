"""One door to the language model.

A hosted server sets an API key: GROQ_API_KEY (free tier) or MISTRAL_API_KEY.
Without either, the local Mistral model in Ollama is used.
"""
import json
import os
import urllib.request

LOCAL_MODEL = "mistral"
# (key variable, address, default model, model override variable). First key found wins.
PROVIDERS = [
    ("GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-20b", "GROQ_MODEL"),
    ("MISTRAL_API_KEY", "https://api.mistral.ai/v1/chat/completions", "mistral-small-latest", "MISTRAL_MODEL"),
]


def ask(prompt, schema=None, num_ctx=None):
    """Return the model's reply. With a schema, the reply is JSON matching it."""
    messages = [{"role": "user", "content": prompt}]
    provider = next((p for p in PROVIDERS if os.environ.get(p[0])), None)
    if not provider:
        import ollama
        options = {"temperature": 0} | ({"num_ctx": num_ctx} if num_ctx else {})
        response = ollama.chat(model=LOCAL_MODEL, messages=messages, format=schema, options=options)
        return response["message"]["content"]

    key_name, url, model, override = provider
    body = {"model": os.environ.get(override, model), "messages": messages, "temperature": 0}
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "reply", "strict": True, "schema": schema | {"additionalProperties": False}}}
    request = urllib.request.Request(url, json.dumps(body).encode(), {
        "Authorization": f"Bearer {os.environ[key_name]}", "Content-Type": "application/json",
        "User-Agent": "recon-ai"})  # some gateways refuse Python's default
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)["choices"][0]["message"]["content"]
