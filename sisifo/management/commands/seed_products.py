from django.core.management.base import BaseCommand

from sisifo.models import Category, Product, Supplier


class Command(BaseCommand):
    help = "Inserta categorías, proveedores y productos de prueba en DuckDB."

    def handle(self, *args, **options):
        cat_electronica, _ = Category.objects.get_or_create(name="Electrónica")
        cat_hogar, _ = Category.objects.get_or_create(name="Hogar")
        cat_oficina, _ = Category.objects.get_or_create(name="Oficina")

        sup_andes, _ = Supplier.objects.get_or_create(name="Distribuidora Andes")
        sup_pacifico, _ = Supplier.objects.get_or_create(name="Importadora Pacífico")

        sample_products = [
            {
                "name": "Teclado Mecánico RGB",
                "category": cat_electronica,
                "supplier": sup_andes,
                "info": "Switches rojos, formato TKL",
                "price": 49990,
                "cost": 28000,
                "stock": 25,
                "guarantee": 12,
            },
            {
                "name": "Mouse Inalámbrico Ergonómico",
                "category": cat_electronica,
                "supplier": sup_andes,
                "info": "Sensor óptico 16000 DPI, USB-C",
                "price": 29990,
                "cost": 15000,
                "stock": 40,
                "guarantee": 12,
            },
            {
                "name": "Monitor 27 pulgadas IPS",
                "category": cat_electronica,
                "supplier": sup_pacifico,
                "info": "Resolución QHD 144Hz",
                "price": 219990,
                "cost": 145000,
                "stock": 10,
                "guarantee": 24,
            },
            {
                "name": "Silla Ergonómica Mesh",
                "category": cat_oficina,
                "supplier": sup_pacifico,
                "info": "Soporte lumbar ajustable",
                "price": 139990,
                "cost": 82000,
                "stock": 15,
                "guarantee": 18,
            },
            {
                "name": "Lámpara LED Escritorio",
                "category": cat_hogar,
                "supplier": sup_andes,
                "info": "Luz regulable 3 temperaturas",
                "price": 19990,
                "cost": 9500,
                "stock": 50,
                "guarantee": 6,
            },
        ]

        created_count = 0
        for item in sample_products:
            _, created = Product.objects.get_or_create(
                name=item["name"],
                defaults=item,
            )
            if created:
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed completado: {created_count} productos nuevos creados "
                f"(total en BD: {Product.objects.count()})."
            )
        )
