import os

from flask import Flask, jsonify, render_template, request

from nlp import TourismChatbotNLP

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)

# Load and fit the NLP model once at application startup.
chatbot = TourismChatbotNLP()


@app.route("/")
def index():
    """Serve the Egypt Tourism Guide chat interface."""
    return render_template("index.html")


@app.route("/health", methods=["GET"])
def health():
    """Health-check endpoint for Render and local monitoring."""
    return jsonify({"status": "ok"}), 200


@app.route("/chat", methods=["POST"])
def chat():
    """Handle chat messages and return {reply, intent, confidence} JSON."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or "message" not in payload:
        return jsonify({"error": "Missing 'message' field in JSON body."}), 400

    message = payload.get("message")
    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Message must be a non-empty string."}), 400

    result = chatbot.predict(message.strip())
    return jsonify(
        {
            "reply": result["reply"],
            "intent": result["intent"],
            "confidence": result["confidence"],
        }
    ), 200


if __name__ == "__main__":
    port_env = os.environ.get("PORT")
    if port_env:
        app.run(host="0.0.0.0", port=int(port_env), debug=False)
    else:
        app.run(debug=True)
