import json

from rest_framework import serializers
from django.contrib.auth.hashers import make_password
from django.db import connection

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
    password = serializers.CharField(write_only=True, required=False, allow_blank=False)

    class Meta:
        model = User
        fields = ["user_id", "name", "password", "role", "purchases", "distance"]

    def create(self, validated_data):
        if "password" in validated_data:
            validated_data["password"] = make_password(validated_data["password"])
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if "password" in validated_data:
            validated_data["password"] = make_password(validated_data["password"])

        assignments = []
        params = []

        if "name" in validated_data:
            assignments.append("name = %s")
            params.append(validated_data["name"])
        if "password" in validated_data:
            assignments.append("password = %s")
            params.append(validated_data["password"])
        if "role" in validated_data:
            assignments.append("role = %s")
            params.append(validated_data["role"])
        if "purchases" in validated_data:
            assignments.append("purchases = %s")
            params.append(validated_data["purchases"])
        if "distance" in validated_data:
            assignments.append("distance = %s")
            params.append(validated_data["distance"])

        if assignments:
            params.append(instance.pk)
            sql = f"UPDATE users SET {', '.join(assignments)} WHERE user_id = %s"
            with connection.cursor() as cursor:
                cursor.execute(sql, params)
            instance.refresh_from_db()

        return instance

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

class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=False)

    class Meta:
        model = User
        fields = ["user_id", "name", "password", "role", "purchases", "distance"]

    def create(self, validated_data):
        if "password" in validated_data:
            validated_data["password"] = make_password(validated_data["password"])
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if "password" in validated_data:
            validated_data["password"] = make_password(validated_data["password"])
        return super().update(instance, validated_data)


class DeliverySerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    driver_name = serializers.CharField(source="driver.name", read_only=True)

    class Meta:
        model = Delivery
        fields = [
            "delivery_id",
            "customer",
            "customer_name",
            "driver",
            "driver_name",
            "pay_method",
            "state",
            "datetime",
            "est_delivery_time",
            "real_delivery_time",
        ]