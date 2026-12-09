"""Конфигурация GitHub OAuth из переменных окружения."""

import os


def github_credentials_from_env() -> tuple[str | None, str | None]:
    client_id = os.environ.get("GITHUB_OAUTH_CLIENT_ID") or os.environ.get("GITHUB_CLIENT_ID")
    secret = os.environ.get("GITHUB_OAUTH_CLIENT_SECRET") or os.environ.get("GITHUB_CLIENT_SECRET")
    return client_id, secret


def github_oauth_configured() -> bool:
    client_id, secret = github_credentials_from_env()
    return bool(client_id and secret)


def socialaccount_providers_from_env() -> dict:
    client_id, secret = github_credentials_from_env()
    if not client_id or not secret:
        return {}
    return {
        "github": {
            "APP": {
                "client_id": client_id,
                "secret": secret,
            },
            "SCOPE": ["user:email"],
        }
    }