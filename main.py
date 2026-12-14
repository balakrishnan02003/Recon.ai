"""Recon.ai terminal chat.  Run:  python main.py"""
import sys

from gst.chat import Chat


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # so ₹ prints on Windows
    chat = Chat()
    print("Recon.ai - ask about GST on a new car. Type 'new' to start over, 'exit' to quit.")
    while True:
        try:
            text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in ("exit", "quit"):
            break
        if text.lower() == "new":
            chat = Chat()
            print("Started over.")
            continue
        if not text:
            continue
        try:
            print("\nRecon.ai:", chat.reply(text))
        except Exception as error:
            print(f"\nCould not answer: {error}\nIs Ollama running with the 'mistral' model?")


if __name__ == "__main__":
    main()
