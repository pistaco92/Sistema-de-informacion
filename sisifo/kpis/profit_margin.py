from sisifo.models import Purchase

CHILE_IVA_FACTOR = 1.19


def calculate_gross_profit_margin(start_date=None, end_date=None):
    """
    Calcula el KPI 'Tasa de Beneficio promedio por venta (bruto)':
    ((Ingresos - Costo total con IVA 19%) / Ingresos) * 100.
    """
    purchases_qs = Purchase.objects.select_related("product", "delivery").all()

    if start_date is not None:
        purchases_qs = purchases_qs.filter(delivery__datetime__date__gte=start_date)
    if end_date is not None:
        purchases_qs = purchases_qs.filter(delivery__datetime__date__lte=end_date)

    total_revenue = 0.0
    total_net_cost = 0.0
    total_items_sold = 0

    for purchase in purchases_qs:
        amount = purchase.amount
        total_items_sold += amount
        total_revenue += purchase.product.price * amount
        total_net_cost += purchase.product.cost * amount

    total_cost_with_iva = round(total_net_cost * CHILE_IVA_FACTOR, 2)
    gross_profit = round(total_revenue - total_cost_with_iva, 2)
    gross_profit_margin_pct = (
        round((gross_profit / total_revenue) * 100, 2)
        if total_revenue > 0
        else 0.0
    )

    if total_revenue == 0:
        goal_status = "no_data"
    elif gross_profit_margin_pct >= 15.0:
        goal_status = "stretch"
    elif gross_profit_margin_pct >= 5.0:
        goal_status = "on_target"
    else:
        goal_status = "below_target"

    return {
        "kpi": "gross_profit_margin",
        "period": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        },
        "total_items_sold": total_items_sold,
        "total_revenue": round(total_revenue, 2),
        "total_net_cost": round(total_net_cost, 2),
        "iva_rate_pct": 19.0,
        "total_cost_with_iva": total_cost_with_iva,
        "gross_profit": gross_profit,
        "gross_profit_margin_pct": gross_profit_margin_pct,
        "goals": {
            "target_min_pct": 5.0,
            "stretch_min_pct": 15.0,
            "benchmark_pct": 5.0,
            "status": goal_status,
        },
    }
