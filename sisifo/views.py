import duckdb
from django.contrib.auth import authenticate
from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status, viewsets
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .cart import (
    add_cart_item,
    build_cart_response,
    clear_cart,
    remove_cart_item,
    resolve_cart_user,
    update_cart_item,
)
from .kpis import KPI_REGISTRY, record_daily_visit, record_out_of_stock_event

from .models import (
    Category,
    Composition,
    Delivery,
    DeliveryError,
    FailedPurchase,
    Product,
    Purchase,
    Rating,
    Sesion,
    Supplier,
    User,
)
from .serializers import (
    CategorySerializer,
    CompositionSerializer,
    DeliveryErrorSerializer,
    DeliverySerializer,
    FailedPurchaseSerializer,
    ProductSerializer,
    PurchaseSerializer,
    RatingSerializer,
    SesionSerializer,
    SupplierSerializer,
    UserSerializer,
)


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    filterset_fields = ["name"]
    search_fields = ["name"]
    ordering_fields = ["category_id", "name"]


class SupplierViewSet(viewsets.ModelViewSet):
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    filterset_fields = ["name"]
    search_fields = ["name"]
    ordering_fields = ["supplier_id", "name"]


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.select_related("category", "supplier").all()
    serializer_class = ProductSerializer
    filterset_fields = ["category", "supplier", "price", "cost", "stock", "guarantee"]
    search_fields = ["name", "info"]
    ordering_fields = ["product_id", "name", "price", "cost", "stock", "guarantee"]


class CompositionViewSet(viewsets.ModelViewSet):
    queryset = Composition.objects.select_related("parent", "component").all()
    serializer_class = CompositionSerializer
    filterset_fields = ["parent", "component", "amount"]
    ordering_fields = ["parent", "component", "amount"]


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    filterset_fields = ["role", "purchases", "distance"]
    search_fields = ["name", "role"]
    ordering_fields = ["user_id", "name", "purchases", "distance"]


class RatingViewSet(viewsets.ModelViewSet):
    queryset = Rating.objects.select_related("product", "user").all()
    serializer_class = RatingSerializer
    filterset_fields = ["product", "user", "score"]
    search_fields = ["comment"]
    ordering_fields = ["product", "user", "score"]


class DeliveryViewSet(viewsets.ModelViewSet):
    queryset = Delivery.objects.select_related("customer", "driver").all()
    serializer_class = DeliverySerializer
    filterset_fields = ["customer", "driver", "pay_method", "state"]
    search_fields = ["pay_method", "state"]
    ordering_fields = [
        "delivery_id",
        "datetime",
        "est_delivery_time",
        "real_delivery_time",
    ]


class PurchaseViewSet(viewsets.ModelViewSet):
    queryset = Purchase.objects.select_related(
        "delivery", "delivery__customer", "product"
    ).all()
    serializer_class = PurchaseSerializer
    filterset_fields = ["delivery", "delivery__customer", "product", "amount"]
    search_fields = [
        "delivery__customer__name",
        "product__name",
        "delivery__state",
    ]
    ordering_fields = [
        "id",
        "delivery",
        "delivery__customer",
        "delivery__datetime",
        "product",
        "amount",
    ]


class DeliveryErrorViewSet(viewsets.ModelViewSet):
    queryset = DeliveryError.objects.select_related("delivery", "product").all()
    serializer_class = DeliveryErrorSerializer
    filterset_fields = ["delivery", "product", "damaged", "incorrect"]
    ordering_fields = ["id", "delivery", "product", "damaged", "incorrect"]


class FailedPurchaseViewSet(viewsets.ModelViewSet):
    queryset = FailedPurchase.objects.select_related("user", "delivery").all()
    serializer_class = FailedPurchaseSerializer
    filterset_fields = ["user", "delivery", "error_source"]
    search_fields = ["reason", "user__name", "error_source"]
    ordering_fields = ["id", "created_at", "amount", "error_source"]


class SesionViewSet(viewsets.ReadOnlyModelViewSet):
    """Consulta de sesiones y KPIs de tiempo de respuesta por usuario."""

    queryset = Sesion.objects.select_related("user").all()
    serializer_class = SesionSerializer
    filterset_fields = ["user", "is_active"]
    search_fields = ["user__name"]
    ordering_fields = [
        "sesion_id",
        "started_at",
        "ended_at",
        "request_count",
        "total_response_time_ms",
        "avg_response_time_ms",
    ]


@api_view(["POST"])
def login_view(request):
    """Inicia sesión para un usuario y abre un registro en Sesiones."""
    name = request.data.get("name")
    password = request.data.get("password")

    if not name or not password:
        return Response(
            {"detail": "Se requieren los campos 'name' y 'password'."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = User.objects.filter(name=name).first()
    if user is None:
        auth_user = authenticate(username=name, password=password)
        if auth_user is not None:
            role = (
                User.ROLE_ADMINISTRADOR
                if (auth_user.is_superuser or auth_user.is_staff)
                else User.ROLE_CLIENTE
            )
            user = User.objects.create(
                name=auth_user.username,
                password=auth_user.password,
                role=role,
                purchases=0,
            )
        else:
            return Response(
                {"detail": "Credenciales inválidas."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
    elif not (user.password == password or check_password(password, user.password)):
        return Response(
            {"detail": "Credenciales inválidas."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    sesion = Sesion.objects.create(user=user, is_active=True)
    record_daily_visit()
    request.session["sesion_id"] = sesion.sesion_id
    request.session["sisifo_user_id"] = user.user_id

    return Response(
        {
            "sesion_id": sesion.sesion_id,
            "user_id": user.user_id,
            "name": user.name,
            "role": user.role,
            "started_at": sesion.started_at,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
def logout_view(request):
    """Cierra la sesión activa y detiene el registro de tiempos de respuesta."""
    sesion_id = request.session.get("sesion_id") or request.META.get(
        "HTTP_X_SESSION_ID"
    )

    if not sesion_id:
        return Response(
            {"detail": "No hay una sesión activa asociada."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    sesion = Sesion.objects.filter(sesion_id=sesion_id, is_active=True).first()
    if sesion is None:
        request.session.flush()
        return Response(
            {"detail": "La sesión no existe o ya fue cerrada."},
            status=status.HTTP_404_NOT_FOUND,
        )

    sesion.is_active = False
    sesion.ended_at = timezone.now()
    sesion.save(update_fields=["is_active", "ended_at"])
    request.session.flush()

    return Response(
        {
            "detail": "Sesión cerrada correctamente.",
            "sesion_id": sesion.sesion_id,
            "ended_at": sesion.ended_at,
            "request_count": sesion.request_count,
            "avg_response_time_ms": sesion.avg_response_time_ms,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
def health_check(request):
    """Verifica el estado de DuckDB y Redis dentro del Pod."""
    status = {"django": "ok", "duckdb": "error", "redis": "error"}

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT version()")
            version = cursor.fetchone()[0]
            cursor.execute("SHOW TABLES")
            tables = [r[0] for r in cursor.fetchall()]
        status["duckdb"] = {
            "status": "ok",
            "version": version,
            "database": connection.settings_dict["NAME"],
            "tables": tables,
        }
    except Exception as exc:
        status["duckdb"] = {"status": "error", "detail": str(exc)}

    try:
        cache.set("sisifo_healthcheck", "ok", timeout=30)
        val = cache.get("sisifo_healthcheck")
        status["redis"] = {"status": "ok" if val == "ok" else "error"}
    except Exception as exc:
        status["redis"] = {"status": "error", "detail": str(exc)}

    return Response(status)


@api_view(["GET"])
def kpis_index(request):
    """Lista los KPIs de negocio disponibles en el registro."""
    return Response(
        {"available_kpis": list(KPI_REGISTRY.keys())},
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
def kpi_detail(request, kpi_name):
    """Ejecuta dinámicamente el KPI solicitado desde KPI_REGISTRY."""
    kpi_fn = KPI_REGISTRY.get(kpi_name)
    if kpi_fn is None:
        return Response(
            {
                "detail": f"KPI '{kpi_name}' no encontrado.",
                "available_kpis": list(KPI_REGISTRY.keys()),
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    start_param = request.query_params.get("start_date")
    end_param = request.query_params.get("end_date")

    start_date = parse_date(start_param) if start_param else None
    end_date = parse_date(end_param) if end_param else None

    if (start_param and start_date is None) or (end_param and end_date is None):
        return Response(
            {"detail": "Formato de fecha inválido. Use YYYY-MM-DD."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    result = kpi_fn(start_date=start_date, end_date=end_date)
    return Response(result, status=status.HTTP_200_OK)


@api_view(["GET", "DELETE"])
def cart_detail_view(request, user_id=None):
    """Obtiene o vacía el carrito permanente de un usuario en Redis."""
    user = resolve_cart_user(request, user_id=user_id)
    if user is None:
        return Response(
            {"detail": "Usuario no identificado para el carrito."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if request.method == "DELETE":
        return Response(clear_cart(user), status=status.HTTP_200_OK)

    return Response(build_cart_response(user), status=status.HTTP_200_OK)


@api_view(["POST"])
def cart_add_item_view(request, user_id=None):
    """Agrega un producto al carrito permanente del usuario en Redis."""
    user = resolve_cart_user(request, user_id=user_id)
    if user is None:
        return Response(
            {"detail": "Usuario no identificado para el carrito."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    product_id = request.data.get("product_id")
    amount = request.data.get("amount", 1)
    replace = bool(request.data.get("replace", False))

    try:
        product_id = int(product_id)
        amount = int(amount)
    except (TypeError, ValueError):
        return Response(
            {"detail": "'product_id' y 'amount' deben ser enteros válidos."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if amount <= 0:
        return Response(
            {"detail": "'amount' debe ser mayor a 0."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    product = Product.objects.filter(product_id=product_id).first()
    if product is None:
        return Response(
            {"detail": f"Producto #{product_id} no encontrado."},
            status=status.HTTP_404_NOT_FOUND,
        )

    if product.stock <= 0 or product.stock < amount:
        record_out_of_stock_event()
        return Response(
            {"detail": f"Stock insuficiente para '{product.name}' (disponible: {product.stock})."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    cart_data = add_cart_item(user, product, amount, replace=replace)
    return Response(cart_data, status=status.HTTP_200_OK)


@api_view(["PATCH", "DELETE"])
def cart_item_detail_view(request, product_id, user_id=None):
    """Actualiza la cantidad o elimina un producto del carrito en Redis."""
    user = resolve_cart_user(request, user_id=user_id)
    if user is None:
        return Response(
            {"detail": "Usuario no identificado para el carrito."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if request.method == "DELETE":
        return Response(
            remove_cart_item(user, product_id), status=status.HTTP_200_OK
        )

    amount = request.data.get("amount")
    try:
        amount = int(amount)
    except (TypeError, ValueError):
        return Response(
            {"detail": "'amount' debe ser un entero válido."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response(
        update_cart_item(user, product_id, amount), status=status.HTTP_200_OK
    )


@api_view(["POST"])
def track_visit_view(request):
    """Registra un ingreso diario a la página web en Redis (TTL 1 día)."""
    today_visits = record_daily_visit()
    return Response(
        {"today_visits": today_visits, "ttl_seconds": 86400},
        status=status.HTTP_200_OK,
    )
