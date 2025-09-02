/**
 * TypeScript type definitions for QBStandalone API
 * 
 * These types mirror the backend API contracts from:
 * - app/api/invoicing/preview.py
 * - app/api/invoicing/approval.py  
 * - app/api/invoicing/generation.py
 */

// ============================================================================
// Common Types
// ============================================================================

export type InvoiceStatus = 
  | 'DRAFT'
  | 'PENDING_APPROVAL'
  | 'APPROVED'
  | 'REJECTED'
  | 'CANCELLED'
  | 'SENT'
  | 'PAID';

export type ApprovalLevel = 
  | 'LEVEL_1'
  | 'LEVEL_2'
  | 'LEVEL_3'
  | 'MANAGER'
  | 'DIRECTOR'
  | 'EXECUTIVE';

export type DiscountType = 'percentage' | 'amount' | 'tiered';

export interface Metadata {
  [key: string]: any;
}

// ============================================================================
// Invoice Preview Types (from preview.py)
// ============================================================================

export interface InvoicePreviewCreateRequest {
  client_id: string;
  transaction_ids: string[];
  interpreted_rule_id: number;
  invoice_date?: string; // ISO date string
  due_date?: string; // ISO date string
  currency?: string;
  notes?: string;
  metadata?: Metadata;
}

export interface InvoicePreviewModifyRequest {
  line_items?: LineItem[];
  subtotal?: number;
  discount_amount?: number;
  notes?: string;
}

export interface LineItem {
  description: string;
  quantity: number;
  rate: number;
  amount?: number;
  item_code?: string;
  tax_code?: string;
  metadata?: Metadata;
}

export interface InvoicePreviewResponse {
  preview_id: string;
  invoice_number: string;
  client_id: string;
  invoice_date: string; // ISO date string
  due_date: string; // ISO date string
  status: InvoiceStatus;
  line_items: LineItem[];
  subtotal: number;
  discount_amount: number;
  tax_amount: number;
  total_amount: number;
  currency: string;
  notes?: string;
  calculation_details?: CalculationDetails;
  applied_policy?: AppliedPolicy;
  metadata?: Metadata;
  created_at: string; // ISO datetime string
  updated_at: string; // ISO datetime string
}

export interface InvoicePreviewListResponse {
  previews: InvoicePreviewResponse[];
  total_count: number;
  page: number;
  page_size: number;
}

export interface CalculationDetails {
  [key: string]: any;
}

export interface AppliedPolicy {
  [key: string]: any;
}

export interface CalculationDetailsResponse {
  calculation_details: CalculationDetails;
  applied_policy: AppliedPolicy;
  line_items: LineItem[];
  totals: {
    [key: string]: any;
  };
}

export interface ValidationResponse {
  is_valid: boolean;
  errors: string[];
  warnings: string[];
  quickbooks_format?: {
    [key: string]: any;
  };
}

export interface ApprovalHistoryEntry {
  action: string;
  user_id: string;
  notes?: string;
  previous_values?: {
    [key: string]: any;
  };
  new_values?: {
    [key: string]: any;
  };
  metadata?: Metadata;
  created_at: string; // ISO datetime string
}

export interface ApprovalHistoryResponse {
  preview_id: string;
  approval_history: ApprovalHistoryEntry[];
}

// ============================================================================
// Approval Workflow Types (from approval.py)
// ============================================================================

export interface ApprovalStepRequest {
  level: ApprovalLevel;
  approver_role: string;
  required?: boolean;
  auto_approve?: boolean;
  timeout_hours?: number;
  escalation_role?: string;
}

export interface ApprovalWorkflowConfigRequest {
  steps: ApprovalStepRequest[];
  auto_approve_threshold?: number;
  require_manual_approval_above?: number;
  escalation_timeout_hours?: number;
  max_approval_levels?: number;
}

export interface SubmitForApprovalRequest {
  submitted_by: string;
  workflow_config?: ApprovalWorkflowConfigRequest;
  notes?: string;
}

export interface ApprovalActionRequest {
  approved_by: string;
  approver_role: string;
  notes?: string;
}

export interface EscalationRequest {
  escalated_by: string;
  escalation_reason: string;
  target_role?: string;
}

export interface WorkflowStatusResponse {
  preview_id: string;
  has_workflow: boolean;
  status?: string;
  current_step?: number;
  current_level?: ApprovalLevel;
  current_approver_role?: string;
  approval_history: ApprovalHistoryEntry[];
  escalations: EscalationEntry[];
  submitted_by?: string;
  submitted_at?: string; // ISO datetime string
}

export interface EscalationEntry {
  escalated_by: string;
  escalation_reason: string;
  target_role?: string;
  escalated_at: string; // ISO datetime string
  resolved?: boolean;
  resolved_by?: string;
  resolved_at?: string; // ISO datetime string
}

export interface PendingApprovalResponse {
  preview_id: string;
  invoice_number: string;
  client_id: string;
  total_amount: number;
  currency: string;
  invoice_date: string; // ISO date string
  due_date: string; // ISO date string
  current_step: number;
  current_level: ApprovalLevel;
  submitted_by: string;
  submitted_at: string; // ISO datetime string
}

export interface PendingApprovalListResponse {
  pending_approvals: PendingApprovalResponse[];
  total_count: number;
}

export interface ApprovalStep {
  level: ApprovalLevel;
  approver_role: string;
  required: boolean;
  auto_approve: boolean;
  timeout_hours?: number;
  escalation_role?: string;
}

export interface ApprovalWorkflowConfig {
  steps: ApprovalStep[];
  auto_approve_threshold?: number;
  require_manual_approval_above?: number;
  escalation_timeout_hours: number;
  max_approval_levels: number;
}

export interface WorkflowConfigResponse {
  steps: ApprovalStep[];
  auto_approve_threshold?: number;
  require_manual_approval_above?: number;
  escalation_timeout_hours: number;
  max_approval_levels: number;
}

export interface WorkflowValidationResponse {
  is_valid: boolean;
  message: string;
  steps_count: number;
  estimated_max_duration_hours: number;
}

// ============================================================================
// Invoice Generation Types (from generation.py)
// ============================================================================

export interface LineItemDataRequest {
  description: string;
  quantity: number;
  rate: number;
  amount?: number;
  item_code?: string;
  tax_code?: string;
  metadata?: Metadata;
}

export interface DiscountRuleRequest {
  discount_type: DiscountType;
  value: number;
  description: string;
  conditions?: {
    [key: string]: any;
  };
  priority?: number;
}

export interface TaxRuleRequest {
  tax_rate: number;
  tax_name: string;
  tax_code: string;
  applies_to?: string[];
}

export interface GenerateInvoiceRequest {
  additional_line_items?: LineItemDataRequest[];
  discount_rules?: DiscountRuleRequest[];
  tax_rules?: TaxRuleRequest[];
  notes?: string;
}

export interface AddLineItemRequest {
  line_item: LineItemDataRequest;
  recalculate?: boolean;
}

export interface ApplyDiscountRequest {
  discount_rule: DiscountRuleRequest;
}

export interface ApplyTaxRequest {
  tax_rule: TaxRuleRequest;
}

export interface OptimizationRulesRequest {
  group_similar_items?: boolean;
  sort_by_amount?: boolean;
}

export interface ValidationResultResponse {
  is_valid: boolean;
  errors: string[];
  warnings: string[];
  suggestions: string[];
}

export interface GenerateInvoiceResponse {
  new_preview_id: string;
  invoice_number: string;
  total_amount: number;
  currency: string;
  line_items_count: number;
  discounts_applied: number;
  taxes_applied: number;
}

export interface AddLineItemResponse {
  preview_id: string;
  line_items_count: number;
  subtotal: number;
  total_amount: number;
}

export interface ApplyDiscountResponse {
  preview_id: string;
  discount_amount: number;
  total_amount: number;
  discount_description: string;
}

export interface ApplyTaxResponse {
  preview_id: string;
  tax_amount: number;
  total_amount: number;
  tax_name: string;
  tax_rate: number;
}

export interface OptimizeInvoiceResponse {
  preview_id: string;
  line_items_count: number;
  optimization_applied: boolean;
  group_similar_items: boolean;
  sort_by_amount: boolean;
}

export interface LineItemsResponse {
  preview_id: string;
  line_items: LineItem[];
  line_items_count: number;
  subtotal: number;
}

export interface InvoiceTotalsResponse {
  preview_id: string;
  subtotal: number;
  discount_amount: number;
  tax_amount: number;
  total_amount: number;
  currency: string;
  line_items_count: number;
}

export interface DiscountType {
  type: DiscountType;
  description: string;
  example: string;
}

export interface TaxType {
  type: string;
  description: string;
  example: string;
}

export interface DiscountTypesResponse {
  discount_types: DiscountType[];
}

export interface TaxTypesResponse {
  tax_types: TaxType[];
}

// ============================================================================
// QuickBooks Integration Types
// ============================================================================

export interface QuickBooksOAuthRequest {
  redirect_uri?: string;
  state?: string;
}

export interface QuickBooksOAuthResponse {
  authorization_url: string;
  state: string;
}

export interface QuickBooksCallbackRequest {
  code: string;
  state: string;
  realm_id: string;
}

export interface QuickBooksTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  realm_id: string;
  company_name?: string;
}

export interface QuickBooksConnectionStatus {
  is_connected: boolean;
  company_name?: string;
  realm_id?: string;
  token_expires_at?: string; // ISO datetime string
  last_sync_at?: string; // ISO datetime string
  connection_health: 'healthy' | 'warning' | 'error';
  error_message?: string;
}

export interface QuickBooksInvoiceData {
  customer_id: string;
  line_items: QuickBooksLineItem[];
  invoice_date: string; // ISO date string
  due_date: string; // ISO date string
  currency: string;
  notes?: string;
  metadata?: Metadata;
}

export interface QuickBooksLineItem {
  item_id?: string;
  description: string;
  quantity: number;
  unit_price: number;
  amount: number;
  tax_code?: string;
}

export interface QuickBooksSyncResponse {
  success: boolean;
  invoice_id?: string;
  quickbooks_invoice_number?: string;
  sync_timestamp: string; // ISO datetime string
  errors?: string[];
  warnings?: string[];
}

// ============================================================================
// Health Check Types
// ============================================================================

export interface HealthStatus {
  status: 'healthy' | 'degraded' | 'unhealthy';
  timestamp: string; // ISO datetime string
  version: string;
  environment: string;
  uptime_seconds: number;
}

export interface DatabaseHealth {
  status: 'healthy' | 'degraded' | 'unhealthy';
  connection_pool_size: number;
  active_connections: number;
  response_time_ms: number;
  last_check: string; // ISO datetime string
}

export interface RedisHealth {
  status: 'healthy' | 'degraded' | 'unhealthy';
  connection_count: number;
  memory_usage_mb: number;
  response_time_ms: number;
  last_check: string; // ISO datetime string
}

export interface ExternalServiceHealth {
  quickbooks: {
    status: 'healthy' | 'degraded' | 'unhealthy';
    last_successful_call?: string; // ISO datetime string
    error_rate_percent: number;
  };
}

export interface DetailedHealthResponse {
  overall: HealthStatus;
  database: DatabaseHealth;
  redis: RedisHealth;
  external_services: ExternalServiceHealth;
  metrics: {
    total_requests: number;
    error_rate_percent: number;
    average_response_time_ms: number;
  };
}

// ============================================================================
// API Response Wrappers
// ============================================================================

export interface ApiResponse<T = any> {
  data: T;
  success: boolean;
  message?: string;
  errors?: string[];
  timestamp: string; // ISO datetime string
}

export interface ApiError {
  detail: string;
  status_code: number;
  timestamp: string; // ISO datetime string
  path: string;
  method: string;
}

export interface PaginatedResponse<T = any> {
  items: T[];
  total_count: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
}

// ============================================================================
// Query Parameters
// ============================================================================

export interface InvoicePreviewListParams {
  client_id?: string;
  status?: InvoiceStatus;
  page?: number;
  page_size?: number;
}

export interface PendingApprovalParams {
  approver_role?: string;
  page?: number;
  page_size?: number;
}

// ============================================================================
// Form Data Types
// ============================================================================

export interface CreateInvoicePreviewForm {
  client_id: string;
  transaction_ids: string[];
  interpreted_rule_id: number;
  invoice_date: Date;
  due_date: Date;
  currency: string;
  notes: string;
}

export interface ModifyInvoicePreviewForm {
  line_items: LineItem[];
  subtotal: number;
  discount_amount: number;
  notes: string;
}

export interface ApprovalActionForm {
  approved_by: string;
  approver_role: string;
  notes: string;
}

// ============================================================================
// UI State Types
// ============================================================================

export interface LoadingState {
  isLoading: boolean;
  error?: string;
  lastUpdated?: string; // ISO datetime string
}

export interface InvoicePreviewState extends LoadingState {
  preview?: InvoicePreviewResponse;
  workflowStatus?: WorkflowStatusResponse;
}

export interface InvoicePreviewListState extends LoadingState {
  previews: InvoicePreviewResponse[];
  totalCount: number;
  currentPage: number;
  pageSize: number;
  filters: InvoicePreviewListParams;
}

export interface PendingApprovalsState extends LoadingState {
  approvals: PendingApprovalResponse[];
  totalCount: number;
  currentPage: number;
  pageSize: number;
  filters: PendingApprovalParams;
}

export interface QuickBooksState extends LoadingState {
  connectionStatus?: QuickBooksConnectionStatus;
  isConnecting: boolean;
  lastSyncStatus?: QuickBooksSyncResponse;
}

export interface HealthState extends LoadingState {
  health?: DetailedHealthResponse;
  lastCheck?: string; // ISO datetime string
}