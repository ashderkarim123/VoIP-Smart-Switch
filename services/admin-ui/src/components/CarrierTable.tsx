import type { FC } from "react";

export type Carrier = {
  id: number;
  name: string;
  sip_uri: string;
  priority: number;
  enabled: number;
  region?: string;
  cost_per_min?: number;
  notes?: string;
};

interface Props {
  carriers: Carrier[];
  onEnable: (id: number) => void;
  onDisable: (id: number) => void;
}

const CarrierTable: FC<Props> = ({ carriers, onEnable, onDisable }) => {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full text-left text-sm">
        <thead className="text-slate-400">
          <tr>
            <th className="p-2">Name</th>
            <th className="p-2">Priority</th>
            <th className="p-2">SIP URI</th>
            <th className="p-2">Region</th>
            <th className="p-2">Status</th>
            <th className="p-2">Actions</th>
          </tr>
        </thead>
        <tbody>
          {carriers.map((carrier) => (
            <tr key={carrier.id} className="border-t border-slate-800">
              <td className="p-2 font-semibold">{carrier.name}</td>
              <td className="p-2">{carrier.priority}</td>
              <td className="p-2 text-xs">{carrier.sip_uri}</td>
              <td className="p-2">{carrier.region ?? "global"}</td>
              <td className="p-2">
                <span className={carrier.enabled ? "text-green-400" : "text-rose-400"}>
                  {carrier.enabled ? "Enabled" : "Disabled"}
                </span>
              </td>
              <td className="p-2 space-x-2">
                <button
                  className="bg-primary hover:bg-primary-dark"
                  disabled={!!carrier.enabled}
                  onClick={() => onEnable(carrier.id)}
                >
                  Enable
                </button>
                <button
                  className="bg-rose-500 hover:bg-rose-600"
                  disabled={!carrier.enabled}
                  onClick={() => onDisable(carrier.id)}
                >
                  Disable
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

export default CarrierTable;
