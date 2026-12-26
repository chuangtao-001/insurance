export type InsuranceCategory = 'medical' | 'critical_illness' | 'life' | 'accident';

export interface Product {
  id: number;
  name: string;
  clause_name: string;
  category: InsuranceCategory;
  insurer: string;
  image_url: string | null;
  description: string;
  min_premium: number;
  max_premium: number | null;
  target_group: string;
  highlights: string[];
  status: string;
}

export interface UserSummary {
  id: number;
  username: string;
  email: string;
  displayName: string | null;
}

export interface AuthSession {
  access_token: string;
  user: UserSummary;
}

export interface ChatThread {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  additionalInfo?: AdditionalInfo[];
  additional_info?: unknown;
}

export interface ChatHistory {
  thread_id: string;
  messages: ChatMessage[];
  interrupt: PlanInterrupt | null;
  additional_info?: unknown;
}

export interface PlanInterrupt {
  plan: unknown;
  confirm_info: string;
  action: Array<'approve' | 'reject'>;
}

export interface ClauseSource {
  source_id: string;
  clause_name?: string | null;
  document_name?: string | null;
  section_path?: string | string[] | null;
  clause_no?: string | null;
  content?: string | null;
  score?: number | null;
  [key: string]: unknown;
}

export interface AdditionalProduct {
  id?: number | string;
  plan_id?: string | null;
  product_id?: number | string;
  name?: string;
  product_name?: string;
  category?: string;
  image_url?: string | null;
  description?: string | null;
  min_premium?: number | string | null;
  annual_premium_budget?: number | string | null;
  target_group?: string | null;
  highlights?: string[];
  recommendation_reason?: string | null;
  reason?: string | null;
  status?: string | null;
  [key: string]: unknown;
}

export interface AdditionalPolicy {
  id?: string;
  policy_number?: string | null;
  application_no?: string | null;
  status?: string | null;
  effective_at?: string | null;
  expires_at?: string | null;
  holder_name?: string | null;
  insured_name?: string | null;
  insured_id_no_masked?: string | null;
  insured_phone?: string | null;
  coverage_amount?: number | string | null;
  premium_amount?: number | string | null;
  payment_frequency?: string | null;
  product_id?: number | string;
  product?: AdditionalProduct;
  coverage_snapshot?: Record<string, unknown> | null;
  policy_snapshot?: Record<string, unknown> | null;
  [key: string]: unknown;
}

export type AdditionalInfo =
  | { type: 'clause_sources'; sources: ClauseSource[] }
  | { type: 'products'; title: string; products: AdditionalProduct[] }
  | { type: 'policies'; title: string; policies: AdditionalPolicy[] };

export type PlanItemStatus = 'uninsured' | 'insured';
export type InsurancePlanStatus = 'uninsured' | 'applying' | 'insured';

export interface PlanItemProduct {
  id: number;
  name: string;
  clause_name?: string | null;
  category: InsuranceCategory;
  insurer?: string | null;
  image_url?: string | null;
  description?: string | null;
  min_premium?: number | string | null;
  max_premium?: number | string | null;
  target_group?: string | null;
  highlights?: string[];
  status?: string | null;
}

export interface InsurancePlanItem {
  id: string;
  plan_id: string;
  product_id: number;
  category: InsuranceCategory;
  priority: number;
  recommendation_reason: string | null;
  annual_premium_budget: number | string | null;
  status: PlanItemStatus;
  product: PlanItemProduct;
}

export interface InsurancePlan {
  id: string;
  user_id: number;
  plan_name: string;
  summary: string | null;
  budget_note: string | null;
  insured_profile: Record<string, unknown> | null;
  status: InsurancePlanStatus;
  annual_premium_budget: number | string | null;
  version: number;
  created_at: string;
  updated_at: string;
  items: InsurancePlanItem[];
}

export type PolicyStatus = 'active' | 'expired' | 'terminated' | 'pending' | string;

export interface PolicyProduct {
  id: number;
  name: string;
  clause_name?: string | null;
  category?: InsuranceCategory | string;
  insurer?: string | null;
  image_url?: string | null;
  description?: string | null;
  min_premium?: number | string | null;
  max_premium?: number | string | null;
  target_group?: string | null;
  highlights?: string[];
  status?: string | null;
}

export interface Policy {
  id: string;
  user_id: number;
  product_id: number;
  policy_number: string;
  application_no: string | null;
  status: PolicyStatus;
  effective_at: string;
  expires_at: string | null;
  holder_name: string | null;
  insured_name: string | null;
  insured_id_no_masked: string | null;
  insured_phone: string | null;
  coverage_amount: number | string | null;
  premium_amount: number | string | null;
  payment_frequency: string | null;
  beneficiary: Record<string, unknown> | null;
  policy_snapshot: Record<string, unknown> | null;
  coverage_snapshot: Record<string, unknown> | null;
  order_id?: string | null;
  plan_id?: string | null;
  plan_item_id?: string | null;
  paid_at?: string | null;
  issued_at?: string | null;
  created_at?: string;
  updated_at?: string;
  product?: PolicyProduct | null;
}

export type OrderStatus =
  | 'pending_payment'
  | 'pending_policy'
  | 'paid'
  | 'completed'
  | 'cancelled';

export interface OrderItemSnapshot {
  product_id: number;
  product_name: string;
  category: string;
  plan_id?: string | null;
  item_id?: string | null;
  coverage_amount: string;
  premium: string;
  payment_frequency: string;
  recommendation_reason?: string | null;
}

export interface InsuranceOrder {
  id: string;
  user_id: number;
  thread_id?: string | null;
  order_number: string;
  confirmation_id?: string | null;
  idempotency_key?: string | null;
  items: OrderItemSnapshot[];
  quote_ids?: string[];
  total_premium: number | string;
  recommendation_snapshot?: Record<string, unknown> | null;
  status: OrderStatus | string;
  plan_id?: string | null;
  item_id?: string | null;
  applicant?: Record<string, unknown> | null;
  payment_method?: string | null;
  payment_txn_no?: string | null;
  paid_at?: string | null;
  policy_ids?: string[];
  created_at: string;
  updated_at: string;
  policies?: Policy[];
}

export interface CreateOrderPayload {
  plan_id?: string;
  item_id?: string;
  product_id?: number;
  idempotency_key?: string;
  holder_name?: string;
  insured_name?: string;
  insured_id_no?: string;
  insured_phone?: string;
  beneficiary?: Record<string, unknown>;
  coverage_amount?: number;
  annual_premium?: number;
  payment_frequency?: string;
  health_disclosure?: Record<string, unknown>;
  recommendation_snapshot?: Record<string, unknown>;
}

export interface PayOrderResult {
  order: InsuranceOrder;
  policies: Policy[];
}
