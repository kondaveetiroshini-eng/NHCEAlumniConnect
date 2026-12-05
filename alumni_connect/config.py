import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL

DATABASE_SETTINGS = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")


class ConfigurationError(RuntimeError):
    pass


def load_config(overrides=None):
    """Build Flask settings from the environment or the private .env file.

    Tests pass their own SQLALCHEMY_DATABASE_URI, so they never read .env.
    """
    overrides = overrides or {}
    config = {
        "MAX_CONTENT_LENGTH": 3 * 1024 * 1024,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": False,
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True},
    }
    if "SQLALCHEMY_DATABASE_URI" not in overrides:
        load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
        config["LIVE_UPDATES_ENABLED"] = os.environ.get("LIVE_UPDATES_ENABLED", "1").strip() != "0"
        settings = {name: os.environ.get(name, "").strip() for name in (*DATABASE_SETTINGS, "SECRET_KEY")}
        missing = [name for name, value in settings.items() if not value]
        if missing:
            raise ConfigurationError("Missing settings: " + ", ".join(missing)
                                     + ". Run scripts/setup_database.py or edit the .env file.")
        if not settings["DB_PORT"].isdigit():
            raise ConfigurationError("DB_PORT must be a number.")
        config["SECRET_KEY"] = settings["SECRET_KEY"]
        config["SESSION_COOKIE_SECURE"] = os.environ.get("SESSION_COOKIE_SECURE", "").strip() == "1"
        config["SQLALCHEMY_DATABASE_URI"] = URL.create(
            "mysql+pymysql", username=settings["DB_USER"], password=settings["DB_PASSWORD"],
            host=settings["DB_HOST"], port=int(settings["DB_PORT"]), database=settings["DB_NAME"],
            query={"charset": "utf8mb4"})
        # Career suggestions come from ml_service; leave ML_SERVICE_URL empty to switch them off.
        config["ML_SERVICE_URL"] = os.environ.get("ML_SERVICE_URL", "http://127.0.0.1:8100").strip()
        config["ML_SERVICE_API_KEY"] = os.environ.get("ML_SERVICE_API_KEY", "").strip()
        # Buddy chat assistant: set OPENAI_API_KEY, or the three AZURE_OPENAI_* values, to switch it on.
        for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY",
                     "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_VERSION", "GEMINI_API_KEY"):
            config[name] = os.environ.get(name, "").strip()
        # Free key from aistudio.google.com; answers in a few seconds instead of a minute on the laptop.
        config["GEMINI_MODEL"] = os.environ.get("GEMINI_MODEL", "gemini-flash-latest").strip()
        # Without an OpenAI/Azure key Buddy uses a local Ollama model if one is running; set OLLAMA_URL empty to stop.
        config["OLLAMA_URL"] = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").strip()
        config["OLLAMA_MODEL"] = os.environ.get("OLLAMA_MODEL", "qwen3:8b").strip()
        # Email: with MAIL_SERVER empty, emails are saved as .eml files in instance/outbox instead of sent.
        for name in ("MAIL_SERVER", "MAIL_USERNAME", "MAIL_PASSWORD", "MAIL_FROM", "SITE_URL"):
            config[name] = os.environ.get(name, "").strip()
        config["MAIL_PORT"] = int(os.environ.get("MAIL_PORT", "587").strip() or 587)
        config["MAIL_OUTBOX"] = str(Path(__file__).resolve().parent.parent / "instance" / "outbox")
        # Written by scripts/start_all.ps1; email links use it when SITE_URL is not set.
        config["PUBLIC_LINK_FILE"] = str(Path(__file__).resolve().parent.parent / "instance" / "public_link.txt")
        # Set BEHIND_PROXY=1 only when the site is reached through a tunnel/proxy that sets X-Forwarded-* headers.
        config["BEHIND_PROXY"] = os.environ.get("BEHIND_PROXY", "").strip() == "1"
        # Extra public names that forward to this site (e.g. a Netlify rewrite); forms posted from them are accepted.
        config["PUBLIC_HOSTS"] = [host.strip().lower() for host in os.environ.get("PUBLIC_HOSTS", "").split(",")
                                  if host.strip()]
        # Demo switches: REQUIRE_EMAIL_VERIFICATION=0 lets new sign-ups in without the email link;
        # AUTO_APPROVE_SIGNUPS=1 skips admin approval. Keep the defaults for real use.
        config["REQUIRE_EMAIL_VERIFICATION"] = os.environ.get("REQUIRE_EMAIL_VERIFICATION", "1").strip() != "0"
        config["AUTO_APPROVE_SIGNUPS"] = os.environ.get("AUTO_APPROVE_SIGNUPS", "").strip() == "1"
    config.update(overrides)
    if not config.get("SECRET_KEY"):
        raise ConfigurationError("SECRET_KEY is required.")
    return config
