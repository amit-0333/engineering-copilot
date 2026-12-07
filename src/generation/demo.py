import sys
from src.generation.answer import answer_question

QUESTIONS = [
    "How do I run background tasks in FastAPI?",
    "How do I enable CORS in my FastAPI app?",
    "How do I upload files in FastAPI?",
    "How does dependency injection with yield work?",
    "What is the capital of France?",  # not in the data, should be refused
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    questions = sys.argv[1:] or QUESTIONS
    for q in questions:
        r = answer_question(q)
        print("=" * 70)
        print("Q:", r["question"])
        print("\nA:", r["answer"])
        print("\nSources:")
        for s in r["sources"]:
            print(f"  [{s['n']}] ({s['source_type']}, {s['score']}) {s['title']} {s['url']}")
        print(f"\nTokens in/out: {r['prompt_tokens']}/{r['completion_tokens']}, latency {r['latency_s']}s")


if __name__ == "__main__":
    main()