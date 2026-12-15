import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "tags.db"
THUMBS_DIR = DATA_DIR / ".thumbs"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

# OpenCode Go
OPENCODE_API_KEY = os.getenv("OPENCODE_API_KEY", "")
OPENCODE_BASE_URL = os.getenv("OPENCODE_BASE_URL", "https://opencode.ai/inference/go/openai/v1")
OPENCODE_USAGE_URL = os.getenv("OPENCODE_USAGE_URL", "https://opencode.ai/inference/go/v1/usage")
TAG_MODEL = os.getenv("TAG_MODEL", "gemini-4-argon")
USER_AGENT = "volomir-tagger/1.0"
IMAGES_PER_REQUEST = int(os.getenv("IMAGES_PER_REQUEST", "4"))
MAX_IMAGE_SIDE = 768
