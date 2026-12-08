"""
Capa de Casos de Uso (Use Cases / Screaming Architecture) organizada por Requerimiento Funcional.
"""

from .rf1_auth import (
    AuthUseCaseError,
    authenticate_and_open_session,
    close_active_session,
    register_user,
)
from .rf2_cart import (
    CartUseCaseError,
    add_cart_item,
    build_cart_response,
    clear_cart,
    get_raw_cart,
    remove_cart_item,
    resolve_cart_user,
    save_raw_cart,
    update_cart_item,
)

from .rf2_checkout import (
    CheckoutUseCaseError,
    checkout_cart,
)

__all__ = [
    "AuthUseCaseError",
    "CartUseCaseError",
    "add_cart_item",
    "authenticate_and_open_session",
    "build_cart_response",
    "clear_cart",
    "close_active_session",
    "get_raw_cart",
    "register_user",
    "remove_cart_item",
    "resolve_cart_user",
    "save_raw_cart",
    "update_cart_item",
    "CheckoutUseCaseError",
    "checkout_cart",
]
