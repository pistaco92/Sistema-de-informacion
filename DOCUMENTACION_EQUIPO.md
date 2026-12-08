# Documentación Técnica y Mapa de Requerimientos — Proyecto Sísifo

Guía de entrega para el equipo de desarrollo (Frontend y continuación de Requerimientos Funcionales).

---

## 1. Arquitectura General y Levantamiento del Pod

El sistema corre en un **Pod de Podman** (`pod.yaml`) con 5 contenedores compartiendo `localhost`:

| Servicio | Contenedor | Puerto Host | Rol en el sistema |
| :--- | :--- | :---: | :--- |
| **Django + DRF** | `sisifo-pod-django` | `8000` | API REST, lógica de negocio, KPIs, carrito y middleware de latencia |
| **DuckDB** | `sisifo-pod-duckdb` | *(interno)* | Base de datos analítica/relacional compartida en `/data/sisifo.duckdb` |
| **Redis** | `sisifo-pod-redis` | `6379` *(interno)* | Persistencia de carritos por usuario, contador diario de visitas y eventos sin stock |
| **React Admin** | `sisifo-pod-react-admin` | `8080` | Panel administrativo/clientes/repartidores con proxy `/api/` -> `:8000` |
| **Express Testing** | `sisifo-pod-express` | `3000` | Interfaz de pruebas de endpoints y tabla de logs de respuesta |

### Comandos principales
```bash
# Construir todas las imágenes y levantar el Pod
./pod.sh up

# Ver estado de contenedores
./pod.sh status

# Ver logs de un servicio (django, duckdb, redis, express, react-admin)
./pod.sh logs django

# Detener el pod
./pod.sh stop

# Volver a iniciar el pod
./pod.sh start

# Detener y eliminar el Pod
./pod.sh down

# Ejecutar suite de tests unitarios dentro del contenedor Django
podman exec -it sisifo-pod-django python manage.py test sisifo.tests

# Poblar productos de prueba
podman exec -it sisifo-pod-django python manage.py seed_products
```

---

## 2. Patrones de Diseño Aplicados (Guía para el Equipo)

El backend separa la capa HTTP (`sisifo/views.py`) de la lógica de negocio mediante **dos patrones complementarios**:

### A. Para Requerimientos Funcionales: **Use Cases / Screaming Architecture (Vertical Slices)**
Ubicación: `sisifo/use_cases/`

En lugar de mezclar reglas de negocio dentro de vistas largas o modelos, cada caso de uso funcional vive en un módulo nombrado explícitamente según su Requerimiento Funcional:

```text
sisifo/use_cases/
├── __init__.py     # Exportación pública de casos de uso
├── rf1_auth.py     # RF 1: Sign Up, Login con rol, apertura/cierre de Sesion
└── rf2_cart.py     # RF 2.2: Carrito persistente por usuario en Redis
```

**Regla para agregar nuevos RFs (ej. Checkout RF 2.2/2.3 o Calificaciones RF 2.7):**
1. Crear `sisifo/use_cases/rf2_checkout.py` (por ejemplo, `checkout_cart(user, pay_method, driver_id)`).
2. Exponer una excepción de dominio (`CheckoutUseCaseError(detail, status_code)`) para mantener la validación desacoplada de HTTP.
3. En `sisifo/views.py`, crear un `@api_view` delgado que solo parsee `request.data`, llame al caso de uso y devuelva `Response`.
4. Registrar la ruta en `sisifo/urls.py` y escribir su test en `sisifo/tests.py`.

### B. Para Indicadores de Negocio: **Service Layer + Registry**
Ubicación: `sisifo/kpis/`

Cada KPI vive en su propio módulo con firma homogénea `(start_date=None, end_date=None) -> dict` y se registra en `KPI_REGISTRY` (`sisifo/kpis/__init__.py`), lo que habilita automáticamente `GET /api/kpis/<kpi_name>/` sin tocar `views.py` ni `urls.py`.

---

## 3. Trazabilidad de Requerimientos Funcionales (Código Exacto)

### RF 1 — Sign Up y Login de usuarios acorde a rol (`Alta`) — **Implementado**
- **Roles definidos (`administrador`, `repartidor`, `cliente`)**:
  - `sisifo/models.py` → clase `User` (`ROLE_REPARTIDOR`, `ROLE_CLIENTE`, `ROLE_ADMINISTRADOR`, `ROLE_CHOICES`).
- **Lógica de negocio (Use Case)**:
  - `sisifo/use_cases/rf1_auth.py` → `register_user()`, `authenticate_and_open_session()`, `close_active_session()`.
- **Endpoints HTTP**:
  - `sisifo/views.py` → `signup_view` (L165), `login_view` (L190), `logout_view` (L216).
  - `sisifo/urls.py` → `POST /api/auth/signup/`, `POST /api/auth/login/`, `POST /api/auth/logout/`.
- **Frontend (React Admin)**:
  - `react-admin-app/src/authProvider.js` → `login`, `logout`, `checkAuth`, `getIdentity`, `getPermissions`.
  - `react-admin-app/src/App.jsx` → `App()` (L600) renderiza menús diferenciados según `permissions`.
- **Tests**: `sisifo/tests.py` → `AuthEndpointTests`.

---

### RF 2 — Catálogo de productos para usuarios clientes (`Alta`) — **Implementado (Backend + Vista base en React Admin)**
- **Modelo / Serializer / API**:
  - `sisifo/models.py` → `Product`, `Category`, `Supplier`.
  - `sisifo/views.py` → `ProductViewSet` (L67), `CategoryViewSet` (L51).
  - Endpoints: `GET /api/products/`, `GET /api/categories/`.
- **Frontend (React Admin)**:
  - `react-admin-app/src/App.jsx` → `ProductList` (L378), `CategoryList` (L395), expuestos al rol `cliente`.
- **Pendiente para equipo Frontend**: Diseño de tienda/tarjetas de catálogo orientadas al cliente final.

### RF 2.1 — Filtro de búsqueda por categoría, marca/proveedor, precio o similar (`Alta`) — **Implementado**
- **Configuración global DRF**:
  - `config/settings.py` → `REST_FRAMEWORK["DEFAULT_FILTER_BACKENDS"]` (`DjangoFilterBackend`, `SearchFilter`, `OrderingFilter`).
- **Filtros de Productos**:
  - `sisifo/views.py` → `ProductViewSet` (L67): `filterset_fields = ["category", "supplier", "price", "cost", "stock", "guarantee"]`, `search_fields = ["name", "info"]`, `ordering_fields`.
  - Ejemplo API: `GET /api/products/?search=teclado&category=1&ordering=price`.
- **Frontend (React Admin)**:
  - `react-admin-app/src/dataProvider.js` → traducción de `q` -> `?search=` y filtros directos en `getList()`.
  - `react-admin-app/src/App.jsx` → `productFilters` (L369).

### RF 2.2 — Comprar productos y añadir al carrito (`Alta`) — **Carrito Implementado / Checkout Pendiente**
- **Carrito persistente en Redis (Implementado)**:
  - `sisifo/use_cases/rf2_cart.py` → `resolve_cart_user()`, `build_cart_response()`, `add_cart_item()`, `update_cart_item()`, `remove_cart_item()`, `clear_cart()`.
  - `sisifo/views.py` → `cart_detail_view` (L311), `cart_add_item_view` (L327), `cart_item_detail_view` (L350).
  - Endpoints:
    - `GET /api/cart/` y `DELETE /api/cart/` (o `/api/users/<user_id>/cart/`)
    - `POST /api/cart/items/` (`{"product_id": 1, "amount": 2}`)
    - `PATCH /api/cart/items/<product_id>/` y `DELETE /api/cart/items/<product_id>/`
  - Validación automática de stock: si no hay stock suficiente, llama a `record_out_of_stock_event()` (KPI 8).
- **Tests**: `sisifo/tests.py` → `CartRedisTests`.
- **Pendiente para equipo**: Crear caso de uso `sisifo/use_cases/rf2_checkout.py` (`POST /api/cart/checkout/`) que convierta el carrito de Redis en una `Delivery` + filas en `Purchase`, descuente `Product.stock`, incremente `User.purchases`, vacíe el carrito y, si falla el pago, registre una fila en `FailedPurchase` (KPI 1).

### RF 2.3 — Elegir método de pago (`Media`) — **Modelo y API listos / Flujo Frontend Pendiente**
- **Modelo y API**:
  - `sisifo/models.py` → `Delivery.pay_method` (`TextField`).
  - `sisifo/views.py` → `DeliveryViewSet` (L98) acepta `pay_method` en `POST/PATCH /api/deliveries/`.
- **Pendiente para equipo**: Integrar la selección de `pay_method` en el flujo de checkout del frontend y validarlo en `rf2_checkout.py`.

### RF 2.4 — Seguir estado de la entrega (`Media`) — **Backend + Listado base listos**
- **Modelo y API**:
  - `sisifo/models.py` → `Delivery` (`state`, `datetime`, `est_delivery_time`, `real_delivery_time`, `customer`, `driver`).
  - `sisifo/views.py` → `DeliveryViewSet` (L98) con filtro `?customer=<user_id>&state=<estado>`.
- **Frontend (React Admin)**:
  - `react-admin-app/src/App.jsx` → `DeliveryList` (L441), visible como *Mis Pedidos* para `cliente`.
- **Pendiente para equipo**: Filtrar automáticamente por el `user_id` logueado en la vista cliente y construir una vista visual de seguimiento (timeline).

### RF 2.5 — Ver historial de compras (`Media`) — **Implementado (Backend + Tabla en React Admin)**
- **Serializer y API**:
  - `sisifo/serializers.py` → `PurchaseSerializer` (expone `customer_id`, `customer_name`, `product_name`, `amount`, `delivery_state`, `delivery_datetime`).
  - `sisifo/views.py` → `PurchaseViewSet` (L111) con filtro `?delivery__customer=<user_id>` y búsqueda por usuario/producto.
- **Frontend (React Admin)**:
  - `react-admin-app/src/App.jsx` → `PurchaseList` (L567) y `purchaseFilters` (L558).

### RF 2.6 — Reportar producto incorrecto o dañado (`Alta`) — **Implementado (Backend + Formulario en React Admin)**
- **Modelo y API**:
  - `sisifo/models.py` → `DeliveryError` (`delivery`, `product`, `damaged`, `incorrect`).
  - `sisifo/views.py` → `DeliveryErrorViewSet` (L132) → `GET/POST /api/delivery-errors/`.
- **Frontend (React Admin)**:
  - `react-admin-app/src/App.jsx` → `DeliveryErrorList` (L460), `DeliveryErrorCreate` (L472) habilitados para `administrador` y `repartidor`.
- **Pendiente para equipo**: Habilitar botón "Reportar problema" en la vista de historial de pedidos del `cliente`.

### RF 2.7 — Calificar productos y añadir comentarios (`Alta`) — **Backend listo / UI Frontend Pendiente**
- **Modelo y API**:
  - `sisifo/models.py` → `Rating` (`product`, `user`, `score`, `comment`, restricción única `(product, user)`).
  - `sisifo/serializers.py` → `RatingSerializer`.
  - `sisifo/views.py` → `RatingViewSet` (L90) → `GET/POST/PATCH/DELETE /api/ratings/` con filtros `?product=...&user=...&score=...`.
- **Pendiente para equipo**: Agregar componente de reseñas/estrellas en el detalle de producto del frontend.

---

### RF 3 — Panel de Administración para usuarios admin y repartidores (`Alta`) — **Implementado**
- **Frontend**: `react-admin-app/` (servido en `http://localhost:8080`), con control de acceso por rol en `react-admin-app/src/App.jsx` (`App`, L600) y Dashboard de KPIs (`Dashboard`, L30).

### RF 3.1 — Gestión de productos (admin) (`Alta`) — **Backend CRUD completo / React Admin listado**
- **Backend**: `sisifo/views.py` → `ProductViewSet` (L67) (`/api/products/`).
- **Frontend**: `react-admin-app/src/App.jsx` → `ProductList` (L378).
- **Pendiente para equipo**: Agregar componentes `ProductCreate` y `ProductEdit` en React Admin (siguiendo el ejemplo de `UserCreate`/`UserEdit`).

### RF 3.2 — Gestión de proveedores (admin) (`Media`) — **Implementado completo**
- **Backend**: `sisifo/models.py` (`Supplier`), `sisifo/serializers.py` (`SupplierSerializer`), `sisifo/views.py` (`SupplierViewSet`, L59) (`/api/suppliers/`).
- **Frontend**: `react-admin-app/src/App.jsx` → `SupplierList` (L409), `SupplierCreate` (L418), `SupplierEdit` (L426).

### RF 3.3 — Gestión de usuarios (admin) (`Alta`) — **Implementado completo**
- **Backend**: `sisifo/views.py` → `UserViewSet` (L82) (`/api/users/`).
- **Frontend**: `react-admin-app/src/App.jsx` → `UserList` (L316), `UserCreate` (L328), `UserEdit` (L349) con selector de los 3 roles.

### RF 3.4 — Gestión de pedidos (admin, repartidores) (`Alta`) — **Backend CRUD completo / React Admin listado**
- **Backend**: `sisifo/views.py` → `DeliveryViewSet` (L98) (`/api/deliveries/`), `DeliveryErrorViewSet` (L132) (`/api/delivery-errors/`), `FailedPurchaseViewSet` (L139) (`/api/failed-purchases/`).
- **Frontend**: `react-admin-app/src/App.jsx` → `DeliveryList` (L441), `DeliveryErrorList`/`Create` (L460-472), `FailedPurchaseList`/`Create`/`Edit` (L499-536).
- **Pendiente para equipo**: Agregar `DeliveryEdit` en React Admin para que el repartidor/admin cambie `state` y registre `real_delivery_time`.

---

## 4. Catálogo de los 8 KPIs Implementados

Todos los KPIs están registrados en `sisifo/kpis/__init__.py` (`KPI_REGISTRY`), aceptan filtros opcionales `?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`, y se muestran en el Dashboard de React Admin (`react-admin-app/src/App.jsx`, `Dashboard` L30).

| # | Nombre del KPI | Endpoint | Archivo y Función | Fuentes de Datos |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Tasa de Errores de Transacción** | `GET /api/kpis/transaction-error-rate/` | `sisifo/kpis/transaction_errors.py` → `calculate_transaction_error_rate` | `deliveries`, `failed_purchases` |
| 2 | **Tasa de Entregas a Tiempo (OTIF)** | `GET /api/kpis/on-time-delivery/` | `sisifo/kpis/on_time_delivery.py` → `calculate_on_time_delivery_rate` | `deliveries` (`est_delivery_time`, `real_delivery_time`) |
| 3 | **Tasa de Retención** | `GET /api/kpis/retention-rate/` | `sisifo/kpis/retention_rate.py` → `calculate_retention_rate` | `users` (`role='cliente'`, `purchases`), `deliveries` |
| 4 | **Tiempo Promedio de Respuesta del Sitio Web** | `GET /api/kpis/user-response-latency/` | `sisifo/kpis/response_latency.py` → `calculate_user_response_latency` + `config/middleware.py` | `sesiones` (alimentado automáticamente por `ResponseTimeMiddleware`) |
| 5 | **Promedio de Ingresos Diarios** | `GET /api/kpis/daily-web-visits/` | `sisifo/kpis/daily_visits.py` → `calculate_daily_web_visits` | Redis (`sisifo:daily_visits:YYYY-MM-DD`, TTL 86400s + historial 30d) |
| 6 | **Tasa de Entregas en Buenas Condiciones** | `GET /api/kpis/good-condition-deliveries/` | `sisifo/kpis/delivery_condition.py` → `calculate_good_condition_delivery_rate` | `deliveries`, `delivery_errors` |
| 7 | **Tasa de Beneficio Promedio por Venta (Bruto)** | `GET /api/kpis/gross-profit-margin/` | `sisifo/kpis/profit_margin.py` → `calculate_gross_profit_margin` | `purchases`, `deliveries`, `products` (IVA 19% Chile) |
| 8 | **Promedio de Productos Acabados (Stock Agotado)** | `GET /api/kpis/out-of-stock/` | `sisifo/kpis/out_of_stock.py` → `calculate_out_of_stock_kpi` | `products` (`stock <= 0`) + Redis (`sisifo:out_of_stock:history`, 90d) |

Listado dinámico de KPIs disponibles: `GET /api/kpis/`.

---

## 5. Notas Importantes para el Equipo de Frontend

1. **Cabecera de Sesión (`X-Session-Id`)**:
   - Al hacer `POST /api/auth/login/` con `{"name": "...", "password": "..."}`, el backend retorna `sesion_id`, `user_id`, `name` y `role`.
   - Envíen `X-Session-Id: <sesion_id>` en cada petición HTTP al backend para que `ResponseTimeMiddleware` (`config/middleware.py`) mida y registre automáticamente el tiempo de respuesta en la tabla `sesiones` (KPI 4), y para que `/api/cart/` resuelva al usuario automáticamente.
   - Al cerrar sesión, llamen a `POST /api/auth/logout/` con esa misma cabecera para detener la captura de tiempos.
2. **Proxy / CORS**:
   - Si desarrollan un frontend separado con Vite/React/Next.js, configuren un proxy `/api` -> `http://127.0.0.1:8000` (como en `react-admin-app/vite.config.js`) o agreguen el origen del frontend a `CSRF_TRUSTED_ORIGINS` en `config/settings.py`.
3. **Panel de Pruebas Rápidas**:
   - Pueden usar `http://localhost:3000` (`express-client`) para disparar cualquier endpoint y revisar tiempos y respuestas JSON en vivo.
