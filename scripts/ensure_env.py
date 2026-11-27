"""Idempotently creates .env from .env.example with fresh CSPRNG secrets if missing."""

from pathlib import Path
import secrets


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    env_file = root / ".env"
    example_file = root / ".env.example"
    if env_file.exists() or not example_file.exists():
        return

    text = example_file.read_text(encoding="utf-8")
    text = text.replace("CHANGE_ME_TO_A_64_CHAR_CRYPTOGRAPHICALLY_RANDOM_SECRET_KEY", secrets.token_urlsafe(48))
    text = text.replace("CHANGE_ME_TO_A_DIFFERENT_64_CHAR_RANDOM_REFRESH_SECRET_KEY", secrets.token_urlsafe(48))
    text = text.replace("CHANGE_ME_TO_A_32_CHAR_CSRF_SECRET", secrets.token_urlsafe(32))
    text = text.replace("CHANGE_ME_CV_INTERNAL_SHARED_KEY", secrets.token_urlsafe(32))
    text = text.replace("ChangeMeAdmin!2026", f"Adm!{secrets.token_urlsafe(12)}")
    env_file.write_text(text, encoding="utf-8")
    print("Generated .env from .env.example with random local secrets.")


if __name__ == "__main__":
    main()
