import os

CHROME_PROFILE_DIR = os.getenv("CHROME_PROFILE_DIR", "/app/chrome_profile")
CHATGPT_URL = os.getenv("CHATGPT_URL", "https://chatgpt.com")
API_PORT = int(os.getenv("API_PORT", "8000"))
DISPLAY = os.getenv("DISPLAY", ":99")
BROWSER_HEADLESS = os.getenv("BROWSER_HEADLESS", "false").lower() == "true"
SEARCH_ENGINE_URL = os.getenv("SEARCH_ENGINE_URL", "https://duckduckgo.com")
