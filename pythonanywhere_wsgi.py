"""WSGI template for hosting Egypt Tourism Guide on PythonAnywhere.

Replace <USERNAME> with your PythonAnywhere username, then paste this file's
contents into your WSGI configuration file on the PythonAnywhere Web tab.
"""

import os
import sys

project_home = "/home/<USERNAME>/egypt-tourism-guide-chatbot"

if project_home not in sys.path:
    sys.path.insert(0, project_home)

os.environ["NLTK_DATA"] = os.path.join(project_home, "nltk_data")
os.chdir(project_home)

from app import app as application  # noqa: E402, F401
