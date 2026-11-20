import json
import logging

from sisifo.models import Sesion

logger = logging.getLogger("django.request_time")


def record_session_response_time(sesion_id, duration_ms):
    """
    Registra el tiempo de respuesta (ms) en una sesión activa de usuario.
    Si la sesión fue cerrada (is_active=False) o no existe, no registra nada.
    """
    try:
        sesion_id_int = int(sesion_id)
    except (TypeError, ValueError):
        return False

    try:
        sesion = Sesion.objects.filter(
            sesion_id=sesion_id_int, is_active=True
        ).first()
        if sesion is None:
            return False

        try:
            times = json.loads(sesion.response_times or "[]")
        except (TypeError, ValueError):
            times = []

        rounded_ms = round(duration_ms, 2)
        times.append(rounded_ms)

        sesion.response_times = json.dumps(times)
        sesion.request_count += 1
        sesion.total_response_time_ms = round(
            sesion.total_response_time_ms + rounded_ms, 2
        )
        sesion.avg_response_time_ms = round(
            sesion.total_response_time_ms / sesion.request_count, 2
        )
        sesion.save(
            update_fields=[
                "response_times",
                "request_count",
                "total_response_time_ms",
                "avg_response_time_ms",
            ]
        )
        return True
    except Exception as exc:
        logger.warning(
            "No se pudo registrar el tiempo en Sesion #%s: %s",
            sesion_id,
            exc,
        )
        return False


def calculate_user_response_latency(start_date=None, end_date=None):
    """
    Calcula el KPI de demora de tiempo de respuesta por usuario a partir de la tabla sesiones.
    """
    sesiones_qs = Sesion.objects.select_related("user").all()

    if start_date is not None:
        sesiones_qs = sesiones_qs.filter(started_at__date__gte=start_date)
    if end_date is not None:
        sesiones_qs = sesiones_qs.filter(started_at__date__lte=end_date)

    by_user = {}
    total_requests = 0
    total_response_time_ms = 0.0
    total_sessions = 0
    active_sessions = 0

    for sesion in sesiones_qs:
        total_sessions += 1
        if sesion.is_active:
            active_sessions += 1

        total_requests += sesion.request_count
        total_response_time_ms += sesion.total_response_time_ms

        uid = sesion.user_id
        if uid not in by_user:
            by_user[uid] = {
                "user_id": uid,
                "user_name": sesion.user.name,
                "sessions_count": 0,
                "active_sessions": 0,
                "total_requests": 0,
                "total_response_time_ms": 0.0,
                "avg_response_time_ms": 0.0,
            }

        entry = by_user[uid]
        entry["sessions_count"] += 1
        if sesion.is_active:
            entry["active_sessions"] += 1
        entry["total_requests"] += sesion.request_count
        entry["total_response_time_ms"] = round(
            entry["total_response_time_ms"] + sesion.total_response_time_ms, 2
        )

    users_summary = []
    for entry in by_user.values():
        if entry["total_requests"] > 0:
            entry["avg_response_time_ms"] = round(
                entry["total_response_time_ms"] / entry["total_requests"], 2
            )
        users_summary.append(entry)

    global_avg_ms = (
        round(total_response_time_ms / total_requests, 2)
        if total_requests > 0
        else 0.0
    )

    if total_requests == 0:
        goal_status = "no_data"
    elif global_avg_ms <= 1500.0:
        goal_status = "stretch"
    elif global_avg_ms <= 3000.0:
        goal_status = "on_target"
    else:
        goal_status = "above_target"

    return {
        "kpi": "user_response_latency",
        "period": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        },
        "total_sessions": total_sessions,
        "active_sessions": active_sessions,
        "total_requests": total_requests,
        "global_avg_response_time_ms": global_avg_ms,
        "goals": {
            "target_max_ms": 3000.0,
            "stretch_max_ms": 1500.0,
            "benchmark_range_ms": "2500 - 3500",
            "status": goal_status,
        },
        "by_user": users_summary,
    }
