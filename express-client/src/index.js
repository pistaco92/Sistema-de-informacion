import path from "node:path";
import { fileURLToPath } from "node:url";
import express from "express";
import { clearLogs, getLogs } from "./client.js";
import apiRouter from "./routes.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const app = express();
const PORT = Number(process.env.PORT || 3000);
const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000/api";

app.use(express.json());
app.use(express.static(path.join(__dirname, "..", "public")));

app.get("/logs", (_req, res) => {
  res.json({ logs: getLogs() });
});

app.delete("/logs", (_req, res) => {
  clearLogs();
  res.status(204).send();
});

app.use("/", apiRouter);

app.listen(PORT, () => {
  console.log(
    `Express Testing UI escuchando en http://localhost:${PORT} -> Backend: ${BACKEND_URL}`
  );
});
