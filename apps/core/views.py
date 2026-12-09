from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render


def home(request):
    """Главная страница сайта."""
    return render(request, "base/home.html")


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
