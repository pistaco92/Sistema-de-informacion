import React, { useCallback, useEffect, useState } from "react";
import {
  Admin,
  Create,
  Datagrid,
  Edit,
  List,
  NumberField,
  NumberInput,
  ReferenceInput,
  Resource,
  SearchInput,
  SelectInput,
  SimpleForm,
  TextField,
  TextInput,
  BooleanField,
  BooleanInput,
  usePermissions,
} from "react-admin";
import authProvider, { getStoredAuth } from "./authProvider";
import dataProvider from "./dataProvider";

const ROLE_DESCRIPTIONS = {
  administrador: "Acceso total: usuarios, catálogo, entregas, errores y sesiones KPI.",
  repartidor: "Gestión de entregas asignadas, compras y reporte de errores.",
  cliente: "Consulta de catálogo de productos, categorías, entregas y calificaciones.",
};

function Dashboard() {
  const { permissions } = usePermissions();
  const auth = getStoredAuth();
  const [errorKpi, setErrorKpi] = useState(null);
  const [latencyKpi, setLatencyKpi] = useState(null);
  const [visitsKpi, setVisitsKpi] = useState(null);
  const [conditionKpi, setConditionKpi] = useState(null);
  const [otifKpi, setOtifKpi] = useState(null);
  const [stockKpi, setStockKpi] = useState(null);
  const [retentionKpi, setRetentionKpi] = useState(null);
  const [profitKpi, setProfitKpi] = useState(null);
  const [loading, setLoading] = useState(false);

  const loadKpis = useCallback(async () => {
    setLoading(true);
    const headers = auth?.sesion_id
      ? { "X-Session-Id": String(auth.sesion_id) }
      : {};
    try {
      const [errRes, latRes, visRes, condRes, otifRes, stockRes, retRes, profRes] = await Promise.all([
        fetch("/api/kpis/transaction-error-rate/", { headers }),
        fetch("/api/kpis/user-response-latency/", { headers }),
        fetch("/api/kpis/daily-web-visits/", { headers }),
        fetch("/api/kpis/good-condition-deliveries/", { headers }),
        fetch("/api/kpis/on-time-delivery/", { headers }),
        fetch("/api/kpis/out-of-stock/", { headers }),
        fetch("/api/kpis/retention-rate/", { headers }),
        fetch("/api/kpis/gross-profit-margin/", { headers }),
      ]);
      if (errRes.ok) setErrorKpi(await errRes.json());
      if (latRes.ok) setLatencyKpi(await latRes.json());
      if (visRes.ok) setVisitsKpi(await visRes.json());
      if (condRes.ok) setConditionKpi(await condRes.json());
      if (otifRes.ok) setOtifKpi(await otifRes.json());
      if (stockRes.ok) setStockKpi(await stockRes.json());
      if (retRes.ok) setRetentionKpi(await retRes.json());
      if (profRes.ok) setProfitKpi(await profRes.json());
    } finally {
      setLoading(false);
    }
  }, [auth?.sesion_id]);

  useEffect(() => {
    loadKpis();
  }, [loadKpis]);

  const cardStyle = {
    border: "1px solid #e2e8f0",
    borderRadius: "8px",
    padding: "16px",
    background: "#fff",
    minWidth: "280px",
    flex: "1 1 320px",
  };

  const goalBadgeColor = (status) => {
    if (status === "stretch") return "#15803d";
    if (status === "on_target") return "#0369a1";
    return "#b91c1c";
  };

  return (
    <div style={{ padding: "24px", fontFamily: "system-ui, sans-serif", display: "grid", gap: "20px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
        <div>
          <h2 style={{ margin: 0 }}>Panel Sísifo — Sesión Activa</h2>
          <p style={{ margin: "4px 0", color: "#555" }}>
            <strong>Usuario:</strong> {auth?.name || "-"} | <strong>Rol:</strong> {permissions || auth?.role || "-"} | <strong>Sesión KPI:</strong> #{auth?.sesion_id || "-"}
          </p>
          <p style={{ margin: 0, color: "#64748b", fontSize: "0.9rem" }}>
            {ROLE_DESCRIPTIONS[permissions] || "Bienvenido al sistema."}
          </p>
        </div>
        <button
          onClick={loadKpis}
          disabled={loading}
          style={{
            padding: "8px 14px",
            borderRadius: "6px",
            border: "1px solid #cbd5e1",
            background: "#f8fafc",
            cursor: "pointer",
            fontWeight: 600,
          }}
        >
          {loading ? "Actualizando..." : "Actualizar KPIs"}
        </button>
      </div>

      <div style={{ display: "flex", flexWrap: "wrap", gap: "16px" }}>
        <div style={cardStyle}>
          <h3 style={{ marginTop: 0 }}>KPI: Tasa de Errores de Transacción</h3>
          {errorKpi ? (
            <>
              <div style={{ fontSize: "2rem", fontWeight: 700, color: goalBadgeColor(errorKpi.goals?.status) }}>
                {errorKpi.transaction_error_rate_pct}%
              </div>
              <p style={{ margin: "6px 0", fontSize: "0.9rem", color: "#475569" }}>
                Intentos totales: <strong>{errorKpi.total_attempts}</strong> | Fallidas: <strong>{errorKpi.failed_transactions}</strong>
              </p>
              <p style={{ margin: "6px 0", fontSize: "0.85rem", color: "#64748b" }}>
                Error usuario: {errorKpi.breakdown?.user_errors ?? 0} | Error sistema: {errorKpi.breakdown?.system_errors ?? 0}
              </p>
              <p style={{ margin: "6px 0 0", fontSize: "0.82rem", color: "#64748b" }}>
                Target: &le; {errorKpi.goals?.target_max_pct}% | Stretch: &le; {errorKpi.goals?.stretch_max_pct}% | Benchmark: {errorKpi.goals?.benchmark_pct}%
              </p>
            </>
          ) : (
            <p style={{ color: "#64748b" }}>Cargando KPI...</p>
          )}
        </div>

        <div style={cardStyle}>
          <h3 style={{ marginTop: 0 }}>KPI: Demora de Respuesta por Usuario</h3>
          {latencyKpi ? (
            <>
              <div style={{ fontSize: "2rem", fontWeight: 700, color: "#0f172a" }}>
                {latencyKpi.global_avg_response_time_ms} ms
              </div>
              <p style={{ margin: "6px 0", fontSize: "0.9rem", color: "#475569" }}>
                Sesiones: <strong>{latencyKpi.total_sessions}</strong> (Activas: {latencyKpi.active_sessions}) | Requests: <strong>{latencyKpi.total_requests}</strong>
              </p>
              {Array.isArray(latencyKpi.by_user) && latencyKpi.by_user.length > 0 && (
                <table style={{ width: "100%", borderCollapse: "collapse", marginTop: "8px", fontSize: "0.85rem" }}>
                  <thead>
                    <tr style={{ borderBottom: "1px solid #e2e8f0", textAlign: "left" }}>
                      <th style={{ padding: "4px 6px" }}>Usuario</th>
                      <th style={{ padding: "4px 6px" }}>Requests</th>
                      <th style={{ padding: "4px 6px" }}>Promedio</th>
                    </tr>
                  </thead>
                  <tbody>
                    {latencyKpi.by_user.map((u) => (
                      <tr key={u.user_id} style={{ borderBottom: "1px solid #f1f5f9" }}>
                        <td style={{ padding: "4px 6px" }}>{u.user_name}</td>
                        <td style={{ padding: "4px 6px" }}>{u.total_requests}</td>
                        <td style={{ padding: "4px 6px" }}>{u.avg_response_time_ms} ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </>
          ) : (
            <p style={{ color: "#64748b" }}>Cargando KPI...</p>
          )}
        </div>

        <div style={cardStyle}>
          <h3 style={{ marginTop: 0 }}>KPI: Promedio de Ingresos Diarios</h3>
          {visitsKpi ? (
            <>
              <div style={{ fontSize: "2rem", fontWeight: 700, color: goalBadgeColor(visitsKpi.goals?.status) }}>
                {visitsKpi.average_daily_visits} / día
              </div>
              <p style={{ margin: "6px 0", fontSize: "0.9rem", color: "#475569" }}>
                Hoy ({visitsKpi.today_date}): <strong>{visitsKpi.today_visits}</strong> | Total 30 días: <strong>{visitsKpi.total_visits_30d}</strong>
              </p>
              <p style={{ margin: "6px 0 0", fontSize: "0.82rem", color: "#64748b" }}>
                Target: &ge; {visitsKpi.goals?.target_min} | Stretch: &ge; {visitsKpi.goals?.stretch_min} | Benchmark: {visitsKpi.goals?.benchmark}
              </p>
            </>
          ) : (
            <p style={{ color: "#64748b" }}>Cargando KPI...</p>
          )}
        </div>

        <div style={cardStyle}>
          <h3 style={{ marginTop: 0 }}>KPI: Entregas en Buenas Condiciones</h3>
          {conditionKpi ? (
            <>
              <div style={{ fontSize: "2rem", fontWeight: 700, color: goalBadgeColor(conditionKpi.goals?.status) }}>
                {conditionKpi.good_condition_rate_pct}%
              </div>
              <p style={{ margin: "6px 0", fontSize: "0.9rem", color: "#475569" }}>
                Buenas condiciones: <strong>{conditionKpi.good_condition_deliveries}</strong> / {conditionKpi.total_deliveries} entregas
              </p>
              <p style={{ margin: "6px 0", fontSize: "0.85rem", color: "#64748b" }}>
                Dañadas: {conditionKpi.breakdown?.damaged_deliveries ?? 0} | Incorrectas: {conditionKpi.breakdown?.incorrect_deliveries ?? 0}
              </p>
              <p style={{ margin: "6px 0 0", fontSize: "0.82rem", color: "#64748b" }}>
                Target: &ge; {conditionKpi.goals?.target_min_pct}% | Stretch: &ge; {conditionKpi.goals?.stretch_min_pct}% | Benchmark: {conditionKpi.goals?.benchmark_pct}%
              </p>
            </>
          ) : (
            <p style={{ color: "#64748b" }}>Cargando KPI...</p>
          )}
        </div>

        <div style={cardStyle}>
          <h3 style={{ marginTop: 0 }}>KPI: Entregas a Tiempo (OTIF)</h3>
          {otifKpi ? (
            <>
              <div style={{ fontSize: "2rem", fontWeight: 700, color: goalBadgeColor(otifKpi.goals?.status) }}>
                {otifKpi.otif_rate_pct}%
              </div>
              <p style={{ margin: "6px 0", fontSize: "0.9rem", color: "#475569" }}>
                A tiempo: <strong>{otifKpi.on_time_deliveries}</strong> / {otifKpi.total_deliveries} entregas | Atrasadas: {otifKpi.late_deliveries}
              </p>
              <p style={{ margin: "6px 0 0", fontSize: "0.82rem", color: "#64748b" }}>
                Target: &ge; {otifKpi.goals?.target_min_pct}% | Stretch: &ge; {otifKpi.goals?.stretch_min_pct}% | Benchmark: {otifKpi.goals?.benchmark_pct}%
              </p>
            </>
          ) : (
            <p style={{ color: "#64748b" }}>Cargando KPI...</p>
          )}
        </div>

        <div style={cardStyle}>
          <h3 style={{ marginTop: 0 }}>KPI: Productos Agotados (Stock)</h3>
          {stockKpi ? (
            <>
              <div style={{ fontSize: "2rem", fontWeight: 700, color: goalBadgeColor(stockKpi.goals?.status) }}>
                {stockKpi.avg_out_of_stock_90d} / día
              </div>
              <p style={{ margin: "6px 0", fontSize: "0.9rem", color: "#475569" }}>
                Agotados actuales: <strong>{stockKpi.current_out_of_stock_products}</strong> / {stockKpi.total_products} | Eventos 90d: <strong>{stockKpi.out_of_stock_events_90d}</strong>
              </p>
              <p style={{ margin: "6px 0 0", fontSize: "0.82rem", color: "#64748b" }}>
                Target: &le; {stockKpi.goals?.target_max} | Stretch: &le; {stockKpi.goals?.stretch_max} | Benchmark: &le; {stockKpi.goals?.benchmark_max}
              </p>
            </>
          ) : (
            <p style={{ color: "#64748b" }}>Cargando KPI...</p>
          )}
        </div>

        <div style={cardStyle}>
          <h3 style={{ marginTop: 0 }}>KPI: Tasa de Retención</h3>
          {retentionKpi ? (
            <>
              <div style={{ fontSize: "2rem", fontWeight: 700, color: goalBadgeColor(retentionKpi.goals?.status) }}>
                {retentionKpi.retention_rate_pct}%
              </div>
              <p style={{ margin: "6px 0", fontSize: "0.9rem", color: "#475569" }}>
                Recurrentes: <strong>{retentionKpi.recurrent_customers}</strong> / {retentionKpi.total_customers} clientes
              </p>
              <p style={{ margin: "6px 0 0", fontSize: "0.82rem", color: "#64748b" }}>
                Target: &ge; {retentionKpi.goals?.target_min_pct}% | Stretch: &ge; {retentionKpi.goals?.stretch_min_pct}% | Benchmark: {retentionKpi.goals?.benchmark_range_pct}
              </p>
            </>
          ) : (
            <p style={{ color: "#64748b" }}>Cargando KPI...</p>
          )}
        </div>

        <div style={cardStyle}>
          <h3 style={{ marginTop: 0 }}>KPI: Beneficio Promedio por Venta (Bruto)</h3>
          {profitKpi ? (
            <>
              <div style={{ fontSize: "2rem", fontWeight: 700, color: goalBadgeColor(profitKpi.goals?.status) }}>
                {profitKpi.gross_profit_margin_pct}%
              </div>
              <p style={{ margin: "6px 0", fontSize: "0.9rem", color: "#475569" }}>
                Ingresos: <strong>${profitKpi.total_revenue}</strong> | Costo + IVA (19%): <strong>${profitKpi.total_cost_with_iva}</strong>
              </p>
              <p style={{ margin: "6px 0", fontSize: "0.85rem", color: "#64748b" }}>
                Beneficio bruto: <strong>${profitKpi.gross_profit}</strong> ({profitKpi.total_items_sold} ítems)
              </p>
              <p style={{ margin: "6px 0 0", fontSize: "0.82rem", color: "#64748b" }}>
                Target: &ge; {profitKpi.goals?.target_min_pct}% | Stretch: &ge; {profitKpi.goals?.stretch_min_pct}% | Benchmark: {profitKpi.goals?.benchmark_pct}%
              </p>
            </>
          ) : (
            <p style={{ color: "#64748b" }}>Cargando KPI...</p>
          )}
        </div>
      </div>
    </div>
  );
}

const userFilters = [
  <SearchInput key="q" source="q" alwaysOn placeholder="Buscar usuario o rol..." />,
  <SelectInput
    key="role"
    source="role"
    label="Rol"
    choices={[
      { id: "administrador", name: "Administrador" },
      { id: "repartidor", name: "Repartidor" },
      { id: "cliente", name: "Cliente" },
    ]}
  />,
];

const UserList = () => (
  <List filters={userFilters}>
    <Datagrid rowClick="edit">
      <NumberField source="user_id" />
      <TextField source="name" />
      <TextField source="role" />
      <NumberField source="purchases" />
      <NumberField source="distance" />
    </Datagrid>
  </List>
);

const UserCreate = () => (
  <Create>
    <SimpleForm>
      <TextInput source="name" required />
      <TextInput source="password" type="password" required />
      <SelectInput
        source="role"
        choices={[
          { id: "administrador", name: "Administrador" },
          { id: "repartidor", name: "Repartidor" },
          { id: "cliente", name: "Cliente" },
        ]}
        defaultValue="cliente"
        required
      />
      <NumberInput source="purchases" defaultValue={0} />
      <NumberInput source="distance" />
    </SimpleForm>
  </Create>
);

const UserEdit = () => (
  <Edit>
    <SimpleForm>
      <TextInput source="name" required />
      <TextInput source="password" type="password" required />
      <SelectInput
        source="role"
        choices={[
          { id: "administrador", name: "Administrador" },
          { id: "repartidor", name: "Repartidor" },
          { id: "cliente", name: "Cliente" },
        ]}
        required
      />
      <NumberInput source="purchases" />
      <NumberInput source="distance" />
    </SimpleForm>
  </Edit>
);

const productFilters = [
  <SearchInput key="q" source="q" alwaysOn placeholder="Buscar producto o info..." />,
  <ReferenceInput key="category" source="category" reference="categories" label="Categoría">
    <SelectInput optionText="name" label="Categoría" />
  </ReferenceInput>,
  <NumberInput key="price" source="price" label="Precio exacto" />,
  <NumberInput key="stock" source="stock" label="Stock exacto" />,
];

const ProductList = () => (
  <List filters={productFilters}>
    <Datagrid>
      <NumberField source="product_id" />
      <TextField source="name" />
      <NumberField source="price" />
      <NumberField source="cost" />
      <NumberField source="stock" />
      <NumberField source="guarantee" />
    </Datagrid>
  </List>
);

const categoryFilters = [
  <SearchInput key="q" source="q" alwaysOn placeholder="Buscar categoría..." />,
];

const CategoryList = () => (
  <List filters={categoryFilters}>
    <Datagrid>
      <NumberField source="category_id" />
      <TextField source="name" />
    </Datagrid>
  </List>
);

const supplierFilters = [
  <SearchInput key="q" source="q" alwaysOn placeholder="Buscar proveedor..." />,
  <TextInput key="name" source="name" label="Nombre exacto" />,
];

const SupplierList = () => (
  <List filters={supplierFilters}>
    <Datagrid rowClick="edit">
      <NumberField source="supplier_id" />
      <TextField source="name" />
    </Datagrid>
  </List>
);

const SupplierCreate = () => (
  <Create>
    <SimpleForm>
      <TextInput source="name" label="Nombre" required />
    </SimpleForm>
  </Create>
);

const SupplierEdit = () => (
  <Edit>
    <SimpleForm>
      <TextInput source="name" label="Nombre" required />
    </SimpleForm>
  </Edit>
);

const deliveryFilters = [
  <SearchInput key="q" source="q" alwaysOn placeholder="Buscar estado o método de pago..." />,
  <TextInput key="state" source="state" label="Estado" />,
  <NumberInput key="customer" source="customer" label="Cliente ID" />,
  <NumberInput key="driver" source="driver" label="Repartidor ID" />,
];

const DeliveryList = () => (
  <List filters={deliveryFilters}>
    <Datagrid>
      <NumberField source="delivery_id" />
      <NumberField source="customer" />
      <NumberField source="driver" />
      <TextField source="state" />
      <TextField source="pay_method" />
      <TextField source="datetime" />
    </Datagrid>
  </List>
);

const deliveryErrorFilters = [
  <BooleanInput key="damaged" source="damaged" label="Dañado" />,
  <BooleanInput key="incorrect" source="incorrect" label="Incorrecto" />,
  <NumberInput key="delivery" source="delivery" label="Entrega ID" />,
];

const DeliveryErrorList = () => (
  <List filters={deliveryErrorFilters}>
    <Datagrid>
      <NumberField source="id" />
      <NumberField source="delivery" />
      <NumberField source="product" />
      <BooleanField source="damaged" />
      <BooleanField source="incorrect" />
    </Datagrid>
  </List>
);

const DeliveryErrorCreate = () => (
  <Create>
    <SimpleForm>
      <NumberInput source="delivery" required />
      <NumberInput source="product" required />
      <BooleanInput source="damaged" defaultValue={false} />
      <BooleanInput source="incorrect" defaultValue={false} />
    </SimpleForm>
  </Create>
);

const failedPurchaseFilters = [
  <SearchInput key="q" source="q" alwaysOn placeholder="Buscar motivo o usuario..." />,
  <SelectInput
    key="error_source"
    source="error_source"
    label="Origen del error"
    choices={[
      { id: "usuario", name: "Error de Usuario" },
      { id: "sistema", name: "Error de Sistema" },
    ]}
  />,
  <ReferenceInput key="user" source="user" reference="users" label="Usuario">
    <SelectInput optionText="name" label="Usuario" />
  </ReferenceInput>,
];

const FailedPurchaseList = () => (
  <List filters={failedPurchaseFilters}>
    <Datagrid rowClick="edit">
      <NumberField source="id" />
      <TextField source="user_name" label="Usuario" />
      <TextField source="error_source" label="Origen" />
      <TextField source="reason" label="Motivo" />
      <NumberField source="amount" label="Monto" />
      <NumberField source="delivery" label="Entrega ID" />
      <TextField source="created_at" label="Fecha" />
    </Datagrid>
  </List>
);

const FailedPurchaseCreate = () => (
  <Create>
    <SimpleForm>
      <ReferenceInput source="user" reference="users" label="Usuario">
        <SelectInput optionText="name" label="Usuario" />
      </ReferenceInput>
      <NumberInput source="delivery" label="Entrega ID (opcional)" />
      <SelectInput
        source="error_source"
        label="Origen del error"
        choices={[
          { id: "usuario", name: "Error de Usuario" },
          { id: "sistema", name: "Error de Sistema" },
        ]}
        defaultValue="sistema"
        required
      />
      <TextInput source="reason" label="Motivo del rechazo" required />
      <NumberInput source="amount" label="Monto" defaultValue={0} />
    </SimpleForm>
  </Create>
);

const FailedPurchaseEdit = () => (
  <Edit>
    <SimpleForm>
      <ReferenceInput source="user" reference="users" label="Usuario">
        <SelectInput optionText="name" label="Usuario" />
      </ReferenceInput>
      <NumberInput source="delivery" label="Entrega ID (opcional)" />
      <SelectInput
        source="error_source"
        label="Origen del error"
        choices={[
          { id: "usuario", name: "Error de Usuario" },
          { id: "sistema", name: "Error de Sistema" },
        ]}
        required
      />
      <TextInput source="reason" label="Motivo del rechazo" required />
      <NumberInput source="amount" label="Monto" />
    </SimpleForm>
  </Edit>
);

const purchaseFilters = [
  <SearchInput key="q" source="q" alwaysOn placeholder="Buscar por usuario o producto..." />,
  <ReferenceInput key="delivery__customer" source="delivery__customer" reference="users" label="Usuario">
    <SelectInput optionText="name" label="Usuario" />
  </ReferenceInput>,
  <NumberInput key="delivery" source="delivery" label="Entrega ID" />,
  <NumberInput key="product" source="product" label="Producto ID" />,
];

const PurchaseList = () => (
  <List filters={purchaseFilters}>
    <Datagrid>
      <NumberField source="id" />
      <TextField source="customer_name" label="Usuario" />
      <TextField source="product_name" label="Producto" />
      <NumberField source="amount" label="Cantidad" />
      <NumberField source="delivery" label="Entrega ID" />
      <TextField source="delivery_state" label="Estado" />
      <TextField source="delivery_datetime" label="Fecha" />
    </Datagrid>
  </List>
);

const sesionFilters = [
  <SearchInput key="q" source="q" alwaysOn placeholder="Buscar por usuario..." />,
  <BooleanInput key="is_active" source="is_active" label="Activa" />,
  <NumberInput key="user" source="user" label="Usuario ID" />,
];

const SesionList = () => (
  <List filters={sesionFilters}>
    <Datagrid>
      <NumberField source="sesion_id" />
      <TextField source="user_name" />
      <BooleanField source="is_active" />
      <NumberField source="request_count" />
      <NumberField source="avg_response_time_ms" />
      <NumberField source="total_response_time_ms" />
    </Datagrid>
  </List>
);

export default function App() {
  return (
    <Admin
      title="Sísifo Admin"
      authProvider={authProvider}
      dataProvider={dataProvider}
      dashboard={Dashboard}
    >
      {(permissions) => (
        <>
          {permissions === "administrador" && (
            <>
              <Resource
                name="users"
                list={UserList}
                create={UserCreate}
                edit={UserEdit}
                options={{ label: "Usuarios" }}
              />
              <Resource
                name="products"
                list={ProductList}
                options={{ label: "Productos" }}
              />
              <Resource
                name="categories"
                list={CategoryList}
                options={{ label: "Categorías" }}
              />
              <Resource
                name="suppliers"
                list={SupplierList}
                create={SupplierCreate}
                edit={SupplierEdit}
                options={{ label: "Proveedores" }}
              />
              <Resource
                name="deliveries"
                list={DeliveryList}
                options={{ label: "Entregas" }}
              />
              <Resource
                name="purchases"
                list={PurchaseList}
                options={{ label: "Compras por Usuario" }}
              />
              <Resource
                name="delivery-errors"
                list={DeliveryErrorList}
                create={DeliveryErrorCreate}
                options={{ label: "Errores de Entrega" }}
              />
              <Resource
                name="failed-purchases"
                list={FailedPurchaseList}
                create={FailedPurchaseCreate}
                edit={FailedPurchaseEdit}
                options={{ label: "Compras Fallidas" }}
              />
              <Resource
                name="sesiones"
                list={SesionList}
                options={{ label: "Sesiones KPI" }}
              />
            </>
          )}

          {permissions === "repartidor" && (
            <>
              <Resource
                name="deliveries"
                list={DeliveryList}
                options={{ label: "Mis Entregas" }}
              />
              <Resource
                name="delivery-errors"
                list={DeliveryErrorList}
                create={DeliveryErrorCreate}
                options={{ label: "Reportar Error" }}
              />
            </>
          )}

          {permissions === "cliente" && (
            <>
              <Resource
                name="products"
                list={ProductList}
                options={{ label: "Productos" }}
              />
              <Resource
                name="categories"
                list={CategoryList}
                options={{ label: "Categorías" }}
              />
              <Resource
                name="suppliers"
                list={SupplierList}
                options={{ label: "Proveedores" }}
              />
              <Resource
                name="deliveries"
                list={DeliveryList}
                options={{ label: "Mis Pedidos" }}
              />
              <Resource
                name="purchases"
                list={PurchaseList}
                options={{ label: "Mis Compras" }}
              />
            </>
          )}
        </>
      )}
    </Admin>
  );
}
