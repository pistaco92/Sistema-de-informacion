import logging
import time

from sisifo.kpis import record_session_response_time

logger = logging.getLogger("django.request_time")


class ResponseTimeMiddleware:
    """Middleware que mide el tiempo de respuesta y lo delega al servicio de sesiones."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.perf_counter()
        response = self.get_response(request)
        duration_ms = (time.perf_counter() - start_time) * 1000

        response["Server-Timing"] = f"total;dur={duration_ms:.2f}"
        response["X-Response-Time"] = f"{duration_ms:.2f}ms"

        logger.info(
            "method=%s path=%s status=%s duration=%.2fms",
            request.method,
            request.get_full_path(),
            response.status_code,
            duration_ms,
        )

        sesion_id = None
        if hasattr(request, "session"):
            sesion_id = request.session.get("sesion_id")
        if not sesion_id:
            sesion_id = request.META.get("HTTP_X_SESSION_ID")

        if sesion_id:
            record_session_response_time(sesion_id, duration_ms)

        return response
