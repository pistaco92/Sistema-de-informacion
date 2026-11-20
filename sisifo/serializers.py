import json

from rest_framework import serializers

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


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["category_id", "name"]


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ["supplier_id", "name"]


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = [
            "product_id",
            "category",
            "supplier",
            "name",
            "info",
            "price",
            "cost",
            "stock",
            "guarantee",
        ]


class CompositionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Composition
        fields = ["id", "parent", "component", "amount"]


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["user_id", "name", "password", "role", "purchases", "distance"]


class RatingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rating
        fields = ["id", "product", "user", "score", "comment"]


class DeliverySerializer(serializers.ModelSerializer):
    class Meta:
        model = Delivery
        fields = [
            "delivery_id",
            "customer",
            "driver",
            "pay_method",
            "state",
            "datetime",
            "est_delivery_time",
            "real_delivery_time",
        ]


class PurchaseSerializer(serializers.ModelSerializer):
    customer_id = serializers.IntegerField(
        source="delivery.customer_id", read_only=True
    )
    customer_name = serializers.CharField(
        source="delivery.customer.name", read_only=True
    )
    product_name = serializers.CharField(source="product.name", read_only=True)
    delivery_state = serializers.CharField(
        source="delivery.state", read_only=True
    )
    delivery_datetime = serializers.DateTimeField(
        source="delivery.datetime", read_only=True
    )

    class Meta:
        model = Purchase
        fields = [
            "id",
            "delivery",
            "customer_id",
            "customer_name",
            "product",
            "product_name",
            "amount",
            "delivery_state",
            "delivery_datetime",
        ]


class DeliveryErrorSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryError
        fields = ["id", "delivery", "product", "damaged", "incorrect"]


class FailedPurchaseSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.name", read_only=True)

    class Meta:
        model = FailedPurchase
        fields = [
            "id",
            "user",
            "user_name",
            "delivery",
            "error_source",
            "reason",
            "amount",
            "created_at",
        ]


class SesionSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.name", read_only=True)
    response_times = serializers.SerializerMethodField()

    class Meta:
        model = Sesion
        fields = [
            "sesion_id",
            "user",
            "user_name",
            "started_at",
            "ended_at",
            "is_active",
            "request_count",
            "total_response_time_ms",
            "avg_response_time_ms",
            "response_times",
        ]

    def get_response_times(self, obj):
        try:
            return json.loads(obj.response_times or "[]")
        except (TypeError, ValueError):
            return []
