from django.db import connection
from django.http import Http404, JsonResponse
from django.shortcuts import render

from .directions import HOME_DIRECTIONS


def home(request):
    """Главная страница сайта."""
    return render(request, "base/home.html", {"directions": HOME_DIRECTIONS})


def directions_index(request):
    """Список направлений (заглушка каталога)."""
    return render(request, "base/directions_index.html", {"directions": HOME_DIRECTIONS})


def direction_coming_soon(request, slug: str):
    """Страница направления до запуска каталога."""
    direction = next((d for d in HOME_DIRECTIONS if d.slug == slug), None)
    if direction is None:
        raise Http404
    return render(request, "base/directions_coming_soon.html", {"direction": direction})


def progress_stub(request):
    """Заглушка «Мой прогресс» (приложение progress — в следующих PR)."""
    return render(request, "base/progress_stub.html")


def healthz(request):
    """Health check endpoint без обращения к БД."""
    return JsonResponse({"status": "ok"})


def readyz(request):
    """Readiness check с проверкой БД."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ready", "database": "ok"})
    except Exception as e:
        return JsonResponse({"status": "not_ready", "database": str(e)}, status=503)
