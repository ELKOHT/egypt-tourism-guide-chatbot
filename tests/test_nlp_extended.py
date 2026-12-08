"""Extended 15-question evaluation script (unseen paraphrases, typos, off-topic, long queries)."""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from nlp import TourismChatbotNLP


EVAL_CASES = [
    # 5 paraphrased on-topic
    ("Paraphrased", "where can I eat koshari", "egyptian_food"),
    ("Paraphrased", "is Aswan worth a trip", "aswan_attractions"),
    ("Paraphrased", "can I pay by card", "currency_payments"),
    ("Paraphrased", "what clothes should women wear in Cairo", "safety_tips"),
    ("Paraphrased", "how to book a boat from Luxor to Aswan", "nile_cruise"),
    # 3 typos
    ("Typo", "peramids ticket", "ticket_prices"),
    ("Typo", "wheather in luxor", "best_time_to_visit"),
    ("Typo", "cairo musuem hours", "opening_hours"),
    # 4 off-topic
    ("Off-topic", "who won the world cup", "fallback"),
    ("Off-topic", "how to cook pasta", "fallback"),
    ("Off-topic", "what is Python", "fallback"),
    ("Off-topic", "tell me a joke", "fallback"),
    # 3 long natural sentences with extra words
    (
        "Long",
        "Hey friend I am flying next month with my family and wondering when the best season is for visiting Cairo and Aswan",
        "best_time_to_visit",
    ),
    (
        "Long",
        "Could you please give me some practical advice on whether taking Uber or the local train is better when traveling around Egypt",
        "transport",
    ),
    (
        "Long",
        "We really love ancient history and want to know which temples and tombs are absolute must sees during our stay in Luxor",
        "luxor_attractions",
    ),
]


def main() -> None:
    bot = TourismChatbotNLP()
    correct = 0

    header = f"{'Category':<12} | {'Question':<55} | {'Expected':<18} | {'Predicted':<18} | {'Score':>6} | {'Status'}"
    print(header)
    print("-" * len(header))

    for category, question, expected in EVAL_CASES:
        res = bot.predict(question)
        pred = res["intent"]
        score = res["confidence"]
        is_ok = pred == expected
        if is_ok:
            correct += 1
        status = "CORRECT" if is_ok else "INCORRECT"
        q_disp = question if len(question) <= 55 else question[:52] + "..."
        print(
            f"{category:<12} | {q_disp:<55} | {expected:<18} | {pred:<18} | {score:>6.4f} | {status}"
        )

    print("-" * len(header))
    print(f"Accuracy: {correct}/{len(EVAL_CASES)} ({correct / len(EVAL_CASES) * 100:.1f}%)")


if __name__ == "__main__":
    main()
