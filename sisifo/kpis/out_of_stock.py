from datetime import date, timedelta

from django.core.cache import cache

from sisifo.models import Product

OUT_OF_STOCK_HISTORY_KEY = "sisifo:out_of_stock:history"
QUARTER_DAYS = 90


def record_out_of_stock_event(target_date=None):
    """Registra un evento sin stock cuando un usuario intenta comprar sin disponibilidad."""
    day = target_date or date.today()
    day_str = day.isoformat()

    history = cache.get(OUT_OF_STOCK_HISTORY_KEY)
    if not isinstance(history, dict):
        history = {}

    history[day_str] = int(history.get(day_str, 0)) + 1

    cutoff = (day - timedelta(days=QUARTER_DAYS - 1)).isoformat()
    history = {d: int(c) for d, c in history.items() if d >= cutoff}
    cache.set(OUT_OF_STOCK_HISTORY_KEY, history, timeout=None)

    return history[day_str]


def calculate_out_of_stock_kpi(start_date=None, end_date=None):
    """
    Calcula el KPI 'Promedio de productos acabados (stock agotado)':
    sum(número de eventos sin stock) / 90 (trimestral).
    """
    total_products = Product.objects.count()
    out_of_stock_qs = Product.objects.filter(stock__lte=0)
    current_out_of_stock = out_of_stock_qs.count()

    history = cache.get(OUT_OF_STOCK_HISTORY_KEY)
    if not isinstance(history, dict):
        history = {}

    filtered_events = 0
    for d_str, count in history.items():
        if start_date and d_str < start_date.isoformat():
            continue
        if end_date and d_str > end_date.isoformat():
            continue
        filtered_events += int(count)

    total_events = filtered_events if filtered_events > 0 else current_out_of_stock
    avg_out_of_stock_90d = round(total_events / QUARTER_DAYS, 2)

    if current_out_of_stock <= 6:
        goal_status = "stretch"
    elif current_out_of_stock <= 15:
        goal_status = "on_target"
    else:
        goal_status = "above_target"

    return {
        "kpi": "out_of_stock",
        "period": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        },
        "total_products": total_products,
        "current_out_of_stock_products": current_out_of_stock,
        "out_of_stock_events_90d": filtered_events,
        "avg_out_of_stock_90d": avg_out_of_stock_90d,
        "goals": {
            "target_max": 15,
            "stretch_max": 6,
            "benchmark_max": 25,
            "status": goal_status,
        },
    }
