import { getStoredAuth } from "./authProvider";

const PK_BY_RESOURCE = {
  categories: "category_id",
  suppliers: "supplier_id",
  products: "product_id",
  users: "user_id",
  deliveries: "delivery_id",
  sesiones: "sesion_id",
};

function normalizeRecord(resource, record) {
  const pk = PK_BY_RESOURCE[resource] || "id";
  return { ...record, id: record[pk] ?? record.id };
}

async function apiFetch(url, options = {}) {
  const auth = getStoredAuth();
  const headers = {
    Accept: "application/json",
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(auth?.sesion_id ? { "X-Session-Id": String(auth.sesion_id) } : {}),
    ...options.headers,
  };

  const response = await fetch(url, { ...options, headers });
  const data = response.status === 204 ? null : await response.json().catch(() => ({}));

  if (!response.ok) {
    const err = new Error(data?.detail || response.statusText || "Error en la API");
    err.status = response.status;
    throw err;
  }
  return data;
}

const dataProvider = {
  async getList(resource, params) {
    const page = params.pagination?.page || 1;
    const query = new URLSearchParams({ page: String(page) });
    if (params.sort?.field) {
      const prefix = params.sort.order === "DESC" ? "-" : "";
      query.set("ordering", `${prefix}${params.sort.field}`);
    }
    if (params.filter) {
      for (const [key, value] of Object.entries(params.filter)) {
        if (value === undefined || value === null || value === "") continue;
        const paramName = key === "q" ? "search" : key;
        query.set(paramName, String(value));
      }
    }
    const data = await apiFetch(`/api/${resource}/?${query.toString()}`);
    const items = Array.isArray(data) ? data : data.results || [];
    const total = Array.isArray(data) ? data.length : data.count ?? items.length;
    return {
      data: items.map((item) => normalizeRecord(resource, item)),
      total,
    };
  },

  async getOne(resource, params) {
    const data = await apiFetch(`/api/${resource}/${params.id}/`);
    return { data: normalizeRecord(resource, data) };
  },

  async getMany(resource, params) {
    const results = await Promise.all(
      params.ids.map((id) => apiFetch(`/api/${resource}/${id}/`))
    );
    return { data: results.map((item) => normalizeRecord(resource, item)) };
  },

  async getManyReference(resource, params) {
    const query = new URLSearchParams({
      [params.target]: String(params.id),
    });
    const data = await apiFetch(`/api/${resource}/?${query.toString()}`);
    const items = Array.isArray(data) ? data : data.results || [];
    return {
      data: items.map((item) => normalizeRecord(resource, item)),
      total: Array.isArray(data) ? data.length : data.count ?? items.length,
    };
  },

  async create(resource, params) {
    const data = await apiFetch(`/api/${resource}/`, {
      method: "POST",
      body: JSON.stringify(params.data),
    });
    return { data: normalizeRecord(resource, data) };
  },

  async update(resource, params) {
    const data = await apiFetch(`/api/${resource}/${params.id}/`, {
      method: "PUT",
      body: JSON.stringify(params.data),
    });
    return { data: normalizeRecord(resource, data) };
  },

  async updateMany(resource, params) {
    await Promise.all(
      params.ids.map((id) =>
        apiFetch(`/api/${resource}/${id}/`, {
          method: "PATCH",
          body: JSON.stringify(params.data),
        })
      )
    );
    return { data: params.ids };
  },

  async delete(resource, params) {
    await apiFetch(`/api/${resource}/${params.id}/`, { method: "DELETE" });
    return { data: { id: params.id } };
  },

  async deleteMany(resource, params) {
    await Promise.all(
      params.ids.map((id) =>
        apiFetch(`/api/${resource}/${id}/`, { method: "DELETE" })
      )
    );
    return { data: params.ids };
  },
};

export default dataProvider;
