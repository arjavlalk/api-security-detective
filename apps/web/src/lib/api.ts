export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface Assessment {
  id: string;
  name: string;
  description: string | null;
  target_base_url: string | null;
  authorized_hosts: string[];
  status: string;
  owner_id: string;
  organization_id: string | null;
  retention_days: number;
  created_at: string;
  updated_at: string;
}

export interface EndpointItem {
  id: string;
  assessment_id: string;
  path: string;
  method: string;
  operation_id: string | null;
  summary: string | null;
  created_at: string;
}

export interface EvidenceItem {
  id: string;
  kind: string;
  summary: string;
  location: string | null;
  redacted_excerpt: string | null;
}

export interface FindingItem {
  id: string;
  assessment_id: string;
  rule_id: string;
  title: string;
  description: string;
  severity: "critical" | "high" | "medium" | "low" | "info";
  confidence: "high" | "medium" | "low";
  status: string;
  verification_state: string;
  affected_method: string | null;
  affected_path: string | null;
  recommendation: string;
  created_at: string;
  evidence_items: EvidenceItem[];
}

export interface ReportItem {
  id: string;
  assessment_id: string;
  report_format: "json" | "html";
  content: string;
  created_at: string;
}

export function getDefaultApiBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1").replace(/\/$/, "");
}

export function getApiBaseUrl(): string {
  const defaultUrl = getDefaultApiBaseUrl();
  if (typeof window !== "undefined") {
    const saved = window.localStorage.getItem("asd_api_url");
    if (saved) {
      const isRemoteOrigin =
        window.location.hostname !== "localhost" && window.location.hostname !== "127.0.0.1";
      const isLocalhostSaved = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/i.test(saved);
      if (isRemoteOrigin && isLocalhostSaved && !/^https?:\/\/(localhost|127\.0\.0\.1)/i.test(defaultUrl)) {
        window.localStorage.removeItem("asd_api_url");
        return defaultUrl;
      }
      return saved.replace(/\/$/, "");
    }
  }
  return defaultUrl;
}

function getAuthHeader(): Record<string, string> {
  if (typeof window === "undefined") return {};
  const token =
    window.localStorage.getItem("asd_session_token") ??
    window.sessionStorage.getItem("asd_session_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export function setSessionToken(token: string | null, expiresAt?: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem("asd_session_token", token);
    if (expiresAt) {
      window.localStorage.setItem("asd_session_expires_at", expiresAt);
    }
  } else {
    window.localStorage.removeItem("asd_session_token");
    window.localStorage.removeItem("asd_session_expires_at");
    window.sessionStorage.removeItem("asd_session_token");
  }
}

export function hasSessionToken(): boolean {
  if (typeof window === "undefined") return false;
  const token =
    window.localStorage.getItem("asd_session_token") ??
    window.sessionStorage.getItem("asd_session_token");
  if (!token) return false;
  const expiresAt = window.localStorage.getItem("asd_session_expires_at");
  if (expiresAt && Date.parse(expiresAt) <= Date.now()) {
    setSessionToken(null);
    return false;
  }
  return true;
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15_000);
  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeader(),
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new Error("Request timed out. Please try again.");
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    if (res.status === 401 && path !== "/auth/token") {
      setSessionToken(null);
      throw new Error("Session expired or not signed in. Go to Account to sign in.");
    }
    const raw = await res.text().catch(() => res.statusText);
    try {
      const parsed = JSON.parse(raw) as { detail?: unknown };
      if (typeof parsed.detail === "string") {
        throw new Error(parsed.detail);
      }
    } catch (e) {
      if (e instanceof Error && e.message !== raw && !e.message.startsWith("Unexpected")) {
        throw e;
      }
    }
    throw new Error(raw || `Request failed with status ${res.status}`);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export const api = {
  register: (email: string, password: string) =>
    apiFetch<{ access_token: string; token_type: string; user_id: string; expires_at?: string | null }>(
      "/auth/register",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      }
    ),
  login: (email: string, password: string) =>
    apiFetch<{ access_token: string; token_type: string; user_id: string; expires_at?: string | null }>(
      "/auth/token",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      }
    ),
  googleLogin: (id_token: string) =>
    apiFetch<{ access_token: string; token_type: string; user_id: string; expires_at?: string | null }>(
      "/auth/google",
      {
        method: "POST",
        body: JSON.stringify({ id_token }),
      }
    ),
  listAssessments: () => apiFetch<PaginatedResponse<Assessment>>("/assessments?limit=50"),
  getAssessment: (id: string) => apiFetch<Assessment>(`/assessments/${id}`),
  createAssessment: (body: {
    name: string;
    description?: string;
    target_base_url?: string;
    authorized_hosts?: string[];
  }) =>
    apiFetch<Assessment>("/assessments", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  uploadSpec: (assessmentId: string, content: string) =>
    apiFetch(`/assessments/${assessmentId}/spec`, {
      method: "POST",
      body: JSON.stringify({ content }),
    }),
  analyzeAssessment: (assessmentId: string) =>
    apiFetch(`/assessments/${assessmentId}/analyze`, { method: "POST" }),
  listEndpoints: (assessmentId: string) =>
    apiFetch<PaginatedResponse<EndpointItem>>(`/assessments/${assessmentId}/endpoints?limit=200`),
  listFindings: (assessmentId: string) =>
    apiFetch<PaginatedResponse<FindingItem>>(`/assessments/${assessmentId}/findings?limit=200`),
  getFinding: (findingId: string) => apiFetch<FindingItem>(`/findings/${findingId}`),
  listReports: (assessmentId: string) =>
    apiFetch<PaginatedResponse<ReportItem>>(`/assessments/${assessmentId}/reports?limit=50`),
  createReport: (assessmentId: string, report_format: "json" | "html") =>
    apiFetch<ReportItem>(`/assessments/${assessmentId}/reports`, {
      method: "POST",
      body: JSON.stringify({ report_format }),
    }),
};
