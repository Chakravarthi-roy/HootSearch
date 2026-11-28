import anthropic
import os

class AnswerError(Exception):
    """Something went wrong!"""

MODEL = "claude-haiku-5-5"
SYSTEM = """You answer questions using ONLY the numbered sources provided.

Rules:
- If the sources contain the answer, answer concisely and cite the source numbers, like [1] or [2].
- If the sources do not contain the answer, reply exactly: "I don't know based on the provided documents."
- Never use outside knowledge, even if you know the answer.
- The sources are raw text extracted from PDFs and may have glitches (glued words, odd spacing). Read past them."""

def build_context(hits):
    parts = []
    for i, h in enumerate(hits, 1):
        parts.append(f"[{i}] (From {h['source']}, chunk {h['chunk']})\n{h['text']}")
    return "\n\n".join(parts)

def answer(question, hits):
    if not hits:
        return "Nothing stored yet. Add a document first."
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise AnswerError("No API key found")
    client = anthropic.Anthropic()
    try:
        msg = client.messages.create(
            model=MODEL,
            max_tokens=500,
            system=SYSTEM,
            messages=[{
                "role": "user",
                "content": f"<sources>\n{build_context(hits)}\n</sources>\n\nQuestion: {question}",
            }],
        )
    except anthropic.AuthenticationError:
        raise AnswerError("The API key was rejected. Check that it's correct and still active.")
    except anthropic.RateLimitError:
        raise AnswerError("Rate limit reached. Wait a moment and try again.")
    except anthropic.APIConnectionError:
        raise AnswerError("Could not reach the API. Check your internet connection.")
    except anthropic.APIStatusError as e:
        raise AnswerError(f"The API returned an error ({e.status_code}): {e.message}")

    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    if not text:
        raise AnswerError("The model returned an Empty response! Try asking again...")
    return text
        
