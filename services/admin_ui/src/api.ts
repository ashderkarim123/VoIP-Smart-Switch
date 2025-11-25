import axios from "axios";

const defaultApi =
  import.meta.env.VITE_API_URL ||
  (typeof window !== "undefined" ? window.location.origin.replace(":3000", ":8080") : "http://localhost:8080");

const apiClient = axios.create({
  baseURL: defaultApi,
  headers: {
    "X-Admin-Token": "changeme",
  },
});

export type Carrier = {
  carrier_id: number;
  name: string;
  enabled: boolean;
  priority: number;
  score: number;
  asr: number;
  acd: number;
  fail_rate: number;
  calls_total: number;
};

export async function fetchCarriers(): Promise<Carrier[]> {
  const res = await apiClient.get<Carrier[]>("/metrics/carriers");
  return res.data;
}

export async function toggleCarrier(carrierId: number, enable: boolean) {
  const path = enable ? "/admin/force_enable" : "/admin/force_disable";
  await apiClient.post(path, { carrier_id: carrierId });
}

export async function overrideScore(carrierId: number, score: number) {
  await apiClient.post("/overrides/route", { carrier_id: carrierId, force_score: score });
}
