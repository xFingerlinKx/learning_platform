from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET

from apps.contentlib.loader import load_all_directions
from apps.progress.services import progress_map_for_directions


def home(request):
    """Главная страница сайта."""
    directions = load_all_directions()
    return render(
        request,
        "base/home.html",
        {
            "directions": directions,
            "progress_map": progress_map_for_directions(request.user, directions),
        },
    )


@require_GET
def legacy_directions_index(request):
    return redirect("catalog:directions-index", permanent=True)


@require_GET
def legacy_direction_detail(request, slug: str):
    return redirect("catalog:direction-detail", slug=slug, permanent=True)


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