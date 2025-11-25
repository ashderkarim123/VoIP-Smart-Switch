import type { FC } from "react";

export type CarrierMetric = {
  id: number;
  name: string;
  asr: number;
  acd: number;
  fail_rate: number;
  score: number;
  updated_at?: string;
};

interface Props {
  metrics: CarrierMetric[];
}

const MetricsPanel: FC<Props> = ({ metrics }) => {
  return (
    <div className="grid gap-4 grid-cols-1 md:grid-cols-2">
      {metrics.map((metric) => (
        <div key={metric.id} className="card">
          <div className="flex justify-between items-center">
            <h3 className="text-lg font-semibold">{metric.name}</h3>
            <span className="text-sm text-slate-400">Score: {metric.score?.toFixed(2) ?? "n/a"}</span>
          </div>
          <dl className="mt-4 grid grid-cols-2 gap-4 text-sm">
            <div>
              <dt className="text-slate-400">ASR</dt>
              <dd className="text-slate-100">{metric.asr ? (metric.asr * 100).toFixed(1) : "0.0"}%</dd>
            </div>
            <div>
              <dt className="text-slate-400">ACD</dt>
              <dd className="text-slate-100">{metric.acd?.toFixed(1) ?? "0.0"} s</dd>
            </div>
            <div>
              <dt className="text-slate-400">Fail Rate</dt>
              <dd className="text-slate-100">{metric.fail_rate ? (metric.fail_rate * 100).toFixed(1) : "0.0"}%</dd>
            </div>
            <div>
              <dt className="text-slate-400">Last Update</dt>
              <dd className="text-slate-100">{metric.updated_at ?? "-"}</dd>
            </div>
          </dl>
        </div>
      ))}
    </div>
  );
};

export default MetricsPanel;
