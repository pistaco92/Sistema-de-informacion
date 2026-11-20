from django.core.cache import cache

from sisifo.models import Product, Sesion, User

CART_KEY_PREFIX = "sisifo:cart:user"


def _cart_key(user_id):
    return f"{CART_KEY_PREFIX}:{int(user_id)}"


def resolve_cart_user(request, user_id=None):
    """
    Resuelve el usuario dueño del carrito a partir de:
    1. user_id explícito (URL, query param o body)
    2. sisifo_user_id en la sesión HTTP de Django
    3. Cabecera X-Session-Id asociada a una Sesion
    """
    candidate_id = (
        user_id
        or request.query_params.get("user_id")
        or (request.data.get("user_id") if isinstance(request.data, dict) else None)
    )

    if not candidate_id and hasattr(request, "session"):
        candidate_id = request.session.get("sisifo_user_id")

    if not candidate_id:
        sesion_id = request.META.get("HTTP_X_SESSION_ID")
        if sesion_id:
            try:
                sesion = Sesion.objects.filter(sesion_id=int(sesion_id)).first()
                if sesion is not None:
                    candidate_id = sesion.user_id
            except (TypeError, ValueError):
                pass

    if not candidate_id:
        return None

    try:
        return User.objects.filter(user_id=int(candidate_id)).first()
    except (TypeError, ValueError):
        return None


def get_raw_cart(user_id):
    """Obtiene el diccionario {str(product_id): amount} desde Redis."""
    data = cache.get(_cart_key(user_id))
    return dict(data) if isinstance(data, dict) else {}


def save_raw_cart(user_id, cart_dict):
    """Guarda el carrito permanentemente en Redis (timeout=None)."""
    cache.set(_cart_key(user_id), cart_dict, timeout=None)


def build_cart_response(user):
    """Construye la vista detallada del carrito con precios y subtotales desde DuckDB."""
    raw_cart = get_raw_cart(user.user_id)
    product_ids = [int(pid) for pid in raw_cart.keys()]

    products_by_id = {
        p.product_id: p
        for p in Product.objects.filter(product_id__in=product_ids)
    }

    items = []
    total_items = 0
    total_amount = 0

    for pid_str, amount in raw_cart.items():
        pid = int(pid_str)
        product = products_by_id.get(pid)
        if product is None:
            continue
        subtotal = product.price * amount
        total_items += amount
        total_amount += subtotal
        items.append(
            {
                "product_id": product.product_id,
                "name": product.name,
                "price": product.price,
                "amount": amount,
                "subtotal": subtotal,
                "stock": product.stock,
            }
        )

    return {
        "user_id": user.user_id,
        "user_name": user.name,
        "persistent": True,
        "total_items": total_items,
        "total_amount": total_amount,
        "items": items,
    }


def add_cart_item(user, product, amount, replace=False):
    raw_cart = get_raw_cart(user.user_id)
    key = str(product.product_id)
    current = raw_cart.get(key, 0)
    new_amount = amount if replace else current + amount
    raw_cart[key] = new_amount
    save_raw_cart(user.user_id, raw_cart)
    return build_cart_response(user)


def update_cart_item(user, product_id, amount):
    raw_cart = get_raw_cart(user.user_id)
    key = str(product_id)
    if amount <= 0:
        raw_cart.pop(key, None)
    else:
        raw_cart[key] = amount
    save_raw_cart(user.user_id, raw_cart)
    return build_cart_response(user)


def remove_cart_item(user, product_id):
    raw_cart = get_raw_cart(user.user_id)
    raw_cart.pop(str(product_id), None)
    save_raw_cart(user.user_id, raw_cart)
    return build_cart_response(user)


def clear_cart(user):
    save_raw_cart(user.user_id, {})
    return build_cart_response(user)
