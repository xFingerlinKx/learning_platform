"""Глобальный контекст шаблонов."""

from .github_oauth import github_oauth_configured


def site(request):
    return {
        "github_oauth_enabled": github_oauth_configured(),
    }