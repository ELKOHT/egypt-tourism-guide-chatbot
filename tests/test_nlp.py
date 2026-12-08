"""CLI test runner for the Egypt Tourism Guide NLP engine (Phase 3)."""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from nlp import TourismChatbotNLP


TEST_QUESTIONS = [
    "how much to enter pyramids",
    "best time luxor",
    "is it safe",
    "hello there",
    "what is the weather on Mars",
    "When do the Giza Pyramids open?",
    "Where can I see the royal mummies in Cairo?",
    "What traditional Egyptian food should I try?",
    "How do I get from Cairo to Luxor?",
    "Do I need a visa on arrival at Cairo airport?",
]


def main() -> None:
    bot = TourismChatbotNLP()

    header = f"{'Question':<48} | {'Predicted Intent':<22} | {'Score':>6}"
    print(header)
    print("-" * len(header))

    for question in TEST_QUESTIONS:
        result = bot.predict(question)
        print(
            f"{question:<48} | {result['intent']:<22} | {result['confidence']:>6.4f}"
        )


if __name__ == "__main__":
    main()
