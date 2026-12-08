"""
RF 2.2 / RF 2.3: Procesamiento de compra (checkout) desde el carrito en Redis.
"""

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from sisifo.kpis import record_out_of_stock_event
from sisifo.models import Delivery, FailedPurchase, Product, Purchase, User
from sisifo.use_cases.rf2_cart import get_raw_cart, save_raw_cart

VALID_PAY_METHODS = {"Debito", "Credito", "Mercado Libre"}


class CheckoutUseCaseError(Exception):
    def __init__(self, detail, status_code=400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _pick_driver():
    """Selecciona el repartidor con menor carga de entregas activas."""
    return (
        User.objects.filter(role=User.ROLE_REPARTIDOR)
        .annotate(
            active_deliveries=Count(
                "driver_deliveries",
                filter=~Q(driver_deliveries__state="entregado"),
            )
        )
        .order_by("active_deliveries", "user_id")
        .first()
    )


def _record_failed(user, error_source, reason, amount=0):
    FailedPurchase.objects.create(
        user=user,
        delivery=None,
        error_source=error_source,
        reason=reason,
        amount=max(0, int(amount)),
    )


def checkout_cart(
    user,
    pay_method,
    selected_items=None,
    distance_meters=None,
    card_number="",
    expiry_date="",
    cvv="",
):
    """
    Convierte los ítems del carrito en Redis en una Delivery + filas de Purchase,
    asigna repartidor, descuenta stock, actualiza métricas del usuario y limpia
    los ítems comprados del carrito.
    """
    if user is None:
        raise CheckoutUseCaseError("Usuario no identificado para confirmar la compra.", 400)

    raw_cart = get_raw_cart(user.user_id)
    if not raw_cart and not selected_items:
        raise CheckoutUseCaseError("El carrito está vacío.", 400)

    # Normalizar ítems a comprar: [{product_id, amount}]
    items_to_buy = []
    if isinstance(selected_items, list) and len(selected_items) > 0:
        for entry in selected_items:
            try:
                pid = int(entry.get("product_id"))
                qty = int(entry.get("amount", 1))
            except (TypeError, ValueError, AttributeError):
                raise CheckoutUseCaseError("Formato de productos inválido.", 400)
            if qty <= 0:
                raise CheckoutUseCaseError("La cantidad debe ser mayor a 0.", 400)
            items_to_buy.append((pid, qty))
    else:
        for pid_str, qty in raw_cart.items():
            if int(qty) > 0:
                items_to_buy.append((int(pid_str), int(qty)))

    if not items_to_buy:
        raise CheckoutUseCaseError("No hay productos seleccionados para comprar.", 400)

    # Cargar productos desde DuckDB para validar precios y stock
    product_ids = [pid for pid, _ in items_to_buy]
    products_by_id = {
        p.product_id: p for p in Product.objects.filter(product_id__in=product_ids)
    }

    total_amount = 0
    for pid, qty in items_to_buy:
        prod = products_by_id.get(pid)
        if prod is not None:
            total_amount += prod.price * qty

    # 1. Validar método y datos de pago
    if pay_method not in VALID_PAY_METHODS:
        _record_failed(
            user,
            FailedPurchase.ERROR_USUARIO,
            f"Método de pago inválido: {pay_method}",
            total_amount,
        )
        raise CheckoutUseCaseError("Método de pago inválido.", 400)

    if pay_method in {"Debito", "Credito"}:
        digits = "".join(str(card_number or "").split())
        if digits and (len(digits) < 12 or not digits.isdigit()):
            _record_failed(
                user,
                FailedPurchase.ERROR_USUARIO,
                "Datos de tarjeta inválidos",
                total_amount,
            )
            raise CheckoutUseCaseError("Datos de tarjeta inválidos.", 400)
        if cvv and (len(str(cvv).strip()) not in {3, 4} or not str(cvv).strip().isdigit()):
            _record_failed(
                user,
                FailedPurchase.ERROR_USUARIO,
                "CVV inválido",
                total_amount,
            )
            raise CheckoutUseCaseError("CVV inválido.", 400)

    # 2. Validar existencia y stock suficiente de cada unidad
    for pid, qty in items_to_buy:
        prod = products_by_id.get(pid)
        if prod is None:
            _record_failed(
                user,
                FailedPurchase.ERROR_SISTEMA,
                f"Producto #{pid} no encontrado al confirmar",
                total_amount,
            )
            raise CheckoutUseCaseError(f"Producto #{pid} no encontrado.", 404)

        if prod.stock < qty:
            record_out_of_stock_event()
            _record_failed(
                user,
                FailedPurchase.ERROR_SISTEMA,
                f"Stock insuficiente para '{prod.name}' (disponible: {prod.stock})",
                total_amount,
            )
            raise CheckoutUseCaseError(
                f"Unidades no disponibles para '{prod.name}'.", 400
            )

    # 3. Verificar repartidor disponible
    driver = _pick_driver()
    if driver is None:
        _record_failed(
            user,
            FailedPurchase.ERROR_SISTEMA,
            "No hay repartidores disponibles para asignar el pedido",
            total_amount,
        )
        raise CheckoutUseCaseError("No hay repartidores disponibles.", 400)

    # 4. Calcular distancia en metros y tiempo estimado de entrega (misma fórmula que seed_all.py)
    effective_distance = user.distance if user.distance is not None else 3000
    if distance_meters is not None:
        try:
            effective_distance = max(0, int(round(float(distance_meters))))
        except (TypeError, ValueError):
            pass

    est_minutes = int(round(20 + (effective_distance / 1000.0) * 3))

    # 5. Persistir Delivery, Purchases, descuento de stock y actualización de User
    with transaction.atomic():
        delivery = Delivery.objects.create(
            customer=user,
            driver=driver,
            pay_method=pay_method,
            state="pendiente",
            datetime=timezone.now(),
            est_delivery_time=est_minutes,
            real_delivery_time=None,
        )

        # Agrupar cantidades si viniera el mismo product_id repetido (por UniqueConstraint)
        aggregated = {}
        for pid, qty in items_to_buy:
            aggregated[pid] = aggregated.get(pid, 0) + qty

        for pid, qty in aggregated.items():
            prod = products_by_id[pid]
            Purchase.objects.create(
                delivery=delivery,
                product=prod,
                amount=qty,
            )
            prod.stock = max(0, prod.stock - qty)
            prod.save(update_fields=["stock"])

        user.purchases = (user.purchases or 0) + 1
        update_fields = ["purchases"]
        if distance_meters is not None:
            user.distance = effective_distance
            update_fields.append("distance")
        user.save(update_fields=update_fields)

    # 6. Quitar del carrito en Redis solo los productos comprados
    for pid in aggregated.keys():
        raw_cart.pop(str(pid), None)
    save_raw_cart(user.user_id, raw_cart)

    return {
        "delivery_id": delivery.delivery_id,
        "customer_id": user.user_id,
        "driver_id": driver.user_id,
        "driver_name": driver.name,
        "pay_method": delivery.pay_method,
        "state": delivery.state,
        "est_delivery_time": delivery.est_delivery_time,
        "distance_meters": effective_distance,
        "total_amount": total_amount,
    }