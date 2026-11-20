const STORAGE_KEY = "sisifo_auth";
const VALID_ROLES = new Set(["repartidor", "cliente", "administrador"]);

export function getStoredAuth() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
  } catch {
    return null;
  }
}

const authProvider = {
  async login({ username, password }) {
    const response = await fetch("/api/auth/login/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: username, password }),
    });

    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || "Credenciales inválidas");
    }

    const role = String(data.role || "").toLowerCase();
    if (!VALID_ROLES.has(role)) {
      throw new Error(
        `Rol no reconocido: '${data.role}'. Debe ser repartidor, cliente o administrador.`
      );
    }

    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        sesion_id: data.sesion_id,
        user_id: data.user_id,
        name: data.name,
        role,
        started_at: data.started_at,
      })
    );
  },

  async logout() {
    const auth = getStoredAuth();
    if (auth?.sesion_id) {
      await fetch("/api/auth/logout/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Id": String(auth.sesion_id),
        },
      }).catch(() => {});
    }
    localStorage.removeItem(STORAGE_KEY);
  },

  async checkError(error) {
    const status = error?.status;
    if (status === 401 || status === 403) {
      localStorage.removeItem(STORAGE_KEY);
      throw error;
    }
  },

  async checkAuth() {
    const auth = getStoredAuth();
    if (!auth?.sesion_id || !VALID_ROLES.has(auth.role)) {
      throw new Error("Sesión no iniciada");
    }
  },

  async getIdentity() {
    const auth = getStoredAuth();
    if (!auth) {
      throw new Error("Sin identidad");
    }
    return {
      id: auth.user_id,
      fullName: `${auth.name} (${auth.role})`,
    };
  },

  async getPermissions() {
    const auth = getStoredAuth();
    return auth?.role || null;
  },
};

export default authProvider;
