from datetime import date, timedelta

from django.core.cache import cache

DAILY_VISIT_KEY_PREFIX = "sisifo:daily_visits"
HISTORY_KEY = "sisifo:daily_visits:history"
ONE_DAY_SECONDS = 86400
MONTH_DAYS = 30


def _daily_key(target_date):
    return f"{DAILY_VISIT_KEY_PREFIX}:{target_date.isoformat()}"


def record_daily_visit(target_date=None):
    """
    Incrementa el contador entero diario de ingresos en Redis con vencimiento de 1 día (86400s).
    Al cambiar el día o expirar, se crea automáticamente un nuevo contador entero.
    También mantiene el historial de los últimos 30 días para el cálculo mensual.
    """
    day = target_date or date.today()
    day_str = day.isoformat()
    key = _daily_key(day)

    cache.add(key, 0, timeout=ONE_DAY_SECONDS)
    try:
        today_count = int(cache.incr(key))
    except ValueError:
        today_count = int(cache.get(key) or 0) + 1
        cache.set(key, today_count, timeout=ONE_DAY_SECONDS)

    history = cache.get(HISTORY_KEY)
    if not isinstance(history, dict):
        history = {}

    history[day_str] = today_count

    cutoff = (day - timedelta(days=MONTH_DAYS - 1)).isoformat()
    history = {d: int(c) for d, c in history.items() if d >= cutoff}
    cache.set(HISTORY_KEY, history, timeout=None)

    return today_count


def calculate_daily_web_visits(start_date=None, end_date=None):
    """
    Calcula el KPI 'Promedio de ingresos diarios a la página web':
    (N° de ingresos diarios / 30).
    """
    today = date.today()
    today_key = _daily_key(today)
    today_visits = int(cache.get(today_key) or 0)

    history = cache.get(HISTORY_KEY)
    if not isinstance(history, dict):
        history = {}

    if today_visits > 0 and today.isoformat() not in history:
        history[today.isoformat()] = today_visits

    filtered = {}
    for d_str, count in history.items():
        if start_date and d_str < start_date.isoformat():
            continue
        if end_date and d_str > end_date.isoformat():
            continue
        filtered[d_str] = int(count)

    total_visits = sum(filtered.values())
    average_daily_visits = round(total_visits / MONTH_DAYS, 2)

    if total_visits >= 20000:
        goal_status = "stretch"
    elif total_visits >= 15000:
        goal_status = "on_target"
    else:
        goal_status = "below_target"

    return {
        "kpi": "daily_web_visits",
        "today_date": today.isoformat(),
        "today_visits": today_visits,
        "today_ttl_seconds": ONE_DAY_SECONDS,
        "total_visits_30d": total_visits,
        "average_daily_visits": average_daily_visits,
        "daily_breakdown": [
            {"date": d, "visits": c} for d, c in sorted(filtered.items())
        ],
        "goals": {
            "target_min": 15000,
            "stretch_min": 20000,
            "benchmark": 25000,
            "status": goal_status,
        },
    }
