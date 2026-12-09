# Hosting Egypt Tourism Guide Chatbot on PythonAnywhere (Free Account)

This repository is pre-configured for PythonAnywhere's free tier:
- Required NLTK datasets (`punkt`, `punkt_tab`, `stopwords`, `wordnet`) are bundled inside `./nltk_data` (English-only subset, no outbound internet needed).
- All paths in `app.py` and `nlp.py` resolve relative to the project directory (`os.path.dirname(os.path.abspath(__file__))`), independent of the current working directory.

Replace `<USERNAME>` below with your PythonAnywhere username.

---

## 1. Open a Bash Console on PythonAnywhere
1. Log in to [PythonAnywhere](https://www.pythonanywhere.com/).
2. Go to the **Consoles** tab and click **Bash** under *Start a new console*.

## 2. Clone the Repository
```bash
cd ~
git clone https://github.com/ELKOHT/egypt-tourism-guide-chatbot.git
cd egypt-tourism-guide-chatbot
```

## 3. Check Available Python & Library Versions
PythonAnywhere free accounts already ship `flask`, `nltk`, and `scikit-learn` in the system Python images, and disk quota is **512 MB** — check what is already installed before installing anything:

```bash
python3 --version
ls /usr/bin/python3.*
python3.12 -c "import flask, nltk, sklearn; print('Flask:', flask.__version__, 'NLTK:', nltk.__version__, 'sklearn:', sklearn.__version__)"
```
*(If `python3.12` is not available on your system image, try `python3.11` or `python3.10` and remember which version succeeded so you pick the same version in Step 4.)*

Install **only** any missing package with `--user` (do **not** reinstall packages that are already present):
```bash
# Example if only one package is missing (e.g. nltk):
pip3.12 install --user nltk

# Or if all three are missing/outdated:
pip3.12 install --user -r requirements-pythonanywhere.txt
```

Quickly verify the bundled `nltk_data` loads offline:
```bash
NLTK_DATA=~/egypt-tourism-guide-chatbot/nltk_data python3.12 -c "from nlp import TourismChatbotNLP; b = TourismChatbotNLP(); print(b.predict('peramids ticket'))"
```

## 4. Create the Web App (Manual Configuration)
1. Open the **Web** tab in the PythonAnywhere dashboard.
2. Click **Add a new web app**.
3. Click **Next** on the domain screen (`<USERNAME>.pythonanywhere.com`).
4. Choose **Manual configuration** (do **not** choose Flask, which creates a boilerplate project).
5. Select the **Python version** that matched Step 3 (e.g. **Python 3.12**, **3.11**, or **3.10**).

## 5. Set Source Code Directory & Edit the WSGI File
1. On the **Web** tab, under **Code**:
   - Set **Source code** to:
     `/home/<USERNAME>/egypt-tourism-guide-chatbot`
   - Leave **Working directory** as `/home/<USERNAME>` (or set it to `/home/<USERNAME>/egypt-tourism-guide-chatbot` — `pythonanywhere_wsgi.py` handles `os.chdir` either way).
2. Click the **WSGI configuration file** link (e.g. `/var/www/<username>_pythonanywhere_com_wsgi.py`).
3. Replace the contents with the template from [`pythonanywhere_wsgi.py`](pythonanywhere_wsgi.py), changing `<USERNAME>` to your actual username:
   ```python
   import os
   import sys

   project_home = "/home/<USERNAME>/egypt-tourism-guide-chatbot"

   if project_home not in sys.path:
       sys.path.insert(0, project_home)

   os.environ["NLTK_DATA"] = os.path.join(project_home, "nltk_data")
   os.chdir(project_home)

   from app import app as application
   ```
4. Click **Save** in the WSGI editor.

## 6. Optionally Map `/static/`
On the **Web** tab, under **Static files**, you can let PythonAnywhere's web server serve CSS/JS directly (faster and saves worker load):
- **URL**: `/static/`
- **Directory**: `/home/<USERNAME>/egypt-tourism-guide-chatbot/static`

## 7. Reload and Test
1. Scroll to the top of the **Web** tab and click the green **Reload `<USERNAME>.pythonanywhere.com`** button.
2. Visit `https://<USERNAME>.pythonanywhere.com/` in your browser.
3. Verify the JSON endpoints:
   - `https://<USERNAME>.pythonanywhere.com/health` should return `{"status": "ok"}`.
   - Test sending a message in the chat UI (e.g., `"peramids ticket"` or `"best time to visit luxor"`).
   - If anything fails, check the **Error log** link under **Log files** on the **Web** tab.

## 8. How to Update Later
Whenever you push new commits to GitHub:
1. Open a PythonAnywhere **Bash** console and run:
   ```bash
   cd ~/egypt-tourism-guide-chatbot
   git pull origin main
   ```
2. Go to the **Web** tab and click **Reload `<USERNAME>.pythonanywhere.com`**.

## 9. Keep the Free Site Online (3-Month Renewal Button)
PythonAnywhere free accounts disable your web app every **3 months** unless renewed:
- Before expiry, open the **Web** tab and click the **"Run until 3 months from today"** button to extend hosting for another 3 months at zero cost.
