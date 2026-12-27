import type {
  BrandSettings,
  AvailableChatShipment,
  Conversation,
  CustomerChatState,
  LoginResponse,
  MessageItem,
  Metrics,
  ShipmentDetail,
  ShipmentListResponse,
  User,
} from './types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '';
const TOKEN_KEY = 'dlv_ndr_token';
const USER_KEY = 'dlv_ndr_user';

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): User | null {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

export function setAuth(token: string, user: User): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuth(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function request<T>(path: string, options: RequestInit = {}, auth = true): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (auth) {
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (resp.status === 401 && auth) {
    clearAuth();
    window.dispatchEvent(new Event('dlv-auth-expired'));
  }
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const err = await resp.json();
      if (Array.isArray(err?.detail)) msg = err.detail.map((d: { msg: string }) => d.msg).join('; ');
      else if (err?.detail) msg = String(err.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return (await resp.json()) as T;
}

export const api = {
  health: () => request<{ status: string; tms_configured: boolean; gemini_configured: boolean; eval_endpoints_enabled: boolean }>('/api/health', {}, false),
  login: (email: string, password: string) =>
    request<LoginResponse>('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }, false),
  me: () => request<User>('/api/auth/me'),
  metrics: (dataSource?: string) =>
    request<Metrics>(`/api/metrics${dataSource ? `?data_source=${encodeURIComponent(dataSource)}` : ''}`),
  shipments: (params: {
    reason_code?: string;
    status?: string;
    data_source?: string;
    search?: string;
    language?: string;
    outcome?: string;
    page?: number;
    per_page?: number;
  }) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    return request<ShipmentListResponse>(`/api/shipments?${qs.toString()}`);
  },
  shipmentDetail: (awb: string) => request<ShipmentDetail>(`/api/shipments/${encodeURIComponent(awb)}`),
  startConversation: (awb: string) =>
    request<Conversation>(`/api/shipments/${encodeURIComponent(awb)}/start-conversation`, { method: 'POST' }),
  takeover: (awb: string) =>
    request<ShipmentDetail>(`/api/shipments/${encodeURIComponent(awb)}/takeover`, { method: 'POST' }),
  release: (awb: string) =>
    request<ShipmentDetail>(`/api/shipments/${encodeURIComponent(awb)}/release`, { method: 'POST' }),
  opsMessage: (awb: string, text: string) =>
    request<MessageItem>(`/api/shipments/${encodeURIComponent(awb)}/ops-message`, {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),
  remind: (awb: string) =>
    request<{ sent: boolean; message: string; text?: string }>(`/api/shipments/${encodeURIComponent(awb)}/remind`, {
      method: 'POST',
    }),
  brands: () => request<string[]>('/api/brands'),
  brandSettings: (brand: string) => request<BrandSettings>(`/api/brands/${encodeURIComponent(brand)}`),
  saveBrandSettings: (brand: string, body: BrandSettings) =>
    request<BrandSettings>(`/api/brands/${encodeURIComponent(brand)}`, { method: 'PUT', body: JSON.stringify(body) }),
  syncTms: (maxPages = 2) =>
    request<{ synced_count: number; created_count: number; updated_count: number; message: string }>(
      `/api/sync?max_pages=${maxPages}`,
      { method: 'POST' },
    ),

  // Customer chat endpoints (public for demo shipments; staff token unlocks TMS ones)
  availableChatShipments: () => request<AvailableChatShipment[]>('/api/chat/available-shipments'),
  startCustomerChat: (awb?: string, language?: string) =>
    request<CustomerChatState>(
      '/api/chat/start',
      { method: 'POST', body: JSON.stringify({ awb: awb || null, language: language || null }) },
    ),
  getCustomerChat: (conversationId: string) =>
    request<CustomerChatState>(`/api/chat/${encodeURIComponent(conversationId)}`),
  sendCustomerChatMessage: (conversationId: string, text: string) =>
    request<CustomerChatState>(
      `/api/chat/${encodeURIComponent(conversationId)}/messages`,
      { method: 'POST', body: JSON.stringify({ text }) },
    ),
};
