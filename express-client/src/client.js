const BACKEND_URL = (
  process.env.BACKEND_URL || "http://127.0.0.1:8000/api"
).replace(/\/+$/, "");

const MAX_LOGS = 200;
const requestLogs = [];

export function getLogs() {
  return requestLogs;
}

export function clearLogs() {
  requestLogs.length = 0;
}

function addLog(entry) {
  requestLogs.unshift(entry);
  if (requestLogs.length > MAX_LOGS) {
    requestLogs.length = MAX_LOGS;
  }
}

/**
 * Reenvía una petición HTTP al backend Django y retorna status, headers relevantes y body.
 */
export async function forwardRequest(req, targetPath) {
  const query = new URLSearchParams(req.query).toString();
  const normalizedPath = targetPath.startsWith("/") ? targetPath : `/${targetPath}`;
  const url = `${BACKEND_URL}${normalizedPath}${query ? `?${query}` : ""}`;

  const headers = {
    Accept: "application/json",
  };

  const sessionId = req.headers["x-session-id"] || null;
  if (sessionId) {
    headers["X-Session-Id"] = sessionId;
  }
  if (req.headers.cookie) {
    headers["Cookie"] = req.headers.cookie;
  }

  const options = {
    method: req.method,
    headers,
  };

  if (!["GET", "HEAD"].includes(req.method) && req.body !== undefined) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(req.body);
  }

  const startedAt = performance.now();
  const response = await fetch(url, options);
  const clientDurationMs = Number((performance.now() - startedAt).toFixed(2));

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  const backendTime = response.headers.get("x-response-time");

  addLog({
    id: Date.now() + Math.random(),
    timestamp: new Date().toISOString(),
    method: req.method,
    endpoint: normalizedPath,
    status: response.status,
    backendTime: backendTime || "-",
    clientDurationMs,
    sessionId: sessionId || data?.sesion_id || null,
    response: data,
  });

  return {
    status: response.status,
    headers: {
      "x-response-time": backendTime,
      "server-timing": response.headers.get("server-timing"),
      "set-cookie": response.headers.getSetCookie?.() || [],
    },
    data,
  };
}

/**
 * Crea un handler de Express que conecta la ruta con un endpoint del backend Django.
 */
export function proxyHandler(buildPath) {
  return async (req, res) => {
    const targetPath =
      typeof buildPath === "function" ? buildPath(req) : buildPath;

    try {
      const result = await forwardRequest(req, targetPath);

      if (result.headers["x-response-time"]) {
        res.set("X-Backend-Response-Time", result.headers["x-response-time"]);
      }
      if (result.headers["server-timing"]) {
        res.set("Server-Timing", result.headers["server-timing"]);
      }
      if (result.headers["set-cookie"].length > 0) {
        res.set("Set-Cookie", result.headers["set-cookie"]);
      }

      if (result.status === 204) {
        return res.status(204).send();
      }
      return res.status(result.status).json(result.data);
    } catch (error) {
      addLog({
        id: Date.now() + Math.random(),
        timestamp: new Date().toISOString(),
        method: req.method,
        endpoint: targetPath,
        status: 502,
        backendTime: "-",
        clientDurationMs: 0,
        sessionId: req.headers["x-session-id"] || null,
        response: { error: error.message },
      });

      return res.status(502).json({
        detail: "Error al conectar con el backend Django.",
        error: error.message,
      });
    }
  };
}
