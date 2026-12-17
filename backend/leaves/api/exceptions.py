from django.core.exceptions import ObjectDoesNotExist
from django_fsm import ConcurrentTransition, TransitionNotAllowed
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from ..exceptions import BusinessRuleError


def business_exception_handler(exc, context):
    """Format unique des erreurs métier : {"code": "...", "detail": "..."}."""
    if isinstance(exc, BusinessRuleError):
        return Response({"code": exc.code, "detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, (TransitionNotAllowed, ConcurrentTransition)):
        return Response(
            {"code": "conflict", "detail": "La demande a changé d'état entre-temps. Rechargez la page."},
            status=status.HTTP_409_CONFLICT,
        )
    if isinstance(exc, ObjectDoesNotExist):
        return Response({"code": "not_found", "detail": "Ressource introuvable."}, status=status.HTTP_404_NOT_FOUND)

    response = exception_handler(exc, context)
    if response is not None and isinstance(response.data, dict) and "detail" in response.data:
        response.data.setdefault("code", getattr(exc, "default_code", "error"))
    return response
