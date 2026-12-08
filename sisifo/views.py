from django.core.cache import cache
from django.db import connection, transaction
from django.utils.dateparse import parse_date
from rest_framework import status, viewsets
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.contrib.auth.hashers import make_password

from .kpis import KPI_REGISTRY, record_daily_visit
from .use_cases import (
    AuthUseCaseError,
    CartUseCaseError,
    CheckoutUseCaseError,
    add_cart_item,
    authenticate_and_open_session,
    build_cart_response,
    clear_cart,
    close_active_session,
    register_user,
    remove_cart_item,
    resolve_cart_user,
    update_cart_item,
    checkout_cart,
)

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

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        update_fields = []

        if "state" in request.data and request.data.get("state"):
            instance.state = str(request.data.get("state")).strip()
            update_fields.append("state")

        if "real_delivery_time" in request.data:
            raw_real = request.data.get("real_delivery_time")
            instance.real_delivery_time = (
                int(raw_real) if raw_real is not None and raw_real != "" else None
            )
            update_fields.append("real_delivery_time")

        if "pay_method" in request.data:
            instance.pay_method = request.data.get("pay_method")
            update_fields.append("pay_method")

        if update_fields:
            with transaction.atomic():
                instance.save(update_fields=update_fields)

        serializer = self.get_serializer(instance)
        return Response(serializer.data, status=status.HTTP_200_OK)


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
def signup_view(request):
    """RF 1: Registra un usuario nuevo acorde a su rol (cliente, repartidor, administrador)."""
    try:
        user = register_user(
            name=request.data.get("name"),
            password=request.data.get("password"),
            role=request.data.get("role", User.ROLE_CLIENTE),
            distance=request.data.get("distance"),
        )
    except AuthUseCaseError as exc:
        return Response({"detail": exc.detail}, status=exc.status_code)

    return Response(
        {
            "user_id": user.user_id,
            "name": user.name,
            "role": user.role,
            "purchases": user.purchases,
            "distance": user.distance,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
def login_view(request):
    """RF 1: Inicia sesión para un usuario y abre un registro en Sesiones."""
    try:
        user, sesion = authenticate_and_open_session(
            name=request.data.get("name"),
            password=request.data.get("password"),
        )
    except AuthUseCaseError as exc:
        return Response({"detail": exc.detail}, status=exc.status_code)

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
    """RF 1: Cierra la sesión activa y detiene el registro de tiempos de respuesta."""
    sesion_id = request.session.get("sesion_id") or request.META.get(
        "HTTP_X_SESSION_ID"
    )
    try:
        sesion = close_active_session(sesion_id)
    except AuthUseCaseError as exc:
        if exc.status_code == 404:
            request.session.flush()
        return Response({"detail": exc.detail}, status=exc.status_code)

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
    """RF 2.2: Agrega un producto al carrito permanente del usuario en Redis."""
    user = resolve_cart_user(request, user_id=user_id)
    if user is None:
        return Response(
            {"detail": "Usuario no identificado para el carrito."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        cart_data = add_cart_item(
            user=user,
            product_id=request.data.get("product_id"),
            amount=request.data.get("amount", 1),
            replace=bool(request.data.get("replace", False)),
        )
    except CartUseCaseError as exc:
        return Response({"detail": exc.detail}, status=exc.status_code)

    return Response(cart_data, status=status.HTTP_200_OK)


@api_view(["PATCH", "DELETE"])
def cart_item_detail_view(request, product_id, user_id=None):
    """RF 2.2: Actualiza la cantidad o elimina un producto del carrito en Redis."""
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

    try:
        cart_data = update_cart_item(user, product_id, request.data.get("amount"))
    except CartUseCaseError as exc:
        return Response({"detail": exc.detail}, status=exc.status_code)

    return Response(cart_data, status=status.HTTP_200_OK)


@api_view(["POST"])
def track_visit_view(request):
    """Registra un ingreso diario a la página web en Redis (TTL 1 día)."""
    today_visits = record_daily_visit()
    return Response(
        {"today_visits": today_visits, "ttl_seconds": 86400},
        status=status.HTTP_200_OK,
    )

@api_view(["POST"])
def cart_checkout_view(request, user_id=None):
    """RF 2.2 / RF 2.3: Confirma la compra del carrito en Redis y asigna repartidor."""
    if not user_id: user_id = request.data.get("user_id")
    user = resolve_cart_user(request, user_id=user_id)
    try:
        result = checkout_cart(
            user=user,
            pay_method=request.data.get("pay_method"),
            selected_items=request.data.get("items"),
            distance_meters=request.data.get("distance_meters"),
            card_number=request.data.get("card_number", ""),
            expiry_date=request.data.get("expiry_date", ""),
            cvv=request.data.get("cvv", ""),
        )
    except CheckoutUseCaseError as exc:
        return Response({"detail": exc.detail}, status=exc.status_code)

    return Response(result, status=status.HTTP_201_CREATED)

@api_view(["PATCH", "POST"])
def user_profile_update_view(request, user_id):
    """Actualiza datos de perfil del usuario usando save(update_fields=...) compatible con DuckDB."""
    user = User.objects.filter(user_id=user_id).first()
    if user is None:
        return Response(
            {"detail": "Usuario no encontrado."},
            status=status.HTTP_404_NOT_FOUND,
        )

    update_fields = []

    if "name" in request.data:
        new_name = str(request.data.get("name") or "").strip()
        if not new_name:
            return Response(
                {"detail": "El nombre de usuario no puede estar vacío."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if new_name != user.name:
            if User.objects.filter(name=new_name).exclude(user_id=user.user_id).exists():
                return Response(
                    {"detail": "Ese nombre de usuario ya está en uso."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.name = new_name
            update_fields.append("name")

    if "password" in request.data:
        new_password = str(request.data.get("password") or "").strip()
        if new_password:
            user.password = make_password(new_password)
            update_fields.append("password")

    if "distance" in request.data:
        raw_dist = request.data.get("distance")
        if raw_dist is None or raw_dist == "":
            user.distance = None
        else:
            try:
                user.distance = max(0, int(round(float(raw_dist))))
            except (TypeError, ValueError):
                return Response(
                    {"detail": "La distancia debe ser un número válido en metros."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        update_fields.append("distance")

    if update_fields:
        with transaction.atomic():
            user.save(update_fields=update_fields)

    return Response(
        {
            "user_id": user.user_id,
            "name": user.name,
            "role": user.role,
            "purchases": user.purchases,
            "distance": user.distance,
        },
        status=status.HTTP_200_OK,
    )