"""Runs before any test file is loaded.

Tests pin the provider to "openai" so the price math in the tests is always the
same, whatever you put in your own .env. No test ever calls a real API.
"""

import os

os.environ["PROVIDER"] = "openai"
