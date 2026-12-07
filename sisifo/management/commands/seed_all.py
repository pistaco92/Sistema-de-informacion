"""
Carga de datos de TechMarket (Sísifo) a partir de electronics_product.csv.

Uso:
    python manage.py seed_all                 # carga con valores por defecto
    python manage.py seed_all --reset         # borra todo y vuelve a cargar
    python manage.py seed_all --products 300 --clients 100 --seed 7

Requisitos:
    - Haber corrido `python manage.py migrate`.
    - Copiar electronics_product.csv a sisifo/data/ (o usar --csv RUTA).

Qué hace:
    - Productos reales del CSV (nombre, marca, precio en INR convertido a CLP).
    - Categorías y proveedores derivados del nombre (el CSV no los trae).
    - Usuarios, pedidos, compras, errores de entrega, calificaciones,
      compras fallidas, sesiones y web_responses generados de forma coherente.

Todos los parámetros que conviene ajustar están en las constantes de abajo.
Los usuarios se crean con contraseña "1234" (hasheada).
"""

import csv
import json
import math
import random
import re
import textwrap
import unicodedata
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from sisifo.models import (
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
    WebResponse,
)

# --------------------------------------------------------------------------
# Parámetros ajustables
# --------------------------------------------------------------------------
DEFAULT_CSV = Path(__file__).resolve().parents[2] / "data" / "electronics_product.csv"

INR_TO_CLP = 11               # 1 rupia = 11 pesos chilenos
MIN_INR, MAX_INR = 100, 200_000
TOP_BRANDS = 15               # proveedores = marcas más frecuentes
BRAND_BLOCKLIST = {"thegiftkart", "pikkme", "popio", "sounce", "cedo", "robustrion"}

PASSWORD_PLAIN = "1234"
N_ADMINS = 2
N_DRIVERS = 8
DAYS_BACK = 90                # historial de pedidos y sesiones

COST_RATIO = (0.60, 0.82)     # cost = price * U(a, b); con IVA 19% da ~15% de margen
N_ZERO_STOCK = 8              # productos agotados (KPI 8)
N_COMBOS = 10                 # productos "pack" que alimentan la tabla composition
P_ON_TIME = 0.80              # prob. de entrega a tiempo (KPI 2)
P_DELIVERY_ERROR = 0.09       # prob. de entrega con dañado/incorrecto (KPI 6)
P_RATING = 0.35               # prob. de calificar un producto comprado
N_FAILED = 12                 # compras fallidas (KPI 1)

CATEGORY_RULES = [
    ("Accesorios", r"\b(case|cover|protector|tempered|screen guard|pouch|tripod|stand|mount|holder|strap|stylus)\b"),
    ("Smartphones", r"\d+\s?gb\s*(ram|storage)|\b5g\b|smartphone"),
    ("Smartwatches", r"smart\s?watch|\bwatch\b|\bband\b"),
    ("Televisores", r"\btv\b|television"),
    ("Audífonos y parlantes", r"earphone|earbud|headphone|neckband|speaker|soundbar|airdopes|\bbuds\b|headset|\btws\b"),
    ("Cámaras", r"camera|gopro|dslr|webcam|cctv"),
    ("Cargadores y cables", r"charger|cable|adapter|power bank|powerbank"),
]
GUARANTEE_BY_CATEGORY = {
    "Smartphones": [12, 12, 24],
    "Smartwatches": [12],
    "Televisores": [12, 24],
    "Audífonos y parlantes": [6, 12],
    "Cámaras": [12, 24],
    "Cargadores y cables": [6, 12],
    "Accesorios": [3, 6],
}
PACK_PAIRS = [
    ("Smartphones", "Audífonos y parlantes"),
    ("Smartphones", "Cargadores y cables"),
    ("Smartphones", "Accesorios"),
    ("Smartwatches", "Cargadores y cables"),
    ("Cámaras", "Accesorios"),
    ("Televisores", "Accesorios"),
]

FIRST_NAMES = [
    "Camila", "Sofía", "Valentina", "Javiera", "Catalina", "Francisca", "Constanza",
    "Fernanda", "Antonia", "Isidora", "Matías", "Benjamín", "Joaquín", "Sebastián",
    "Nicolás", "Vicente", "Tomás", "Felipe", "Diego", "Cristóbal", "Ignacio",
    "Maximiliano", "Martín", "Agustín", "Gabriela", "Daniela", "Carolina", "Pablo",
    "Andrés", "Rodrigo",
]
LAST_NAMES = [
    "González", "Muñoz", "Rojas", "Díaz", "Pérez", "Soto", "Contreras", "Silva",
    "Martínez", "Sepúlveda", "Morales", "Rodríguez", "López", "Fuentes", "Hernández",
    "Torres", "Araya", "Flores", "Espinoza", "Valenzuela", "Castillo", "Tapia",
    "Reyes", "Gutiérrez", "Castro", "Pizarro", "Álvarez", "Vásquez", "Sánchez", "Fernández",
]
COMMENTS = {
    5: ["Excelente producto, llegó rápido.", "Muy buena calidad, lo recomiendo.", "Tal cual la descripción, quedé conforme."],
    4: ["Buen producto, cumple lo esperado.", "Bien en general, el embalaje podría mejorar."],
    3: ["Cumple, pero esperaba algo más.", "Regular, funciona pero nada especial."],
    2: ["No era lo que esperaba.", "Tardó más de lo prometido y la calidad es baja."],
    1: ["Mala experiencia, no lo recomiendo.", "Llegó con problemas."],
}
FAILED_REASONS = {
    FailedPurchase.ERROR_USUARIO: [
        "Tarjeta rechazada por el banco emisor",
        "Datos de tarjeta inválidos",
        "Dirección de entrega incompleta",
        "Fondos insuficientes",
    ],
    FailedPurchase.ERROR_SISTEMA: [
        "Timeout de la pasarela de pago",
        "Stock desincronizado al confirmar",
        "Error al registrar el pedido",
        "Pago invalidado sin motivo",
    ],
}


# --------------------------------------------------------------------------
# Lectura y limpieza del CSV
# --------------------------------------------------------------------------
def parse_price_inr(raw):
    """'₹10,999' -> 10999. Devuelve None si no hay precio."""
    if not raw:
        return None
    digits = re.sub(r"[^\d]", "", raw.split(".")[0])
    return int(digits) if digits else None


def classify(name):
    low = name.lower()
    for category, pattern in CATEGORY_RULES:
        if re.search(pattern, low):
            return category
    return None


def brand_of(name):
    parts = name.split()
    if not parts:
        return None
    token = parts[0].strip(",.;:-|")
    if len(token) < 2 or not token[0].isalnum() or token.lower() in BRAND_BLOCKLIST:
        return None
    return token


def short(text, width):
    return textwrap.shorten(text, width=width, placeholder="…")


def slug(text):
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", ascii_text.lower())


def load_catalog(csv_path):
    seen, rows = set(), []
    with open(csv_path, encoding="utf-8", newline="") as fh:
        for rec in csv.DictReader(fh):
            name = (rec.get("name") or "").strip()
            if not name or name in seen:
                continue
            seen.add(name)
            inr = parse_price_inr(rec.get("discount_price")) or parse_price_inr(
                rec.get("actual_price")
            )
            if not inr or inr < MIN_INR or inr > MAX_INR:
                continue
            category, brand = classify(name), brand_of(name)
            if category is None or brand is None:
                continue
            rows.append({"full_name": name, "category": category, "brand": brand, "inr": inr})
    return rows


def build_specs(rows, n_products, rng):
    """Elige n_products productos repartidos entre categorías y marcas top."""
    counts = Counter(r["brand"].lower() for r in rows)
    top = {b for b, _ in counts.most_common(TOP_BRANDS)}
    casing = defaultdict(Counter)
    for r in rows:
        casing[r["brand"].lower()][r["brand"]] += 1
    display = {b: c.most_common(1)[0][0] for b, c in casing.items()}

    rows = [dict(r, brand=display[r["brand"].lower()]) for r in rows if r["brand"].lower() in top]
    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r["category"]].append(r)

    per_cat = math.ceil(n_products / len(by_cat))
    chosen, names_seen = [], set()

    def take(pool, limit):
        taken = 0
        for r in pool:
            if taken >= limit:
                break
            short_name = short(r["full_name"], 90)
            if short_name in names_seen:
                continue
            names_seen.add(short_name)
            chosen.append(dict(r, name=short_name))
            taken += 1

    for cat in sorted(by_cat):
        pool = by_cat[cat][:]
        rng.shuffle(pool)
        take(pool, per_cat)

    if len(chosen) < n_products:  # completa si alguna categoría tenía pocos
        used = {c["full_name"] for c in chosen}
        rest = [r for r in rows if r["full_name"] not in used]
        rng.shuffle(rest)
        take(rest, n_products - len(chosen))
    chosen = chosen[:n_products]

    specs = []
    for r in chosen:
        price = max(1000, int(round(r["inr"] * INR_TO_CLP / 10.0)) * 10)
        specs.append(
            {
                "name": r["name"],
                "info": short(r["full_name"], 300),
                "brand": r["brand"],
                "category": r["category"],
                "price": price,
                "cost": int(price * rng.uniform(*COST_RATIO)),
                "stock": rng.randint(8, 60),
                "guarantee": rng.choice(GUARANTEE_BY_CATEGORY[r["category"]]),
            }
        )
    for idx in rng.sample(range(len(specs)), min(N_ZERO_STOCK, len(specs))):
        specs[idx]["stock"] = 0
    return specs


# --------------------------------------------------------------------------
# Planificación en memoria (todo se calcula ANTES de insertar, así no hay
# UPDATE sobre filas referenciadas, que DuckDB no tolera bien)
# --------------------------------------------------------------------------
def build_people(rng, n_clients):
    people = [
        {"name": "admin@techmarket.cl", "role": User.ROLE_ADMINISTRADOR, "distance": None},
        {"name": "gerente@techmarket.cl", "role": User.ROLE_ADMINISTRADOR, "distance": None},
    ][:N_ADMINS]
    for i in range(1, N_DRIVERS + 1):
        people.append(
            {"name": f"repartidor{i}@techmarket.cl", "role": User.ROLE_REPARTIDOR,
             "distance": rng.randint(1000, 20000)}
        )
    used = {p["name"] for p in people}
    while sum(1 for p in people if p["role"] == User.ROLE_CLIENTE) < n_clients:
        email = f"{slug(rng.choice(FIRST_NAMES))}.{slug(rng.choice(LAST_NAMES))}@correo.cl"
        if email in used:
            email = email.replace("@", f"{rng.randint(2, 99)}@")
            if email in used:
                continue
        used.add(email)
        people.append(
            {"name": email, "role": User.ROLE_CLIENTE, "distance": rng.randint(500, 15000)}
        )
    for p in people:
        p["purchases"] = 0
    return people


def plan_deliveries(rng, now, clients, n_drivers, specs):
    remaining = [s["stock"] for s in specs]
    plan = []
    for c_idx, client in enumerate(clients):
        n_del = rng.choices([0, 1, 2, 3, 4, 5, 6, 7], [10, 50, 15, 13, 5, 3, 2, 2])[0]
        for _ in range(n_del):
            dt = now - timedelta(minutes=rng.randint(30, DAYS_BACK * 24 * 60))
            candidates = [i for i, r in enumerate(remaining) if r > 0]
            k = min(rng.choices([1, 2, 3, 4], [45, 30, 15, 10])[0], len(candidates))
            items = []
            for spec_idx in rng.sample(candidates, k):
                amount = min(rng.choices([1, 2, 3], [70, 22, 8])[0], remaining[spec_idx])
                remaining[spec_idx] -= amount
                items.append((spec_idx, amount))

            est = int(20 + client["distance"] / 1000 * 3 + rng.randint(0, 10))
            age_hours = (now - dt).total_seconds() / 3600
            if age_hours < 48:
                state, real = rng.choice(["pendiente", "en camino"]), None
            else:
                state = "entregado"
                if rng.random() < P_ON_TIME:
                    real = max(5, int(est * rng.uniform(0.6, 1.0)))
                else:
                    real = int(est * rng.uniform(1.1, 1.8))

            error = None
            if state == "entregado" and rng.random() < P_DELIVERY_ERROR:
                damaged = rng.random() < 0.6
                error = {
                    "spec": rng.choice(items)[0],
                    "damaged": damaged,
                    "incorrect": (not damaged) or rng.random() < 0.1,
                }
            plan.append(
                {
                    "client": c_idx,
                    "driver": rng.randrange(n_drivers),
                    "datetime": dt,
                    "state": state,
                    "pay": rng.choices(["Debito", "Credito", "Mercado Libre"], [40, 35, 25])[0],
                    "est": est,
                    "real": real,
                    "items": items,
                    "error": error,
                }
            )
            client["purchases"] += 1
    for i, spec in enumerate(specs):  # stock final = inicial - vendido
        spec["stock"] = remaining[i]
    return plan


def plan_ratings(rng, plan):
    rated, ratings = set(), []
    for d in plan:
        if d["state"] != "entregado":
            continue
        for spec_idx, _ in d["items"]:
            key = (d["client"], spec_idx)
            if key in rated or rng.random() > P_RATING:
                continue
            rated.add(key)
            score = rng.choices([1, 2, 3, 4, 5], [5, 7, 13, 30, 45])[0]
            comment = rng.choice(COMMENTS[score]) if rng.random() < 0.6 else None
            ratings.append({"client": d["client"], "spec": spec_idx, "score": score, "comment": comment})
    return ratings


def plan_failed(rng, now, n_clients):
    failed = []
    for i in range(N_FAILED):
        source = FailedPurchase.ERROR_USUARIO if i % 2 == 0 else FailedPurchase.ERROR_SISTEMA
        failed.append(
            {
                "client": rng.randrange(n_clients),
                "source": source,
                "reason": rng.choice(FAILED_REASONS[source]),
                "amount": rng.randint(15, 400) * 1000,
                "created_at": now - timedelta(minutes=rng.randint(30, DAYS_BACK * 24 * 60)),
            }
        )
    return failed


def plan_sessions(rng, now, people):
    sessions = []
    for p_idx, p in enumerate(people):
        n = {User.ROLE_CLIENTE: rng.randint(1, 6),
             User.ROLE_REPARTIDOR: rng.randint(10, 25),
             User.ROLE_ADMINISTRADOR: rng.randint(3, 8)}[p["role"]]
        base = min(4200, max(700, rng.gauss(1900, 450)))
        for _ in range(n):
            started = now - timedelta(minutes=rng.randint(10, DAYS_BACK * 24 * 60))
            ended = min(now, started + timedelta(minutes=rng.randint(5, 90)))
            count = rng.randint(5, 60)
            times = [round(max(120.0, rng.gauss(base, base * 0.35)), 2) for _ in range(count)]
            total = round(sum(times), 2)
            sessions.append(
                {
                    "person": p_idx,
                    "started_at": started,
                    "ended_at": ended,
                    "times": times,
                    "count": count,
                    "total": total,
                    "avg": round(total / count, 2),
                }
            )
    return sessions


# --------------------------------------------------------------------------
# Comando
# --------------------------------------------------------------------------
class Command(BaseCommand):
    help = "Carga productos reales (CSV) y datos coherentes para todas las tablas de Sísifo."

    def add_arguments(self, parser):
        parser.add_argument("--csv", default=str(DEFAULT_CSV), help="Ruta de electronics_product.csv")
        parser.add_argument("--products", type=int, default=250, help="Productos del CSV a cargar")
        parser.add_argument("--clients", type=int, default=80, help="Cantidad de clientes")
        parser.add_argument("--seed", type=int, default=42, help="Semilla (mismos datos cada vez)")
        parser.add_argument("--reset", action="store_true", help="Borra todos los datos antes de cargar")

    def handle(self, *args, **opts):
        csv_path = Path(opts["csv"])
        if not csv_path.exists():
            raise CommandError(
                f"No se encontró el CSV en {csv_path}. Copia electronics_product.csv "
                "a sisifo/data/ o indica la ruta con --csv."
            )
        if not opts["reset"] and (Product.objects.exists() or User.objects.exists()):
            raise CommandError("La BD ya tiene datos. Usa --reset para borrar y volver a cargar.")

        rng = random.Random(opts["seed"])
        now = timezone.now()

        rows = load_catalog(csv_path)
        specs = build_specs(rows, opts["products"], rng)
        if len(specs) < 100:
            self.stdout.write(self.style.WARNING(
                f"Solo se pudieron armar {len(specs)} productos (el enunciado pide >= 100 "
                "en una tabla crítica; purchases lo compensará, pero revisa el CSV)."
            ))

        people = build_people(rng, opts["clients"])
        clients = [p for p in people if p["role"] == User.ROLE_CLIENTE]
        drivers = [p for p in people if p["role"] == User.ROLE_REPARTIDOR]
        deliveries = plan_deliveries(rng, now, clients, len(drivers), specs)
        ratings = plan_ratings(rng, deliveries)
        failed = plan_failed(rng, now, len(clients))
        sessions = plan_sessions(rng, now, people)

        # Permite fijar manualmente started_at / created_at (histórico)
        for model, field in ((Sesion, "started_at"), (FailedPurchase, "created_at")):
            model._meta.get_field(field).auto_now_add = False

        with transaction.atomic():
            if opts["reset"]:
                self._wipe()
            n_combos = self._insert(rng, now, specs, people, clients, drivers,
                                    deliveries, ratings, failed, sessions)

        self._summary(n_combos)

    # ---------------------------------------------------------------
    def _wipe(self):
        for model in (WebResponse, Sesion, FailedPurchase, DeliveryError, Purchase,
                      Rating, Delivery, Composition, Product, Supplier, Category, User):
            model.objects.all().delete()

    def _insert(self, rng, now, specs, people, clients, drivers, deliveries, ratings, failed, sessions):
        cats = {n: Category.objects.create(name=n) for n in sorted({s["category"] for s in specs})}
        sups = {n: Supplier.objects.create(name=n) for n in sorted({s["brand"] for s in specs})}
        products = [
            Product.objects.create(
                category=cats[s["category"]], supplier=sups[s["brand"]], name=s["name"],
                info=s["info"], price=s["price"], cost=s["cost"], stock=s["stock"],
                guarantee=s["guarantee"],
            )
            for s in specs
        ]

        hashed = make_password(PASSWORD_PLAIN)  # un solo hash para todos (más rápido)
        for p in people:
            p["obj"] = User.objects.create(
                name=p["name"], password=hashed, role=p["role"],
                purchases=p["purchases"], distance=p["distance"],
            )

        for d in deliveries:
            obj = Delivery.objects.create(
                customer=clients[d["client"]]["obj"], driver=drivers[d["driver"]]["obj"],
                pay_method=d["pay"], state=d["state"], datetime=d["datetime"],
                est_delivery_time=d["est"], real_delivery_time=d["real"],
            )
            for spec_idx, amount in d["items"]:
                Purchase.objects.create(delivery=obj, product=products[spec_idx], amount=amount)
            if d["error"]:
                DeliveryError.objects.create(
                    delivery=obj, product=products[d["error"]["spec"]],
                    damaged=d["error"]["damaged"], incorrect=d["error"]["incorrect"],
                )

        for r in ratings:
            Rating.objects.create(
                product=products[r["spec"]], user=clients[r["client"]]["obj"],
                score=r["score"], comment=r["comment"],
            )

        for f in failed:
            FailedPurchase.objects.create(
                user=clients[f["client"]]["obj"], delivery=None, error_source=f["source"],
                reason=f["reason"], amount=f["amount"], created_at=f["created_at"],
            )

        per_client = defaultdict(lambda: [0, 0.0, 0])  # sesiones, ms totales, requests
        for s in sessions:
            person = people[s["person"]]
            Sesion.objects.create(
                user=person["obj"], started_at=s["started_at"], ended_at=s["ended_at"],
                is_active=False, response_times=json.dumps(s["times"]),
                request_count=s["count"], total_response_time_ms=s["total"],
                avg_response_time_ms=s["avg"],
            )
            if person["role"] == User.ROLE_CLIENTE:
                acc = per_client[s["person"]]
                acc[0] += 1
                acc[1] += s["total"]
                acc[2] += s["count"]
        for p_idx, (n_sessions, total_ms, n_requests) in per_client.items():
            WebResponse.objects.create(
                customer=people[p_idx]["obj"],
                mean_response_time=int(round(total_ms / n_requests)),
                sessions=n_sessions,
            )

        return self._make_combos(rng, products, specs)

    def _make_combos(self, rng, products, specs):
        """Crea productos 'pack' y su composición (tabla composition)."""
        by_cat = defaultdict(list)
        for prod, spec in zip(products, specs):
            if prod.stock > 0:
                by_cat[spec["category"]].append(prod)
        made, pairs_seen = 0, set()
        for _ in range(N_COMBOS * 5):
            if made >= N_COMBOS:
                break
            cat_a, cat_b = rng.choice(PACK_PAIRS)
            if not by_cat[cat_a] or not by_cat[cat_b]:
                continue
            a, b = rng.choice(by_cat[cat_a]), rng.choice(by_cat[cat_b])
            if (a.pk, b.pk) in pairs_seen:
                continue
            pairs_seen.add((a.pk, b.pk))
            pack = Product.objects.create(
                category=a.category, supplier=a.supplier,
                name=f"Pack {short(a.name, 40)} + {short(b.name, 40)}",
                info=f"Pack promocional: {a.name} y {b.name}.",
                price=int(round((a.price + b.price) * 0.95 / 10)) * 10,
                cost=a.cost + b.cost, stock=rng.randint(3, 15),
                guarantee=min(a.guarantee, b.guarantee),
            )
            Composition.objects.create(parent=pack, component=a, amount=1)
            Composition.objects.create(parent=pack, component=b, amount=1)
            made += 1
        return made

    # ---------------------------------------------------------------
    def _summary(self, n_combos):
        self.stdout.write(self.style.SUCCESS("\nCarga completada. Filas por tabla:"))
        for model in (Category, Supplier, Product, Composition, User, Rating, Delivery,
                      Purchase, DeliveryError, FailedPurchase, Sesion, WebResponse):
            self.stdout.write(f"  {model._meta.db_table:<18} {model.objects.count():>5}")
        self.stdout.write(
            f"\nLogins de prueba (contraseña {PASSWORD_PLAIN}): admin@techmarket.cl, "
            "repartidor1@techmarket.cl y cualquier cliente "
            f"(ej. {User.objects.filter(role=User.ROLE_CLIENTE).first().name})."
        )
        self._print_kpis()

    def _print_kpis(self):
        try:
            from sisifo.kpis import KPI_REGISTRY
        except Exception:
            return
        headline = {
            "transaction-error-rate": ("transaction_error_rate_pct", "%"),
            "on-time-delivery": ("otif_rate_pct", "%"),
            "good-condition-deliveries": ("good_condition_rate_pct", "%"),
            "retention-rate": ("retention_rate_pct", "%"),
            "gross-profit-margin": ("gross_profit_margin_pct", "%"),
            "user-response-latency": ("global_avg_response_time_ms", " ms"),
            "out-of-stock": ("current_out_of_stock_products", " productos"),
        }
        self.stdout.write("\nVista previa de KPIs:")
        for name, (key, unit) in headline.items():
            try:
                res = KPI_REGISTRY[name]()
                self.stdout.write(f"  {name:<28} {res[key]}{unit}  [{res['goals']['status']}]")
            except Exception as exc:  # p. ej. Redis apagado en kpis que usan cache
                self.stdout.write(self.style.WARNING(f"  {name:<28} no disponible ({exc})"))
