"""Settings come from the environment. The app stores nothing, so there is no database."""

import os
from pathlib import Path

from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent

# Off unless asked for: Django's debug pages would show the routing key to a visitor.
DEBUG = os.environ.get("DEBUG", "0") == "1"
# Nothing here is signed or stored, so a new key at every start is enough.
SECRET_KEY = get_random_secret_key()
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

# Without a key the app falls back to OSRM, which plans for cars.
TOMTOM_API_KEY = os.environ.get("TOMTOM_API_KEY", "")

INSTALLED_APPS = ["rest_framework", "trips"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
# In production Django also serves the built frontend. In development Vite does.
WHITENOISE_ROOT = os.environ.get("FRONTEND_DIR") or None
WHITENOISE_INDEX_FILE = True
STATIC_URL = "/static/"


def WHITENOISE_IMMUTABLE_FILE_TEST(path, url):  # noqa: N802 (the name WhiteNoise reads)
    """Vite puts a content hash in every file name under /assets/."""
    return url.startswith("/assets/")


ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DATABASES = {}
USE_TZ = True
TIME_ZONE = "UTC"

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "OPTIONS": {"MAX_ENTRIES": 5000},
    },
    # Whole route lines are large, so only the latest few searches are kept.
    "routes": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "routes",
        "OPTIONS": {"MAX_ENTRIES": 10},
    },
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    # How many proxies to trust for the visitor's address, which the rate limits count by.
    "NUM_PROXIES": int(os.environ.get("NUM_PROXIES", "0")),
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"plan": "10/min", "places": "120/min"},
}
