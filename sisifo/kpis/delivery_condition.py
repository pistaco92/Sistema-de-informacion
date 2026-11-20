from django.db.models import Q

from sisifo.models import Delivery, DeliveryError


def calculate_good_condition_delivery_rate(start_date=None, end_date=None):
    """
    Calcula el KPI 'Tasa de entregas en buenas condiciones' a partir de
    deliveries y delivery_errors:
    (N° entregas con productos correctos y sin daños / total de entregas realizadas) * 100.
    """
    deliveries_qs = Delivery.objects.all()
    errors_qs = DeliveryError.objects.all()

    if start_date is not None:
        deliveries_qs = deliveries_qs.filter(datetime__date__gte=start_date)
        errors_qs = errors_qs.filter(delivery__datetime__date__gte=start_date)

    if end_date is not None:
        deliveries_qs = deliveries_qs.filter(datetime__date__lte=end_date)
        errors_qs = errors_qs.filter(delivery__datetime__date__lte=end_date)

    total_deliveries = deliveries_qs.count()
    damaged_deliveries = (
        errors_qs.filter(damaged=True).values("delivery_id").distinct().count()
    )
    incorrect_deliveries = (
        errors_qs.filter(incorrect=True).values("delivery_id").distinct().count()
    )
    deliveries_with_errors = (
        errors_qs.filter(Q(damaged=True) | Q(incorrect=True))
        .values("delivery_id")
        .distinct()
        .count()
    )

    good_condition_deliveries = max(total_deliveries - deliveries_with_errors, 0)
    good_condition_rate_pct = (
        round((good_condition_deliveries / total_deliveries) * 100, 2)
        if total_deliveries > 0
        else 0.0
    )

    if total_deliveries == 0:
        goal_status = "no_data"
    elif good_condition_rate_pct >= 95.0:
        goal_status = "stretch"
    elif good_condition_rate_pct >= 90.0:
        goal_status = "on_target"
    else:
        goal_status = "below_target"

    return {
        "kpi": "good_condition_deliveries",
        "period": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        },
        "total_deliveries": total_deliveries,
        "good_condition_deliveries": good_condition_deliveries,
        "deliveries_with_errors": deliveries_with_errors,
        "good_condition_rate_pct": good_condition_rate_pct,
        "breakdown": {
            "damaged_deliveries": damaged_deliveries,
            "incorrect_deliveries": incorrect_deliveries,
        },
        "goals": {
            "target_min_pct": 90.0,
            "stretch_min_pct": 95.0,
            "benchmark_pct": 90.0,
            "status": goal_status,
        },
    }
