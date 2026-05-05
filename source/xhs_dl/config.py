import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent

load_dotenv(BASE_DIR / ".env")

BASE_URL = os.getenv("BASE_URL", "")
API_KEY = os.getenv("API_KEY", "")
VISUAL_MODEL = os.getenv("VISUAL_MODEL", "glm-5v-turbo")
LLM_MODEL = os.getenv("LLM_MODEL", "glm-5.1")
BACKUP_LLM_MODEL = os.getenv("BACKUP_LLM_MODEL", "kimi-k2.6")

XHS_EXPLORE_URL = "https://www.xiaohongshu.com/explore"

AUTH_STATE_DIR = BASE_DIR / "auth_state"
AUTH_STATE_FILE = AUTH_STATE_DIR / "state.json"

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
