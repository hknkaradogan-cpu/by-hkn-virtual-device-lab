export type DeviceStatus = "stopped" | "starting" | "booting" | "running" | "stopping" | "error";

export interface Device {
  id: number;
  name: string;
  android_version: string;
  width: number;
  height: number;
  dpi: number;
  ram_mb: number;
  cpus: number;
  group_id: number | null;
  customer_id: number | null;
  status: DeviceStatus;
  status_message: string;
  simulated: boolean;
  adb_connected: boolean;
  last_boot_seconds: number | null;
}

export interface Group { id: number; name: string; color: string }

export interface Stats {
  devices: { total: number; running: number; transition: number; stopped: number; error: number };
  host: {
    cpu_count: number; cpu_percent: number; load_avg_1m: number; ram_total_mb: number; ram_available_mb: number;
    ram_used_percent: number; disk_total_gb: number; disk_free_gb: number; disk_used_percent: number;
  };
  committed: { ram_mb: number; cpus: number };
  capacity_estimate_default: number;
  server: { runtime: string; simulated: boolean; compatible: boolean; status: string; reason: string };
}

export interface Customer { id: number; name: string; contact_name: string; email: string; phone: string; notes: string; project_count: number }
export interface Project { id: number; customer_id: number; customer_name: string; name: string; description: string; status: string; due_date: string }
export interface Task { id: number; title: string; status: string }
export interface Bug { id: number; project_id: number; test_run_id: number | null; title: string; description: string; severity: string; status: string; source: string; created_at: string }
export interface Apk {
  id: number; customer_id: number; project_id: number | null; original_name: string; sha256: string; size_bytes: number;
  package_name: string; version_name: string; min_sdk: string; permissions: string[]; risk_notes: string[]; uploaded_at: string;
}
export interface Scenario { id: number; project_id: number; name: string; description: string; steps: Step[] }
export interface Step { type: string; [k: string]: unknown }
export interface StepResult { index: number; type: string; label: string; ok: boolean; detail: string; seconds: number }
export interface TestRun {
  id: number; project_id: number; apk_id: number | null; device_id: number | null; scenario_id: number | null;
  device: { name?: string; android_version?: string; width?: number; height?: number };
  status: string; simulated: boolean; crash_detected: boolean; summary: string; started_at: string | null; finished_at: string | null;
  step_results?: StepResult[]; artifacts?: { kind: string; step: number; name: string }[]; has_logcat?: boolean;
}
export interface HostCheck {
  compatible: boolean; simulated: boolean; runtime: string; kernel: string; arch: string; is_wsl: boolean; summary: string;
  checks: { key: string; title: string; status: "ok" | "warn" | "fail"; detail: string; fix: string }[];
}
export interface CapacityTest {
  id: number; status: string; simulated: boolean; params: Record<string, unknown>;
  samples: { n: number; status: string; boot_seconds: number | null; ram_available_mb: number; cpu_percent: number }[];
  result: { stable_concurrent?: number | null; stop_reason?: string; avg_boot_seconds?: number | null; error?: string };
  started_at: string; finished_at: string | null;
}
export interface AuditRow { id: number; at: string; username: string; action: string; target: string; detail: string; ip: string }

export const STATUS_TR: Record<string, string> = {
  stopped: "KAPALI", starting: "BAŞLATILIYOR", booting: "ÖNYÜKLENİYOR", running: "ÇALIŞIYOR", stopping: "DURDURULUYOR", error: "HATA",
  passed: "BAŞARILI", failed: "BAŞARISIZ", queued: "SIRADA",
};
export const SEV_TR: Record<string, string> = { kritik: "Kritik", yuksek: "Yüksek", orta: "Orta", dusuk: "Düşük" };
export const PROJ_TR: Record<string, string> = { acik: "Açık", devam: "Devam ediyor", beklemede: "Beklemede", tamamlandi: "Tamamlandı" };
