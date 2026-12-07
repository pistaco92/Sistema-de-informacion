from django.db import models


class Category(models.Model):
    """Tabla Categories."""

    category_id = models.AutoField(primary_key=True, db_column="category_id")
    name = models.TextField(unique=True, db_column="name")

    class Meta:
        db_table = "categories"
        verbose_name = "Category"
        verbose_name_plural = "Categories"
        ordering = ["category_id"]

    def __str__(self):
        return f"{self.name} (#{self.category_id})"


class Supplier(models.Model):
    """Tabla Suppliers."""

    supplier_id = models.AutoField(primary_key=True, db_column="supplier_id")
    name = models.TextField(unique=True, db_column="name")

    class Meta:
        db_table = "suppliers"
        verbose_name = "Supplier"
        verbose_name_plural = "Suppliers"
        ordering = ["supplier_id"]

    def __str__(self):
        return f"{self.name} (#{self.supplier_id})"


class Product(models.Model):
    """Tabla Products."""

    product_id = models.AutoField(primary_key=True, db_column="product_id")
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        db_column="category_id",
        related_name="products",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="supplier_id",
        related_name="products",
    )
    name = models.TextField(db_column="name")
    info = models.TextField(null=True, blank=True, db_column="info")
    price = models.IntegerField(db_column="price")
    cost = models.IntegerField(default=0, db_column="cost")
    stock = models.IntegerField(db_column="stock")
    guarantee = models.IntegerField(db_column="guarantee")

    class Meta:
        db_table = "products"
        verbose_name = "Product"
        verbose_name_plural = "Products"
        ordering = ["product_id"]

    def __str__(self):
        return f"{self.name} (#{self.product_id})"


class Composition(models.Model):
    """Tabla Composition (relación muchos a muchos recursiva de Products)."""

    parent = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        db_column="parent_id",
        related_name="compositions_as_parent",
    )
    component = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        db_column="component_id",
        related_name="compositions_as_component",
    )
    amount = models.IntegerField(db_column="amount")

    class Meta:
        db_table = "composition"
        verbose_name = "Composition"
        verbose_name_plural = "Compositions"
        constraints = [
            models.UniqueConstraint(
                fields=["parent", "component"],
                name="pk_composition_parent_component",
            )
        ]
        ordering = ["parent_id", "component_id"]

    def __str__(self):
        return f"Parent #{self.parent_id} -> Component #{self.component_id} (x{self.amount})"


class User(models.Model):
    """Tabla Users."""

    ROLE_REPARTIDOR = "repartidor"
    ROLE_CLIENTE = "cliente"
    ROLE_ADMINISTRADOR = "administrador"
    ROLE_CHOICES = [
        (ROLE_REPARTIDOR, "Repartidor"),
        (ROLE_CLIENTE, "Cliente"),
        (ROLE_ADMINISTRADOR, "Administrador"),
    ]

    user_id = models.AutoField(primary_key=True, db_column="user_id")
    name = models.TextField(unique=True, db_column="name")
    password = models.TextField(db_column="password")
    role = models.TextField(
        choices=ROLE_CHOICES, default=ROLE_CLIENTE, db_column="role"
    )
    purchases = models.IntegerField(default=0, db_column="purchases")
    distance = models.IntegerField(null=True, blank=True, db_column="distance")

    class Meta:
        db_table = "users"
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["user_id"]

    def __str__(self):
        return f"{self.name} ({self.role})"


class Rating(models.Model):
    """Tabla Ratings."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        db_column="product_id",
        related_name="ratings",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        db_column="user_id",
        related_name="ratings",
    )
    score = models.IntegerField(db_column="score")
    comment = models.TextField(null=True, blank=True, db_column="comment")

    class Meta:
        db_table = "ratings"
        verbose_name = "Rating"
        verbose_name_plural = "Ratings"
        constraints = [
            models.UniqueConstraint(
                fields=["product", "user"],
                name="pk_ratings_product_user",
            )
        ]
        ordering = ["product_id", "user_id"]

    def __str__(self):
        return f"Product #{self.product_id} - User #{self.user_id}: {self.score}"


class Delivery(models.Model):
    """Tabla Deliveries."""

    delivery_id = models.AutoField(primary_key=True, db_column="delivery_id")
    customer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        db_column="customer_id",
        related_name="deliveries",
    )
    driver = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        db_column="driver_id",
        related_name="driver_deliveries",
    )
    pay_method = models.TextField(null=True, blank=True, db_column="pay_method")
    state = models.TextField(db_column="state")
    datetime = models.DateTimeField(db_column="datetime")
    est_delivery_time = models.IntegerField(
        null=True, blank=True, db_column="est_delivery_time"
    )
    real_delivery_time = models.IntegerField(
        null=True, blank=True, db_column="real_delivery_time"
    )

    class Meta:
        db_table = "deliveries"
        verbose_name = "Delivery"
        verbose_name_plural = "Deliveries"
        ordering = ["-datetime"]

    def __str__(self):
        return f"Delivery #{self.delivery_id} - Customer #{self.customer_id} ({self.state})"


class Purchase(models.Model):
    """Tabla Purchases."""

    delivery = models.ForeignKey(
        Delivery,
        on_delete=models.CASCADE,
        db_column="delivery_id",
        related_name="purchases",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        db_column="product_id",
        related_name="purchases",
    )
    amount = models.IntegerField(db_column="amount")

    class Meta:
        db_table = "purchases"
        verbose_name = "Purchase"
        verbose_name_plural = "Purchases"
        constraints = [
            models.UniqueConstraint(
                fields=["delivery", "product"],
                name="pk_purchases_delivery_product",
            )
        ]
        ordering = ["id"]

    def __str__(self):
        return f"Delivery #{self.delivery_id} - Product #{self.product_id} (x{self.amount})"


class DeliveryError(models.Model):
    """Tabla Delivery_errors."""

    delivery = models.ForeignKey(
        Delivery,
        on_delete=models.CASCADE,
        db_column="delivery_id",
        related_name="delivery_errors",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        db_column="product_id",
        related_name="delivery_errors",
    )
    damaged = models.BooleanField(default=False, db_column="damaged")
    incorrect = models.BooleanField(default=False, db_column="incorrect")

    class Meta:
        db_table = "delivery_errors"
        verbose_name = "Delivery Error"
        verbose_name_plural = "Delivery Errors"
        constraints = [
            models.UniqueConstraint(
                fields=["delivery", "product"],
                name="pk_delivery_errors_delivery_product",
            )
        ]
        ordering = ["delivery_id", "product_id"]

    def __str__(self):
        return (
            f"Delivery #{self.delivery_id} - Product #{self.product_id} "
            f"(damaged={self.damaged}, incorrect={self.incorrect})"
        )


class FailedPurchase(models.Model):
    """Tabla Failed_purchases para registro de compras fallidas / rechazo de pagos."""

    ERROR_USUARIO = "usuario"
    ERROR_SISTEMA = "sistema"
    ERROR_SOURCE_CHOICES = [
        (ERROR_USUARIO, "Error de Usuario"),
        (ERROR_SISTEMA, "Error de Sistema"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="user_id",
        related_name="failed_purchases",
    )
    delivery = models.ForeignKey(
        Delivery,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="delivery_id",
        related_name="failed_purchases",
    )
    error_source = models.TextField(
        choices=ERROR_SOURCE_CHOICES,
        default=ERROR_SISTEMA,
        db_column="error_source",
    )
    reason = models.TextField(db_column="reason")
    amount = models.IntegerField(default=0, db_column="amount")
    created_at = models.DateTimeField(auto_now_add=True, db_column="created_at")

    class Meta:
        db_table = "failed_purchases"
        verbose_name = "Failed Purchase"
        verbose_name_plural = "Failed Purchases"
        ordering = ["-created_at"]

    def __str__(self):
        return f"FailedPurchase #{self.id} ({self.error_source}: {self.reason})"


class Sesion(models.Model):
    """Tabla Sesiones para KPI de tiempo de respuesta por usuario."""

    sesion_id = models.AutoField(primary_key=True, db_column="sesion_id")
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        db_column="user_id",
        related_name="sesiones",
    )
    started_at = models.DateTimeField(auto_now_add=True, db_column="started_at")
    ended_at = models.DateTimeField(null=True, blank=True, db_column="ended_at")
    is_active = models.BooleanField(default=True, db_column="is_active")
    response_times = models.TextField(default="[]", db_column="response_times")
    request_count = models.IntegerField(default=0, db_column="request_count")
    total_response_time_ms = models.FloatField(
        default=0.0, db_column="total_response_time_ms"
    )
    avg_response_time_ms = models.FloatField(
        default=0.0, db_column="avg_response_time_ms"
    )

    class Meta:
        db_table = "sesiones"
        verbose_name = "Sesión"
        verbose_name_plural = "Sesiones"
        ordering = ["-started_at"]

    def __str__(self):
        estado = "Activa" if self.is_active else "Cerrada"
        return f"Sesión #{self.sesion_id} - {self.user.name} ({estado})"

class WebResponse(models.Model):
    """Tabla WebResponse para KPI de tiempo de respuesta por usuario."""
    customer = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        primary_key=True,
        db_column="customer_id",
        related_name="web_response",
    )

    mean_response_time = models.IntegerField(
        default=0, db_column="mean_response_time"
    )
    sessions = models.IntegerField(default=0, db_column="sessions")

    class Meta:
        db_table = "web_responses"
        verbose_name = "Web Response"
        verbose_name_plural = "Web Responses"
        ordering = ["customer_id"]
    
    def __str__(self):
        return (
            f"Cliente #{self.customer_id} - Tiempo medio de respuesta: {self.mean_response_time} ms, "
            f"en {self.sessions} sesiones"
        )