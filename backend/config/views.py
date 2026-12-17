from django.http import JsonResponse

def csrf_failure(request, reason=""):
    """Réponse JSON homogène avec le reste de l'API quand le jeton CSRF est absent ou invalide."""
    return JsonResponse(
        {"code": "csrf_failed", "detail": "Jeton CSRF manquant ou invalide. Rechargez la page."}, status=403
    )
