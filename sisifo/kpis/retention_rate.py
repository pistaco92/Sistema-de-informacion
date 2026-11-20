from django.db.models import Count, Q

from sisifo.models import User


def calculate_retention_rate(start_date=None, end_date=None):
    """
    Calcula el KPI 'Tasa de Retención':
    (N° de clientes con más de una compra registrada / Total de clientes) * 100.
    """
    customers_qs = User.objects.filter(role=User.ROLE_CLIENTE)
    total_customers = customers_qs.count()

    if start_date is not None or end_date is not None:
        delivery_filter = Q()
        if start_date is not None:
            delivery_filter &= Q(deliveries__datetime__date__gte=start_date)
        if end_date is not None:
            delivery_filter &= Q(deliveries__datetime__date__lte=end_date)

        recurrent_customers = (
            customers_qs.annotate(
                period_deliveries=Count("deliveries", filter=delivery_filter)
            )
            .filter(period_deliveries__gt=1)
            .count()
        )
    else:
        recurrent_customers = (
            customers_qs.annotate(total_deliveries=Count("deliveries"))
            .filter(Q(purchases__gt=1) | Q(total_deliveries__gt=1))
            .count()
        )

    retention_rate_pct = (
        round((recurrent_customers / total_customers) * 100, 2)
        if total_customers > 0
        else 0.0
    )

    if total_customers == 0:
        goal_status = "no_data"
    elif retention_rate_pct >= 40.0:
        goal_status = "stretch"
    elif retention_rate_pct >= 30.0:
        goal_status = "on_target"
    else:
        goal_status = "below_target"

    return {
        "kpi": "retention_rate",
        "period": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        },
        "total_customers": total_customers,
        "recurrent_customers": recurrent_customers,
        "retention_rate_pct": retention_rate_pct,
        "goals": {
            "target_min_pct": 30.0,
            "stretch_min_pct": 40.0,
            "benchmark_range_pct": "25% - 30%",
            "status": goal_status,
        },
    }
