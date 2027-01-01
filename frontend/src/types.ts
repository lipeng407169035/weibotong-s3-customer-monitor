export interface UserInfo {
  id: number;
  username: string;
  display_name: string;
  email?: string;
  role_level: 'L1' | 'L2' | 'L3';
  department_name: string;
  crm_sales_id?: string;
  wecom_userid?: string;
}

export interface ProjectSummary {
  id: number;
  crm_project_id: string;
  project_name: string;
  stage: string;
  customer_id: number;
  customer_name: string;
  customer_aliases: string[];
  reseller_id?: number;
  reseller_name: string;
  reseller_risk_level: 'green' | 'yellow' | 'red';
  product_model: string;
  estimated_amount: number;
  industry: string;
  province: string;
  city: string;
  owner_crm_id: string;
  owner_name: string;
  owner_wecom_id?: string;
  department_code: string;
  entered_stage_at?: string;
  expected_close_date?: string;
  last_followup_at?: string;
  stagnant_days: number;
  health_status: 'normal' | 'warning' | 'critical';
  has_strong_xinchuang_alert: boolean;
  has_multi_si_conflict: boolean;
  conflict_project_ids: string[];
  eip_suspected_shipped: boolean;
  eip_shipment_note?: string;
  sales_feedback_status?: string;
  sales_feedback_note?: string;
  ai_summary?: string;
  ai_risk_tags: string[];
  ai_cross_check_status: string;
  ai_cross_check_detail?: string;
  ai_next_action?: string;
  linked_tender_count: number;
  nearest_deadline_days?: number;
}

export interface DashboardOverview {
  role_level: 'L1' | 'L2' | 'L3';
  scope_label: string;
  active_config: {
    include_s2_enabled: boolean;
    include_s2_min_amount: number;
    eip_verify_enabled: boolean;
  };
  kpis: {
    total_projects: number;
    total_amount: number;
    critical_count: number;
    intent_count: number;
    urgent_deadline_count: number;
    xinchuang_count: number;
    red_reseller_count: number;
    stagnant_14_count: number;
    ai_mismatch_count: number;
    conflict_count: number;
    eip_shipped_count: number;
  };
  province_distribution: { name: string; count: number; amount: number; critical: number }[];
  industry_distribution: { name: string; count: number; amount: number }[];
  tender_lifecycle: { stage: string; count: number }[];
  priority_alerts: ProjectSummary[];
}

export interface TenderItem {
  link_id: number | null;
  tender_id: number;
  project_id?: number | null;
  project_name?: string;
  owner_name?: string;
  review_status: string;
  match_reason?: string;
  source_provider: string;
  notice_type: string;
  title: string;
  purchaser_name: string;
  winner_name?: string;
  province?: string;
  budget_amount?: number;
  publish_date: string;
  deadline_date?: string;
  deadline_days_left?: number;
  source_url: string;
  content_snippet: string;
  match_score: number;
  matched_keywords: string[];
  matched_competitors: string[];
  score_breakdown: string[];
  is_strong_xinchuang: boolean;
  is_noise_filtered?: boolean;
  noise_reason?: string;
}

export interface RiskEvent {
  id: number;
  category: string;
  severity: 'high' | 'medium' | 'low';
  event_date: string;
  title: string;
  detail: string;
}

export interface ResellerItem {
  id: number;
  canonical_name: string;
  credit_code?: string;
  legal_person?: string;
  reg_status: string;
  reg_capital?: string;
  risk_level: 'green' | 'yellow' | 'red';
  risk_score: number;
  risk_summary?: string;
  crm_reported_count: number;
  crm_won_count: number;
  crm_win_rate_pct?: number;
  low_win_rate_warning?: boolean;
  active_s3_count?: number;
  active_s3_amount?: number;
  recent_bid_wins: { date: string; project: string; brand_hint: string; amount: number }[];
  qcc_base_cached_at?: string;
  risk_events: RiskEvent[];
}

export interface ProjectDetailResponse {
  project: ProjectSummary;
  followups: {
    id: number;
    crm_followup_id: string;
    author_name: string;
    recorded_at: string;
    content: string;
    is_system_event: boolean;
  }[];
  tenders: TenderItem[];
  reseller: ResellerItem | null;
  ai_audit: {
    model_name: string;
    replaced_token_count: number;
    raw_leak_check_passed: boolean;
    sanitized_prompt_preview: string;
    created_at: string;
  } | null;
}

export interface AdminSettingsResponse {
  settings: {
    key: string;
    value_json: Record<string, unknown>;
    description: string;
    updated_by: string;
    updated_at?: string;
  }[];
  api_usage: {
    provider: string;
    calls: number;
    cache_hits: number;
    estimated_cost_cny: number;
  }[];
  alert_logs: {
    id: number;
    alert_type: string;
    recipient_userids: string;
    title: string;
    body: string;
    delivery_status: string;
    created_at: string;
  }[];
  ai_audit_logs: {
    id: number;
    project_id: number;
    model_name: string;
    replaced_token_count: number;
    raw_leak_check_passed: boolean;
    sanitized_prompt_preview: string;
    created_at: string;
  }[];
  users: {
    id: number;
    username: string;
    display_name: string;
    role_level: string;
    department_name: string;
    crm_sales_id?: string;
    wecom_userid?: string;
    is_active: boolean;
  }[];
}
