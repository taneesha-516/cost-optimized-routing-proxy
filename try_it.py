"""Send one real request. Needs your API key in the .env file.

Usage:  python try_it.py summarize "Summarize: the cat sat on the mat."
"""

import json
import sys

from proxy.service import handle

task_type, prompt = sys.argv[1], sys.argv[2]
print(json.dumps(handle(task_type, prompt), indent=2))
