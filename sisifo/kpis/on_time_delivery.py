from django.db.models import F

from sisifo.models import Delivery


def calculate_on_time_delivery_rate(start_date=None, end_date=None):
    """
    Calcula el KPI 'Tasa de Entregas a Tiempo (OTIF)' a partir de deliveries:
    (N° entregas con real_delivery_time <= est_delivery_time / total de entregas) * 100.
    """
    deliveries_qs = Delivery.objects.all()

    if start_date is not None:
        deliveries_qs = deliveries_qs.filter(datetime__date__gte=start_date)

    if end_date is not None:
        deliveries_qs = deliveries_qs.filter(datetime__date__lte=end_date)

    total_deliveries = deliveries_qs.count()
    evaluated_qs = deliveries_qs.filter(
        est_delivery_time__isnull=False,
        real_delivery_time__isnull=False,
    )

    on_time_deliveries = evaluated_qs.filter(
        real_delivery_time__lte=F("est_delivery_time")
    ).count()
    late_deliveries = evaluated_qs.filter(
        real_delivery_time__gt=F("est_delivery_time")
    ).count()

    otif_rate_pct = (
        round((on_time_deliveries / total_deliveries) * 100, 2)
        if total_deliveries > 0
        else 0.0
    )

    if total_deliveries == 0:
        goal_status = "no_data"
    elif otif_rate_pct >= 95.0:
        goal_status = "stretch"
    elif otif_rate_pct >= 90.0:
        goal_status = "on_target"
    else:
        goal_status = "below_target"

    return {
        "kpi": "on_time_delivery_otif",
        "period": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        },
        "total_deliveries": total_deliveries,
        "evaluated_deliveries": evaluated_qs.count(),
        "on_time_deliveries": on_time_deliveries,
        "late_deliveries": late_deliveries,
        "otif_rate_pct": otif_rate_pct,
        "goals": {
            "target_min_pct": 90.0,
            "stretch_min_pct": 95.0,
            "benchmark_pct": 90.0,
            "status": goal_status,
        },
    }
