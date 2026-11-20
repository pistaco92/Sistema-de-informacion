from sisifo.models import Delivery, FailedPurchase


def calculate_transaction_error_rate(start_date=None, end_date=None):
    """
    Calcula el KPI 'Tasa de Errores de Transacción':
    (N° transacciones fallidas por error de usuario o sistema / N° total de intentos de venta) * 100.
    """
    deliveries_qs = Delivery.objects.all()
    failed_qs = FailedPurchase.objects.all()

    if start_date is not None:
        deliveries_qs = deliveries_qs.filter(datetime__date__gte=start_date)
        failed_qs = failed_qs.filter(created_at__date__gte=start_date)

    if end_date is not None:
        deliveries_qs = deliveries_qs.filter(datetime__date__lte=end_date)
        failed_qs = failed_qs.filter(created_at__date__lte=end_date)

    successful_transactions = deliveries_qs.count()
    failed_transactions = failed_qs.count()
    total_attempts = successful_transactions + failed_transactions

    user_errors = failed_qs.filter(
        error_source=FailedPurchase.ERROR_USUARIO
    ).count()
    system_errors = failed_qs.filter(
        error_source=FailedPurchase.ERROR_SISTEMA
    ).count()

    rate_pct = (
        round((failed_transactions / total_attempts) * 100, 2)
        if total_attempts > 0
        else 0.0
    )

    if rate_pct <= 0.5:
        goal_status = "stretch"
    elif rate_pct <= 2.0:
        goal_status = "on_target"
    else:
        goal_status = "above_target"

    return {
        "kpi": "transaction_error_rate",
        "period": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        },
        "total_attempts": total_attempts,
        "successful_transactions": successful_transactions,
        "failed_transactions": failed_transactions,
        "transaction_error_rate_pct": rate_pct,
        "goals": {
            "target_max_pct": 2.0,
            "stretch_max_pct": 0.5,
            "benchmark_pct": 1.5,
            "status": goal_status,
        },
        "breakdown": {
            "user_errors": user_errors,
            "system_errors": system_errors,
        },
    }
