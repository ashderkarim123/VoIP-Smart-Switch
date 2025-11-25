import { useEffect, useState } from "react";
import { Carrier, fetchCarriers, overrideScore, toggleCarrier } from "./api";

function App() {
  const [carriers, setCarriers] = useState<Carrier[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    try {
      setLoading(true);
      setCarriers(await fetchCarriers());
      setError(null);
    } catch (err) {
      setError("Failed to load carriers");
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 15000);
    return () => clearInterval(interval);
  }, []);

  const handleToggle = async (carrier: Carrier) => {
    await toggleCarrier(carrier.carrier_id, !carrier.enabled);
    await loadData();
  };

  const handleOverride = async (carrier: Carrier) => {
    const input = prompt(`Force dispatcher flags for ${carrier.name}`, carrier.score.toString());
    if (!input) return;
    const value = Number(input);
    if (Number.isNaN(value)) {
      alert("Invalid score");
      return;
    }
    await overrideScore(carrier.carrier_id, value);
    await loadData();
  };

  return (
    <div className="p-6">
      <header className="mb-6">
        <h1 className="text-3xl font-semibold text-slate-800">Carrier Control Plane</h1>
        <p className="text-slate-500">Enable/disable carriers, adjust priorities, and watch live metrics.</p>
      </header>
      {loading && <p>Loading…</p>}
      {error && <p className="text-red-500">{error}</p>}
      <div className="overflow-auto rounded bg-white shadow">
        <table className="min-w-full divide-y divide-slate-200">
          <thead className="bg-slate-50">
            <tr>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Carrier</th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Score</th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">ASR</th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">ACD (s)</th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Fail Rate</th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Enabled</th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {carriers.map((carrier) => (
              <tr key={carrier.carrier_id}>
                <td className="px-4 py-2">
                  <div className="font-medium text-slate-800">{carrier.name}</div>
                  <div className="text-xs text-slate-500">Priority {carrier.priority}</div>
                </td>
                <td className="px-4 py-2 font-semibold text-emerald-600">{carrier.score.toFixed(1)}</td>
                <td className="px-4 py-2">{(carrier.asr * 100).toFixed(1)}%</td>
                <td className="px-4 py-2">{carrier.acd.toFixed(1)}</td>
                <td className="px-4 py-2">{(carrier.fail_rate * 100).toFixed(1)}%</td>
                <td className="px-4 py-2">
                  <span
                    className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold ${
                      carrier.enabled ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"
                    }`}
                  >
                    {carrier.enabled ? "Enabled" : "Disabled"}
                  </span>
                </td>
                <td className="px-4 py-2 space-x-2">
                  <button
                    className="rounded bg-slate-800 px-3 py-1 text-xs font-semibold text-white hover:bg-slate-700"
                    onClick={() => handleToggle(carrier)}
                  >
                    {carrier.enabled ? "Disable" : "Enable"}
                  </button>
                  <button
                    className="rounded border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                    onClick={() => handleOverride(carrier)}
                  >
                    Override
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default App;
