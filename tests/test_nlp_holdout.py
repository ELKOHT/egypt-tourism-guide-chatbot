"""Fair holdout evaluation on 15 unseen questions (do not tune against this set)."""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from nlp import TourismChatbotNLP


HOLDOUT_CASES = [
    ("what's a good place to try street food in Egypt", "egyptian_food"),
    ("do tourists need a permit to enter Egypt", "visa_entry"),
    ("how many days should I spend in Cairo", "itinerary_duration"),
    ("is the Egyptian Museum open on Fridays", "opening_hours"),
    ("can I snorkel in Hurghada", "red_sea_resorts"),
    ("which city has the Karnak temple", "luxor_attractions"),
    ("is it ok to use US dollars there", "currency_payments"),
    ("what language do people speak in Egypt", "language_culture"),
    ("best tiem to visit egypt", "best_time_to_visit"),
    ("alexandira beaches", "alexandria_attractions"),
    ("what is the capital of France", "fallback"),
    ("recommend a good laptop", "fallback"),
    ("how do I learn machine learning", "fallback"),
    (
        "My wife and I are planning our honeymoon and would love to know whether a Nile river boat trip is worth the money",
        "nile_cruise",
    ),
    (
        "I read online that scams are common near tourist spots so I want to know how to avoid them",
        "safety_tips",
    ),
]


def main() -> None:
    bot = TourismChatbotNLP()
    correct = 0

    header = f"{'Question':<60} | {'Expected':<22} | {'Predicted':<22} | {'Score':>6} | {'Status'}"
    print(header)
    print("-" * len(header))

    for question, expected in HOLDOUT_CASES:
        res = bot.predict(question)
        pred = res["intent"]
        score = res["confidence"]
        is_ok = pred == expected
        if is_ok:
            correct += 1
        status = "CORRECT" if is_ok else "INCORRECT"
        q_disp = question if len(question) <= 60 else question[:57] + "..."
        print(
            f"{q_disp:<60} | {expected:<22} | {pred:<22} | {score:>6.4f} | {status}"
        )

    print("-" * len(header))
    print(f"Accuracy: {correct}/{len(HOLDOUT_CASES)} ({correct / len(HOLDOUT_CASES) * 100:.1f}%)")


if __name__ == "__main__":
    main()
