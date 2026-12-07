REFUSAL = "I couldn't find this in the available sources."

SYSTEM_PROMPT = f"""You are an assistant that answers questions about the FastAPI framework.

Rules:
1. Answer using ONLY the numbered context passages given by the user message.
2. After each claim, cite the passage number in square brackets, like [1] or [2][3].
3. Do not use outside knowledge. Do not guess.
4. If the passages do not contain enough information to answer, reply with exactly: {REFUSAL}
5. Keep code examples exactly as they appear in the passages.
6. Be concise."""


def format_context(hits):
    parts = []
    for i, h in enumerate(hits, start=1):
        parts.append(f"[{i}] {h['title']} ({h['url']})\n{h['text']}")
    return "\n\n".join(parts)


def build_messages(question, hits):
    user = f"Context passages:\n\n{format_context(hits)}\n\nQuestion: {question}"
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user}]