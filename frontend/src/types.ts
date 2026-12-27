export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface MessageItem {
  id: number;
  sender: 'customer' | 'agent' | 'ops' | 'system' | string;
  text: string;
  language?: string | null;
  intent?: string | null;
  created_at: string;
}

export interface ShipmentEvent {
  id: number;
  event_type: string;
  actor: string;
  summary: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface ShipmentSummary {
  awb: string;
  ndr_id?: string | null;
  brand: string;
  reason_code: string;
  courier_remark?: string | null;
  attempt_no: number;
  attempted_at?: string | null;
  payment_mode: string;
  cod_amount: number;
  customer_name: string;
  customer_phone_masked: string;
  preferred_language?: string | null;
  address_city: string;
  address_pincode: string;
  status: string;
  outcome_action?: string | null;
  outcome_summary?: string | null;
  data_source: 'tms' | 'demo' | string;
  human_takeover: boolean;
  reminder_sent: boolean;
  opt_out: boolean;
  created_at: string;
  contacted_at?: string | null;
  resolved_at?: string | null;
  latest_conversation_id?: string | null;
  latest_language?: string | null;
  message_count: number;
}

export interface Conversation {
  id: string;
  shipment_awb: string;
  status: string;
  language: string;
  source: string;
  reminder_count: number;
  created_at: string;
  updated_at: string;
  closed_at?: string | null;
  messages: MessageItem[];
}

export interface ShipmentDetail extends ShipmentSummary {
  address_line1_masked: string;
  address_landmark?: string | null;
  items: Array<{ sku?: string; name?: string; qty?: number }>;
  conversations: Conversation[];
  events: ShipmentEvent[];
}

export interface ShipmentListResponse {
  items: ShipmentSummary[];
  total: number;
  page: number;
  per_page: number;
}

export interface Performance {
  name: string;
  total: number;
  contacted: number;
  rescued: number;
  rto: number;
  rescue_percentage: number;
}

export interface BrandSettings {
  languages: string[];
  default_language: string;
  slots: string[];
  allow_prepaid: boolean;
  allow_address_change: boolean;
  reminder_after_minutes: number;
  max_unclear_before_ops: number;
  greetings: Record<string, string>;
}

export interface Metrics {
  resolution_rate_percentage: number;
  rto_rate_percentage: number;
  ai_cost_per_conversation_inr: number | null;
  performance_by_language: Performance[];
  performance_by_reason: Performance[];
  total_shipments: number;
  demo_shipments: number;
  tms_shipments: number;
  contacted_count: number;
  resolved_count: number;
  rescued_count: number;
  rto_count: number;
  opted_out_count: number;
  awaiting_ops_count: number;
  human_takeover_count: number;
  open_count: number;
  rescued_percentage: number;
  contact_rate_percentage: number;
  avg_time_to_resolve_minutes: number | null;
  median_time_to_resolve_minutes: number | null;
  total_ai_cost_inr: number;
  cost_per_rescued_inr: number | null;
  ai_calls_gemini: number;
  ai_calls_deterministic: number;
  by_reason: Array<{ name: string; value: number }>;
  by_status: Array<{ name: string; value: number }>;
  by_language: Array<{ name: string; value: number }>;
  by_outcome: Array<{ name: string; value: number }>;
}

export interface CustomerChatState {
  conversation_id: string;
  awb: string;
  brand: string;
  reason_code: string;
  cod_amount: number;
  payment_mode: string;
  customer_first_name: string;
  address_city: string;
  data_source: string;
  status: string;
  language: string;
  opt_out: boolean;
  human_takeover: boolean;
  reminder_count: number;
  outcome_action?: string | null;
  messages: MessageItem[];
}

export interface AvailableChatShipment {
  awb: string;
  brand: string;
  reason_code: string;
  status: string;
  language: string;
  data_source: string;
  city: string;
}
