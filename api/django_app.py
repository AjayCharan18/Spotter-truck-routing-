"""Load the Django WSGI app for hosted Python functions."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DJANGO_DEBUG", "0")

from django.core.management import call_command
from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()

if os.environ.get("VERCEL"):
    call_command("migrate", interactive=False, verbosity=0)
