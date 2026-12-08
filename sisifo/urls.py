from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CategoryViewSet,
    CompositionViewSet,
    DeliveryErrorViewSet,
    DeliveryViewSet,
    FailedPurchaseViewSet,
    ProductViewSet,
    PurchaseViewSet,
    RatingViewSet,
    SesionViewSet,
    SupplierViewSet,
    UserViewSet,
    cart_add_item_view,
    cart_detail_view,
    cart_item_detail_view,
    health_check,
    kpi_detail,
    kpis_index,
    login_view,
    logout_view,
    signup_view,
    track_visit_view,
    cart_checkout_view,
    user_profile_update_view,
)

router = DefaultRouter()
router.register(r"categories", CategoryViewSet, basename="category")
router.register(r"suppliers", SupplierViewSet, basename="supplier")
router.register(r"products", ProductViewSet, basename="product")
router.register(r"compositions", CompositionViewSet, basename="composition")
router.register(r"users", UserViewSet, basename="user")
router.register(r"ratings", RatingViewSet, basename="rating")
router.register(r"deliveries", DeliveryViewSet, basename="delivery")
router.register(r"purchases", PurchaseViewSet, basename="purchase")
router.register(r"delivery-errors", DeliveryErrorViewSet, basename="delivery-error")
router.register(r"failed-purchases", FailedPurchaseViewSet, basename="failed-purchase")
router.register(r"sesiones", SesionViewSet, basename="sesion")

urlpatterns = [
    path("health/", health_check, name="health-check"),
    path("auth/signup/", signup_view, name="auth-signup"),
    path("auth/login/", login_view, name="auth-login"),
    path("auth/logout/", logout_view, name="auth-logout"),
    path("users/<int:user_id>/profile/", user_profile_update_view, name="user-profile-update"),
    path("kpis/", kpis_index, name="kpi-index"),
    path("kpis/<str:kpi_name>/", kpi_detail, name="kpi-detail"),
    path("visits/track/", track_visit_view, name="track-visit"),
    path("cart/", cart_detail_view, name="cart-detail"),
    path("cart/items/", cart_add_item_view, name="cart-add-item"),
    path(
        "cart/items/<int:product_id>/",
        cart_item_detail_view,
        name="cart-item-detail",
    ),
    path("cart/checkout/", cart_checkout_view, name="cart-checkout"),
    path("users/<int:user_id>/cart/checkout/", cart_checkout_view, name="user-cart-checkout"),
    path(
        "users/<int:user_id>/cart/",
        cart_detail_view,
        name="user-cart-detail",
    ),
    path(
        "users/<int:user_id>/cart/items/",
        cart_add_item_view,
        name="user-cart-add-item",
    ),
    path(
        "users/<int:user_id>/cart/items/<int:product_id>/",
        cart_item_detail_view,
        name="user-cart-item-detail",
    ),
    path("", include(router.urls)),
]
