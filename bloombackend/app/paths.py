from pathlib import Path
from app.config import settings

BASE_DIR = Path(__file__).resolve().parent.parent  # корень бэка, рядом с greenhouse.db
UPLOAD_DIR = Path(settings.uploads_dir) if settings.uploads_dir else BASE_DIR / "uploads"
PLANT_PHOTO_DIR = UPLOAD_DIR / "plants"
PLANT_PHOTO_DIR.mkdir(parents=True, exist_ok=True)