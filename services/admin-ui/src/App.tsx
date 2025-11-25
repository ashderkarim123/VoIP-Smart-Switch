import { FormEvent, useCallback, useEffect, useState } from "react";
import CarrierTable, { Carrier } from "./components/CarrierTable";
import MetricsPanel, { CarrierMetric } from "./components/MetricsPanel";

const API_BASE = import.meta.env.VITE_ADMIN_API_URL ?? "http://localhost:8081";

function App() {
  const [token, setToken] = useState<string | null>(null);
  const [role, setRole] = useState<string | null>(null);
  const [carriers, setCarriers] = useState<Carrier[]>([]);
  const [metrics, setMetrics] = useState<CarrierMetric[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({ username: "admin", password: "ChangeMe!" });

  const authenticatedFetch = useCallback(
    async (url: string, options: RequestInit = {}) => {
      if (!token) throw new Error("Not authenticated");
      const response = await fetch(url, {
        ...options,
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
          ...(options.headers ?? {})
        }
      });
      if (!response.ok) {
        const detail = await response.text();
        throw new Error(detail || "Request failed");
      }
      return response.json();
    },
    [token]
  );

  const loadData = useCallback(async () => {
    if (!token) return;
    try {
      const [carrierData, metricData] = await Promise.all([
        authenticatedFetch(`${API_BASE}/carriers`),
        authenticatedFetch(`${API_BASE}/metrics/carriers`)
      ]);
      setCarriers(carrierData);
      setMetrics(metricData);
      setMessage(null);
    } catch (err) {
      setMessage((err as Error).message);
    }
  }, [token, authenticatedFetch]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setMessage(null);
    try {
      const body = new URLSearchParams();
      body.append("username", form.username);
      body.append("password", form.password);
      const res = await fetch(`${API_BASE}/auth/token`, {
        method: "POST",
        body
      });
      if (!res.ok) {
        throw new Error("Login failed");
      }
      const data = await res.json();
      setToken(data.access_token);
      setRole(data.role);
      setMessage("Login successful");
    } catch (err) {
      setMessage((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const enableCarrier = async (id: number) => {
    await authenticatedFetch(`${API_BASE}/carriers/${id}/enable`, { method: "POST" });
    await loadData();
  };

  const disableCarrier = async (id: number) => {
    await authenticatedFetch(`${API_BASE}/carriers/${id}/disable`, { method: "POST" });
    await loadData();
  };

  return (
    <div className="min-h-screen p-6 space-y-6">
      <header className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">Intelligent Routing Admin</h1>
          <p className="text-slate-400 text-sm">Manage carriers, overrides, and observe live metrics.</p>
        </div>
        {token ? (
          <div className="text-sm text-slate-300">
            Authenticated as <span className="font-semibold">{form.username}</span> ({role})
          </div>
        ) : null}
      </header>

      {!token ? (
        <div className="card max-w-xl">
          <h2 className="text-xl font-semibold mb-4">Admin Login</h2>
          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="text-sm text-slate-400">Username</label>
              <input
                className="w-full mt-1 rounded-md bg-slate-800 border border-slate-700 p-2"
                value={form.username}
                onChange={(e) => setForm({ ...form, username: e.target.value })}
              />
            </div>
            <div>
              <label className="text-sm text-slate-400">Password</label>
              <input
                type="password"
                className="w-full mt-1 rounded-md bg-slate-800 border border-slate-700 p-2"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
            </div>
            <button disabled={loading} className="bg-primary hover:bg-primary-dark w-full py-2">
              {loading ? "Signing in..." : "Sign in"}
            </button>
            {message && <p className="text-sm text-rose-400">{message}</p>}
          </form>
        </div>
      ) : (
        <div className="space-y-6">
          {message && <div className="text-emerald-400">{message}</div>}
          <div className="card">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-xl font-semibold">Carrier Inventory</h2>
              <button className="bg-slate-800 border border-slate-700" onClick={loadData}>
                Refresh
              </button>
            </div>
            <CarrierTable carriers={carriers} onEnable={enableCarrier} onDisable={disableCarrier} />
          </div>
          <div>
            <h2 className="text-xl font-semibold mb-4">Live Quality Metrics</h2>
            <MetricsPanel metrics={metrics.slice(0, 4)} />
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
