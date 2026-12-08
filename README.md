# Egypt Tourism Guide — AI Chatbot (`Chat Boat Agent`)

An English-language Egypt travel concierge chatbot powered by **Python + Flask**, **NLTK**, and **TF-IDF + Cosine Similarity**, paired with a luxury five-star web chat UI, bilingual PDF reports, and an offline 13-slide presentation.

---

## Live Demo

- **Public URL**: `<RENDER-URL>` *(replace `<RENDER-URL>` with your Render service URL, e.g. `https://egypt-tourism-guide-xxxx.onrender.com`)*
- **Health Check**: `<RENDER-URL>/health`

---

## Folder Structure

```text
Chat Boat Agent/
├── app.py                     # Flask app (GET / -> UI, GET /health -> status, POST /chat -> API)
├── nlp.py                     # NLTK preprocessing, typo repair, TF-IDF + cosine similarity
├── make_reports.py            # Evaluates all 3 test sets, exports results.json & 4 PDFs
├── requirements.txt           # Production web app dependencies (flask, nltk, scikit-learn, gunicorn)
├── requirements-dev.txt       # Dev/report dependencies (includes requirements.txt + reportlab/arabic-reshaper/python-bidi)
├── render.yaml                # Render Blueprint for one-click free-tier web deployment
├── .gitignore                 # Excludes venv/, __pycache__/, nltk_data/, .env, logs
├── demo_questions.txt         # 10 live demo questions (6 normal, 2 typos, 2 off-topic)
├── README.md
├── data/
│   └── intents.json           # 23 tourism intents (patterns & responses)
├── templates/
│   └── index.html             # Chat UI template
├── static/
│   ├── css/style.css          # Luxury navy/gold styling & 60fps animations
│   ├── js/chat.js             # Chat logic, typing indicator, streaming, Clear & Retry
│   └── img/
├── tests/
│   ├── test_nlp.py            # Initial 10-question smoke suite
│   ├── test_nlp_extended.py   # 15-question development tuning suite
│   └── test_nlp_holdout.py    # 15-question unseen holdout benchmark
├── screenshots/               # 6 captured 1440x900 PNG screenshots of the app
├── deliverables/              # Test_Report_EN/AR.pdf & Documentation_EN/AR.pdf
└── presentation/
    ├── index.html             # Offline 13-slide presentation (16:9)
    ├── results.json           # Computed evaluation metrics read by the presentation
    └── assets/                # Offline results bundle for file:// viewing
```

---

## How the Architecture & NLP Algorithm Work

1. **Startup**: `app.py` instantiates `TourismChatbotNLP()` once at startup, auto-downloading missing NLTK resources (`punkt`, `punkt_tab`, `stopwords`, `wordnet`) and fitting `TfidfVectorizer` on `data/intents.json`.
2. **Preprocessing**: User text is lowercased, tokenized (`word_tokenize`), filtered for punctuation/stopwords/conversational fillers, and lemmatized (`WordNetLemmatizer`).
3. **Typo Repair**: Unknown words (`len >= 5`) are checked against the known vocabulary with `difflib.get_close_matches(cutoff=0.79, length diff <= 1)` (e.g., `peramids` -> `pyramid`).
4. **TF-IDF & Blended Cosine Similarity**: Converts the query into a TF-IDF vector and scores each intent using `0.55 * max_pattern_similarity + 0.45 * intent_document_similarity`, with a coverage penalty for single-word overlaps alongside out-of-vocab words.
5. **Threshold & Fallback**: If the final score is `< 0.33`, the chatbot returns the `fallback` intent; otherwise it returns a random response from the matched intent via `POST /chat` (`{"reply", "intent", "confidence"}`).

---

## Dependency Files

- **`requirements.txt`**: Minimal production dependencies required to run the web server on Render (`flask`, `nltk`, `scikit-learn`, `gunicorn`).
- **`requirements-dev.txt`**: Includes `requirements.txt` plus `reportlab`, `arabic-reshaper`, and `python-bidi` needed only to regenerate the PDF deliverables via `make_reports.py`.

## Install & Run on Windows PowerShell

```powershell
cd "Chat Boat Agent"
python -m venv venv
.\venv\Scripts\pip.exe install -r requirements.txt
.\venv\Scripts\python.exe app.py
```

To also install the PDF report generation tools:
```powershell
.\venv\Scripts\pip.exe install -r requirements-dev.txt
```

Open **http://127.0.0.1:5000/** in your browser (or set `$env:PORT=8080` before `python app.py` to test production port binding).

---

## How to Run Tests

Run from `Chat Boat Agent/` (or directly from `Chat Boat Agent/tests/`):

```powershell
.\venv\Scripts\python.exe tests\test_nlp.py
.\venv\Scripts\python.exe tests\test_nlp_extended.py
.\venv\Scripts\python.exe tests\test_nlp_holdout.py
```

---

## How to Open the Presentation

- **Directly offline**: Double-click `presentation/index.html` (or open it in Chrome/Edge).
- **Or via local server** (recommended if showcasing the live Slide 10 `<iframe>` alongside `app.py` on port `5000`):
  ```powershell
  python -m http.server 8080 --directory presentation
  ```
  Then open **http://127.0.0.1:8080/**.
  - Controls: `ArrowRight`/`ArrowLeft`/`Space` to navigate, `F` for fullscreen, `N` to toggle speaker notes.

---

## How to Regenerate Reports (`deliverables/` & `presentation/results.json`)

```powershell
.\venv\Scripts\python.exe make_reports.py
```
