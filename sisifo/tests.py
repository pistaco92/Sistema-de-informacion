from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User as DjangoAuthUser
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import Category, Delivery, DeliveryError, Product, Purchase, Sesion, User


class AuthEndpointTests(TestCase):
    """Tests unitarios para los endpoints de inicio y cierre de sesión."""

    def setUp(self):
        self.client = APIClient()
        self.login_url = "/api/auth/login/"
        self.logout_url = "/api/auth/logout/"

    def test_login_usuario2_plain_password(self):
        User.objects.create(
            name="Usuario2",
            password="1234",
            role=User.ROLE_CLIENTE,
            purchases=0,
        )

        response = self.client.post(
            self.login_url,
            {"name": "Usuario2", "password": "1234"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["name"], "Usuario2")
        self.assertEqual(response.data["role"], "cliente")
        self.assertIn("sesion_id", response.data)

        sesion = Sesion.objects.get(sesion_id=response.data["sesion_id"])
        self.assertTrue(sesion.is_active)

    def test_login_usuario2_hashed_password(self):
        User.objects.create(
            name="Usuario2",
            password=make_password("1234"),
            role=User.ROLE_ADMINISTRADOR,
            purchases=0,
        )

        response = self.client.post(
            self.login_url,
            {"name": "Usuario2", "password": "1234"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["name"], "Usuario2")
        self.assertEqual(response.data["role"], "administrador")

    def test_login_usuario2_invalid_password(self):
        User.objects.create(
            name="Usuario2",
            password=make_password("1234"),
            role=User.ROLE_REPARTIDOR,
            purchases=0,
        )

        response = self.client.post(
            self.login_url,
            {"name": "Usuario2", "password": "incorrecta"},
            format="json",
        )

        self.assertEqual(response.status_code, 401)

    def test_login_missing_fields(self):
        response = self.client.post(
            self.login_url,
            {"name": "Usuario2"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_logout_closes_active_session(self):
        User.objects.create(
            name="Usuario2",
            password="1234",
            role=User.ROLE_REPARTIDOR,
            purchases=0,
        )

        login_resp = self.client.post(
            self.login_url,
            {"name": "Usuario2", "password": "1234"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, 200)
        sesion_id = login_resp.data["sesion_id"]

        logout_resp = self.client.post(
            self.logout_url,
            {},
            format="json",
            HTTP_X_SESSION_ID=str(sesion_id),
        )

        self.assertEqual(logout_resp.status_code, 200)
        sesion = Sesion.objects.get(sesion_id=sesion_id)
        self.assertFalse(sesion.is_active)
        self.assertIsNotNone(sesion.ended_at)

    def test_login_syncs_from_django_auth_user(self):
        DjangoAuthUser.objects.create_user(
            username="Usuario2",
            password="1234",
            is_staff=False,
            is_superuser=False,
        )

        response = self.client.post(
            self.login_url,
            {"name": "Usuario2", "password": "1234"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["name"], "Usuario2")
        self.assertEqual(response.data["role"], "cliente")
        self.assertTrue(User.objects.filter(name="Usuario2").exists())

    def test_signup_creates_hashed_user_with_role(self):
        response = self.client.post(
            "/api/auth/signup/",
            {"name": "NuevoRepartidor", "password": "secret", "role": "repartidor"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["role"], "repartidor")

        login_resp = self.client.post(
            self.login_url,
            {"name": "NuevoRepartidor", "password": "secret"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, 200)


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }
)
class CartRedisTests(TestCase):
    """Tests unitarios para el carrito persistente por usuario."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create(
            name="Usuario2",
            password="1234",
            role=User.ROLE_CLIENTE,
        )
        self.category = Category.objects.create(name="Electrónica")
        self.product = Product.objects.create(
            category=self.category,
            name="Teclado Mecánico",
            price=50000,
            cost=30000,
            stock=10,
            guarantee=12,
        )

    def test_cart_add_get_update_delete_by_user(self):
        base = f"/api/users/{self.user.user_id}/cart"

        add_resp = self.client.post(
            f"{base}/items/",
            {"product_id": self.product.product_id, "amount": 2},
            format="json",
        )
        self.assertEqual(add_resp.status_code, 200)
        self.assertEqual(add_resp.data["total_items"], 2)
        self.assertEqual(add_resp.data["total_amount"], 100000)

        patch_resp = self.client.patch(
            f"{base}/items/{self.product.product_id}/",
            {"amount": 3},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.data["total_items"], 3)
        self.assertEqual(patch_resp.data["total_amount"], 150000)

        del_resp = self.client.delete(f"{base}/items/{self.product.product_id}/")
        self.assertEqual(del_resp.status_code, 200)
        self.assertEqual(del_resp.data["total_items"], 0)


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }
)
class DailyVisitsRedisTests(TestCase):
    """Tests unitarios para el contador diario en Redis y su KPI."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_track_visit_and_kpi(self):
        r1 = self.client.post("/api/visits/track/", {}, format="json")
        r2 = self.client.post("/api/visits/track/", {}, format="json")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.data["today_visits"], 2)
        self.assertEqual(r2.data["ttl_seconds"], 86400)

        kpi = self.client.get("/api/kpis/daily-web-visits/")
        self.assertEqual(kpi.status_code, 200)
        self.assertEqual(kpi.data["today_visits"], 2)
        self.assertEqual(kpi.data["total_visits_30d"], 2)
        self.assertEqual(kpi.data["average_daily_visits"], round(2 / 30, 2))


class GoodConditionDeliveryKpiTests(TestCase):
    """Tests unitarios para el KPI de entregas en buenas condiciones."""

    def setUp(self):
        self.client = APIClient()
        self.customer = User.objects.create(
            name="ClienteKPI", password="1234", role=User.ROLE_CLIENTE
        )
        self.driver = User.objects.create(
            name="RepartidorKPI", password="1234", role=User.ROLE_REPARTIDOR
        )
        self.category = Category.objects.create(name="Hogar")
        self.product = Product.objects.create(
            category=self.category,
            name="Lámpara",
            price=10000,
            cost=5000,
            stock=20,
            guarantee=6,
        )

    def test_good_condition_delivery_rate(self):
        d1 = Delivery.objects.create(
            customer=self.customer,
            driver=self.driver,
            state="entregado",
            datetime="2026-11-20T10:00:00",
        )
        Delivery.objects.create(
            customer=self.customer,
            driver=self.driver,
            state="entregado",
            datetime="2026-11-20T11:00:00",
        )
        DeliveryError.objects.create(
            delivery=d1, product=self.product, damaged=True, incorrect=False
        )

        resp = self.client.get("/api/kpis/good-condition-deliveries/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["total_deliveries"], 2)
        self.assertEqual(resp.data["good_condition_deliveries"], 1)
        self.assertEqual(resp.data["good_condition_rate_pct"], 50.0)
        self.assertEqual(resp.data["breakdown"]["damaged_deliveries"], 1)


class OnTimeDeliveryKpiTests(TestCase):
    """Tests unitarios para el KPI de entregas a tiempo (OTIF)."""

    def setUp(self):
        self.client = APIClient()
        self.customer = User.objects.create(
            name="ClienteOTIF", password="1234", role=User.ROLE_CLIENTE
        )
        self.driver = User.objects.create(
            name="RepartidorOTIF", password="1234", role=User.ROLE_REPARTIDOR
        )

    def test_on_time_delivery_rate(self):
        Delivery.objects.create(
            customer=self.customer,
            driver=self.driver,
            state="entregado",
            datetime="2026-11-20T10:00:00",
            est_delivery_time=30,
            real_delivery_time=25,
        )
        Delivery.objects.create(
            customer=self.customer,
            driver=self.driver,
            state="entregado",
            datetime="2026-11-20T11:00:00",
            est_delivery_time=30,
            real_delivery_time=45,
        )

        resp = self.client.get("/api/kpis/on-time-delivery/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["total_deliveries"], 2)
        self.assertEqual(resp.data["on_time_deliveries"], 1)
        self.assertEqual(resp.data["late_deliveries"], 1)
        self.assertEqual(resp.data["otif_rate_pct"], 50.0)


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }
)
class OutOfStockKpiTests(TestCase):
    """Tests unitarios para el KPI de productos agotados."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.category = Category.objects.create(name="Oficina")
        Product.objects.create(
            category=self.category,
            name="Producto Agotado",
            price=10000,
            cost=5000,
            stock=0,
            guarantee=6,
        )

    def test_out_of_stock_kpi(self):
        resp = self.client.get("/api/kpis/out-of-stock/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["current_out_of_stock_products"], 1)
        self.assertEqual(resp.data["avg_out_of_stock_90d"], round(1 / 90, 2))


class RetentionRateKpiTests(TestCase):
    """Tests unitarios para el KPI de tasa de retención."""

    def setUp(self):
        self.client = APIClient()
        User.objects.create(
            name="Recurrente", password="1234", role=User.ROLE_CLIENTE, purchases=3
        )
        User.objects.create(
            name="UnicaCompra", password="1234", role=User.ROLE_CLIENTE, purchases=1
        )

    def test_retention_rate_kpi(self):
        resp = self.client.get("/api/kpis/retention-rate/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["total_customers"], 2)
        self.assertEqual(resp.data["recurrent_customers"], 1)
        self.assertEqual(resp.data["retention_rate_pct"], 50.0)


class GrossProfitMarginKpiTests(TestCase):
    """Tests unitarios para el KPI de beneficio promedio por venta (bruto)."""

    def setUp(self):
        self.client = APIClient()
        self.customer = User.objects.create(
            name="ClienteProfit", password="1234", role=User.ROLE_CLIENTE
        )
        self.driver = User.objects.create(
            name="RepartidorProfit", password="1234", role=User.ROLE_REPARTIDOR
        )
        self.category = Category.objects.create(name="Electrónica")
        self.product = Product.objects.create(
            category=self.category,
            name="Monitor",
            price=200000,
            cost=100000,
            stock=10,
            guarantee=12,
        )
        self.delivery = Delivery.objects.create(
            customer=self.customer,
            driver=self.driver,
            state="entregado",
            datetime="2026-11-20T12:00:00",
        )
        Purchase.objects.create(
            delivery=self.delivery, product=self.product, amount=2
        )

    def test_gross_profit_margin_with_chile_iva(self):
        resp = self.client.get("/api/kpis/gross-profit-margin/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["total_revenue"], 400000.0)
        self.assertEqual(resp.data["total_cost_with_iva"], 238000.0)
        self.assertEqual(resp.data["gross_profit"], 162000.0)
        self.assertEqual(resp.data["gross_profit_margin_pct"], 40.5)
