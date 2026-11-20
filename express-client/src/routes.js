import { Router } from "express";
import { proxyHandler } from "./client.js";

const router = Router();

const CRUD_RESOURCES = [
  "categories",
  "suppliers",
  "products",
  "compositions",
  "users",
  "ratings",
  "deliveries",
  "purchases",
  "delivery-errors",
];

// Endpoints de estado y autenticación
router.get("/health", proxyHandler("/health/"));
router.post("/auth/signup", proxyHandler("/auth/signup/"));
router.post("/auth/login", proxyHandler("/auth/login/"));
router.post("/auth/logout", proxyHandler("/auth/logout/"));

// Endpoints de KPIs
router.get("/kpis", proxyHandler("/kpis/"));
router.get(
  "/kpis/:kpiName",
  proxyHandler((req) => `/kpis/${req.params.kpiName}/`)
);

// Endpoints de sesiones (solo lectura para KPI)
router.get("/sesiones", proxyHandler("/sesiones/"));
router.get("/sesiones/:id", proxyHandler((req) => `/sesiones/${req.params.id}/`));

// Endpoints CRUD de cada recurso del modelo relacional
for (const resource of CRUD_RESOURCES) {
  const listPath = `/${resource}/`;
  const detailPath = (req) => `/${resource}/${req.params.id}/`;

  router.get(`/${resource}`, proxyHandler(listPath));
  router.post(`/${resource}`, proxyHandler(listPath));
  router.get(`/${resource}/:id`, proxyHandler(detailPath));
  router.put(`/${resource}/:id`, proxyHandler(detailPath));
  router.patch(`/${resource}/:id`, proxyHandler(detailPath));
  router.delete(`/${resource}/:id`, proxyHandler(detailPath));
}

export default router;
