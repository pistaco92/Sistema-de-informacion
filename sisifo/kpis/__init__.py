from .daily_visits import calculate_daily_web_visits, record_daily_visit
from .delivery_condition import calculate_good_condition_delivery_rate
from .on_time_delivery import calculate_on_time_delivery_rate
from .out_of_stock import calculate_out_of_stock_kpi, record_out_of_stock_event
from .profit_margin import calculate_gross_profit_margin
from .response_latency import (
    calculate_user_response_latency,
    record_session_response_time,
)
from .retention_rate import calculate_retention_rate
from .transaction_errors import calculate_transaction_error_rate

KPI_REGISTRY = {
    "transaction-error-rate": calculate_transaction_error_rate,
    "user-response-latency": calculate_user_response_latency,
    "daily-web-visits": calculate_daily_web_visits,
    "good-condition-deliveries": calculate_good_condition_delivery_rate,
    "on-time-delivery": calculate_on_time_delivery_rate,
    "out-of-stock": calculate_out_of_stock_kpi,
    "retention-rate": calculate_retention_rate,
    "gross-profit-margin": calculate_gross_profit_margin,
}

__all__ = [
    "KPI_REGISTRY",
    "calculate_daily_web_visits",
    "calculate_good_condition_delivery_rate",
    "calculate_gross_profit_margin",
    "calculate_on_time_delivery_rate",
    "calculate_out_of_stock_kpi",
    "calculate_retention_rate",
    "calculate_transaction_error_rate",
    "calculate_user_response_latency",
    "record_daily_visit",
    "record_out_of_stock_event",
    "record_session_response_time",
]
