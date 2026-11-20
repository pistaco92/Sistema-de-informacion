from django.contrib import admin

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

admin.site.register(Category)
admin.site.register(Supplier)
admin.site.register(Product)
admin.site.register(Composition)
admin.site.register(User)
admin.site.register(Rating)
admin.site.register(Delivery)
admin.site.register(Purchase)
admin.site.register(DeliveryError)
admin.site.register(FailedPurchase)
admin.site.register(Sesion)
