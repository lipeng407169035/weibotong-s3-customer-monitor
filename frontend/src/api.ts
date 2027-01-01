import type {
  AdminSettingsResponse,
  DashboardOverview,
  ProjectDetailResponse,
  ProjectSummary,
  ResellerItem,
  TenderItem,
  UserInfo,
} from './types';

const TOKEN_KEY = 'wbt_s3_token';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const resp = await fetch(path, { ...init, headers });
  if (resp.status === 401) {
    setStoredToken(null);
    throw new Error('AUTH_EXPIRED');
  }
  if (!resp.ok) {
    const errBody = await resp.json().catch(() => ({}));
    throw new Error(errBody.detail || `请求失败 (${resp.status})`);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  login: (username: string, password: string) =>
    apiFetch<{ access_token: string; user: UserInfo }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  me: () => apiFetch<UserInfo>('/api/auth/me'),
  overview: () => apiFetch<DashboardOverview>('/api/dashboard/overview'),
  projects: (params: Record<string, string>) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => Boolean(v))
    ).toString();
    return apiFetch<{ items: ProjectSummary[]; total: number }>(
      `/api/projects${qs ? `?${qs}` : ''}`
    );
  },
  projectDetail: (id: number) => apiFetch<ProjectDetailResponse>(`/api/projects/${id}`),
  submitFeedback: (projectId: number, status: string, note: string) =>
    apiFetch<{ ok: boolean }>(`/api/projects/${projectId}/feedback`, {
      method: 'POST',
      body: JSON.stringify({ status, note }),
    }),
  addAlias: (customerId: number, alias: string) =>
    apiFetch<{ ok: boolean; aliases: string[] }>(`/api/customers/${customerId}/aliases`, {
      method: 'POST',
      body: JSON.stringify({ alias }),
    }),
  tenders: (params: Record<string, string>) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => Boolean(v))
    ).toString();
    return apiFetch<{ items: TenderItem[]; total: number }>(
      `/api/tenders${qs ? `?${qs}` : ''}`
    );
  },
  reviewTenderLink: (linkId: number, reviewStatus: 'confirmed' | 'false_positive' | 'pending') =>
    apiFetch<{ ok: boolean }>(`/api/tender-links/${linkId}/review`, {
      method: 'PATCH',
      body: JSON.stringify({ review_status: reviewStatus }),
    }),
  resellers: (riskLevel?: string) =>
    apiFetch<{ items: ResellerItem[]; total: number }>(
      `/api/resellers${riskLevel ? `?risk_level=${riskLevel}` : ''}`
    ),
  adminSettings: () => apiFetch<AdminSettingsResponse>('/api/admin/settings'),
  updateSetting: (key: string, valueJson: Record<string, unknown>) =>
    apiFetch<{ ok: boolean }>(`/api/admin/settings/${key}`, {
      method: 'PUT',
      body: JSON.stringify({ value_json: valueJson }),
    }),
  triggerSync: () => apiFetch<{ ok: boolean; stats: Record<string, unknown> }>('/api/admin/sync', { method: 'POST' }),
  testHeartbeat: () =>
    apiFetch<{ ok: boolean; delivery_status: string }>('/api/admin/test-heartbeat', { method: 'POST' }),
};
