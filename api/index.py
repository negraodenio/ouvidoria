import os
import sys
from pathlib import Path

BASE_WEB = Path(__file__).resolve().parent.parent / "web"
if str(BASE_WEB) not in sys.path:
    sys.path.insert(0, str(BASE_WEB))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from django.core.wsgi import get_wsgi_application  # noqa: E402

app = get_wsgi_application()
