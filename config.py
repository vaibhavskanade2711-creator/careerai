"""Central configuration for CareerAI.

All Gemini configuration lives here so the model name is kept in one place.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env on the server only.
load_dotenv()

# Single config variable for the Gemini model name.
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Server-side only API key (never exposed to templates or JavaScript).
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()

# Flask secret key for server-signed sessions.
SECRET_KEY: str = os.getenv("SECRET_KEY", "careerai-dev-secret-change-in-production")

# App metadata
APP_NAME: str = "CareerAI"
DISCLAIMER_TEXT: str = (
    "CareerAI provides exploratory career guidance based on your self-reported "
    "interests and strengths. It is not a validated psychometric or aptitude test, "
    "and it should be used alongside advice from teachers, mentors, and trusted adults."
)
