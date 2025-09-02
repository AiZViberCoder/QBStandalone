/**
 * Invoicing API functions for QBStandalone frontend
 * 
 * This module provides API functions for all invoicing endpoints including:
 * - Invoice Preview management (create, get, list, modify, cancel)
 * - Approval Workflow (submit, approve, reject, escalate)
 * - Invoice Generation (generate, add items, apply discounts/taxes, optimize)
 * - Validation and calculation details
 */

import { AxiosResponse } from 'axios';
import { apiClient } from './client';
import {
  // Invoice Preview Types
  InvoicePreviewCreateRequest,
  InvoicePreviewModifyRequest,
  InvoicePreviewResponse,
  InvoicePreviewListResponse,
  InvoicePreviewListParams,
  CalculationDetailsResponse,
  ValidationResponse,
  ApprovalHistoryResponse,
  
  // Approval Workflow Types
  SubmitForApprovalRequest,
  ApprovalActionRequest,
  EscalationRequest,
  WorkflowStatusResponse,
  PendingApprovalResponse,
  PendingApprovalListResponse,
  PendingApprovalParams,
  ApprovalWorkflowConfigRequest,
  WorkflowConfigResponse,
  WorkflowValidationResponse,
  
  // Invoice Generation Types
  GenerateInvoiceRequest,
  GenerateInvoiceResponse,
  AddLineItemRequest,
  AddLineItemResponse,
  ApplyDiscountRequest,
  ApplyDiscountResponse,
  ApplyTaxRequest,
  ApplyTaxResponse,
  OptimizationRulesRequest,
  OptimizeInvoiceResponse,
  ValidationResultResponse,
  LineItemsResponse,
  InvoiceTotalsResponse,
  DiscountTypesResponse,
  TaxTypesResponse,
  
  // Common Types
  ApiResponse,
  PaginatedResponse
} from './types';

// ============================================================================
// Invoice Preview API Functions
// ============================================================================

/**
 * Create a new invoice preview from transactions and interpreted rules
 */
export const createInvoicePreview = async (
  request: InvoicePreviewCreateRequest
): Promise<InvoicePreviewResponse> => {
  const response: AxiosResponse<InvoicePreviewResponse> = await apiClient.post(
    '/api/invoicing/previews/',
    request
  );
  return response.data;
};

/**
 * Get an invoice preview by its ID
 */
export const getInvoicePreview = async (
  previewId: string
): Promise<InvoicePreviewResponse> => {
  const response: AxiosResponse<InvoicePreviewResponse> = await apiClient.get(
    `/api/invoicing/previews/${previewId}`
  );
  return response.data;
};

/**
 * Get an invoice preview by its invoice number
 */
export const getInvoicePreviewByNumber = async (
  invoiceNumber: string
): Promise<InvoicePreviewResponse> => {
  const response: AxiosResponse<InvoicePreviewResponse> = await apiClient.get(
    `/api/invoicing/previews/number/${invoiceNumber}`
  );
  return response.data;
};

/**
 * List invoice previews with optional filtering and pagination
 */
export const listInvoicePreviews = async (
  params?: InvoicePreviewListParams
): Promise<InvoicePreviewListResponse> => {
  const response: AxiosResponse<InvoicePreviewListResponse> = await apiClient.get(
    '/api/invoicing/previews/',
    { params }
  );
  return response.data;
};

/**
 * Modify an invoice preview with manual adjustments
 */
export const modifyInvoicePreview = async (
  previewId: string,
  request: InvoicePreviewModifyRequest,
  modifiedBy: string,
  notes?: string
): Promise<InvoicePreviewResponse> => {
  const response: AxiosResponse<InvoicePreviewResponse> = await apiClient.put(
    `/api/invoicing/previews/${previewId}`,
    request,
    {
      params: {
        modified_by: modifiedBy,
        ...(notes && { notes })
      }
    }
  );
  return response.data;
};

/**
 * Cancel an invoice preview
 */
export const cancelInvoicePreview = async (
  previewId: string,
  cancelledBy: string,
  notes?: string
): Promise<InvoicePreviewResponse> => {
  const response: AxiosResponse<InvoicePreviewResponse> = await apiClient.delete(
    `/api/invoicing/previews/${previewId}`,
    {
      params: {
        cancelled_by: cancelledBy,
        ...(notes && { notes })
      }
    }
  );
  return response.data;
};

/**
 * Get detailed calculation breakdown for an invoice preview
 */
export const getCalculationDetails = async (
  previewId: string
): Promise<CalculationDetailsResponse> => {
  const response: AxiosResponse<CalculationDetailsResponse> = await apiClient.get(
    `/api/invoicing/previews/${previewId}/calculation-details`
  );
  return response.data;
};

/**
 * Validate an invoice preview for QuickBooks submission
 */
export const validatePreviewForQuickBooks = async (
  previewId: string
): Promise<ValidationResponse> => {
  const response: AxiosResponse<ValidationResponse> = await apiClient.get(
    `/api/invoicing/previews/${previewId}/validation`
  );
  return response.data;
};

/**
 * Get approval history for an invoice preview
 */
export const getApprovalHistory = async (
  previewId: string
): Promise<ApprovalHistoryResponse> => {
  const response: AxiosResponse<ApprovalHistoryResponse> = await apiClient.get(
    `/api/invoicing/previews/${previewId}/approval-history`
  );
  return response.data;
};

// ============================================================================
// Approval Workflow API Functions
// ============================================================================

/**
 * Submit an invoice preview for approval workflow
 */
export const submitForApproval = async (
  previewId: string,
  request: SubmitForApprovalRequest
): Promise<ApiResponse> => {
  const response: AxiosResponse<ApiResponse> = await apiClient.post(
    `/api/invoicing/approval/${previewId}/submit`,
    request
  );
  return response.data;
};

/**
 * Approve a specific step in the approval workflow
 */
export const approveStep = async (
  previewId: string,
  request: ApprovalActionRequest
): Promise<ApiResponse> => {
  const response: AxiosResponse<ApiResponse> = await apiClient.post(
    `/api/invoicing/approval/${previewId}/approve`,
    request
  );
  return response.data;
};

/**
 * Reject a specific step in the approval workflow
 */
export const rejectStep = async (
  previewId: string,
  request: ApprovalActionRequest
): Promise<ApiResponse> => {
  const response: AxiosResponse<ApiResponse> = await apiClient.post(
    `/api/invoicing/approval/${previewId}/reject`,
    request
  );
  return response.data;
};

/**
 * Escalate an approval to a higher level
 */
export const escalateApproval = async (
  previewId: string,
  request: EscalationRequest
): Promise<ApiResponse> => {
  const response: AxiosResponse<ApiResponse> = await apiClient.post(
    `/api/invoicing/approval/${previewId}/escalate`,
    request
  );
  return response.data;
};

/**
 * Get current workflow status for an invoice preview
 */
export const getWorkflowStatus = async (
  previewId: string
): Promise<WorkflowStatusResponse> => {
  const response: AxiosResponse<WorkflowStatusResponse> = await apiClient.get(
    `/api/invoicing/approval/${previewId}/status`
  );
  return response.data;
};

/**
 * Get all pending approvals for a specific role
 */
export const getPendingApprovalsByRole = async (
  approverRole: string
): Promise<PendingApprovalListResponse> => {
  const response: AxiosResponse<PendingApprovalListResponse> = await apiClient.get(
    `/api/invoicing/approval/pending/${approverRole}`
  );
  return response.data;
};

/**
 * Get all pending approvals across all roles
 */
export const getAllPendingApprovals = async (): Promise<PendingApprovalListResponse> => {
  const response: AxiosResponse<PendingApprovalListResponse> = await apiClient.get(
    '/api/invoicing/approval/pending'
  );
  return response.data;
};

/**
 * Get the default approval workflow configuration
 */
export const getDefaultWorkflowConfig = async (): Promise<WorkflowConfigResponse> => {
  const response: AxiosResponse<WorkflowConfigResponse> = await apiClient.get(
    '/api/invoicing/approval/workflow-config/default'
  );
  return response.data;
};

/**
 * Validate a custom approval workflow configuration
 */
export const validateWorkflowConfig = async (
  request: ApprovalWorkflowConfigRequest
): Promise<WorkflowValidationResponse> => {
  const response: AxiosResponse<WorkflowValidationResponse> = await apiClient.post(
    '/api/invoicing/approval/workflow-config/validate',
    request
  );
  return response.data;
};

// ============================================================================
// Invoice Generation API Functions
// ============================================================================

/**
 * Generate a new invoice from an existing preview with additional items and rules
 */
export const generateInvoice = async (
  previewId: string,
  request: GenerateInvoiceRequest
): Promise<GenerateInvoiceResponse> => {
  const response: AxiosResponse<GenerateInvoiceResponse> = await apiClient.post(
    `/api/invoicing/generation/${previewId}/generate`,
    request
  );
  return response.data;
};

/**
 * Add a line item to an existing invoice preview
 */
export const addLineItemToPreview = async (
  previewId: string,
  request: AddLineItemRequest
): Promise<AddLineItemResponse> => {
  const response: AxiosResponse<AddLineItemResponse> = await apiClient.post(
    `/api/invoicing/generation/${previewId}/line-items`,
    request
  );
  return response.data;
};

/**
 * Apply a discount rule to an existing invoice preview
 */
export const applyDiscountToPreview = async (
  previewId: string,
  request: ApplyDiscountRequest
): Promise<ApplyDiscountResponse> => {
  const response: AxiosResponse<ApplyDiscountResponse> = await apiClient.post(
    `/api/invoicing/generation/${previewId}/discounts`,
    request
  );
  return response.data;
};

/**
 * Apply a tax rule to an existing invoice preview
 */
export const applyTaxToPreview = async (
  previewId: string,
  request: ApplyTaxRequest
): Promise<ApplyTaxResponse> => {
  const response: AxiosResponse<ApplyTaxResponse> = await apiClient.post(
    `/api/invoicing/generation/${previewId}/taxes`,
    request
  );
  return response.data;
};

/**
 * Optimize invoice structure based on business rules
 */
export const optimizeInvoiceStructure = async (
  previewId: string,
  request: OptimizationRulesRequest
): Promise<OptimizeInvoiceResponse> => {
  const response: AxiosResponse<OptimizeInvoiceResponse> = await apiClient.post(
    `/api/invoicing/generation/${previewId}/optimize`,
    request
  );
  return response.data;
};

/**
 * Validate invoice structure for completeness and accuracy
 */
export const validateInvoiceStructure = async (
  previewId: string
): Promise<ValidationResultResponse> => {
  const response: AxiosResponse<ValidationResultResponse> = await apiClient.get(
    `/api/invoicing/generation/${previewId}/validate`
  );
  return response.data;
};

/**
 * Get line items for an invoice preview
 */
export const getLineItems = async (
  previewId: string
): Promise<LineItemsResponse> => {
  const response: AxiosResponse<LineItemsResponse> = await apiClient.get(
    `/api/invoicing/generation/${previewId}/line-items`
  );
  return response.data;
};

/**
 * Get invoice totals and breakdown
 */
export const getInvoiceTotals = async (
  previewId: string
): Promise<InvoiceTotalsResponse> => {
  const response: AxiosResponse<InvoiceTotalsResponse> = await apiClient.get(
    `/api/invoicing/generation/${previewId}/totals`
  );
  return response.data;
};

/**
 * Get available discount types and their descriptions
 */
export const getAvailableDiscountTypes = async (): Promise<DiscountTypesResponse> => {
  const response: AxiosResponse<DiscountTypesResponse> = await apiClient.get(
    '/api/invoicing/generation/discount-types'
  );
  return response.data;
};

/**
 * Get available tax types and their descriptions
 */
export const getAvailableTaxTypes = async (): Promise<TaxTypesResponse> => {
  const response: AxiosResponse<TaxTypesResponse> = await apiClient.get(
    '/api/invoicing/generation/tax-types'
  );
  return response.data;
};

// ============================================================================
// Convenience Functions and Bulk Operations
// ============================================================================

/**
 * Get complete invoice preview data including workflow status
 */
export const getCompleteInvoicePreview = async (
  previewId: string
): Promise<{
  preview: InvoicePreviewResponse;
  workflowStatus: WorkflowStatusResponse;
  calculationDetails: CalculationDetailsResponse;
}> => {
  const [preview, workflowStatus, calculationDetails] = await Promise.all([
    getInvoicePreview(previewId),
    getWorkflowStatus(previewId).catch(() => null), // Workflow might not exist
    getCalculationDetails(previewId)
  ]);

  return {
    preview,
    workflowStatus: workflowStatus || {
      preview_id: previewId,
      has_workflow: false,
      status: undefined,
      current_step: undefined,
      current_level: undefined,
      current_approver_role: undefined,
      approval_history: [],
      escalations: [],
      submitted_by: undefined,
      submitted_at: undefined
    },
    calculationDetails
  };
};

/**
 * Get pending approvals with pagination support
 */
export const getPendingApprovalsWithPagination = async (
  params?: PendingApprovalParams
): Promise<PaginatedResponse<PendingApprovalResponse>> => {
  const response = await getAllPendingApprovals();
  
  // Apply client-side pagination if needed
  const page = params?.page || 1;
  const pageSize = params?.page_size || 20;
  const startIndex = (page - 1) * pageSize;
  const endIndex = startIndex + pageSize;
  
  let filteredApprovals = response.pending_approvals;
  
  // Apply role filter if specified
  if (params?.approver_role) {
    filteredApprovals = filteredApprovals.filter(
      approval => approval.current_level === params.approver_role
    );
  }
  
  const paginatedApprovals = filteredApprovals.slice(startIndex, endIndex);
  
  return {
    items: paginatedApprovals,
    total_count: filteredApprovals.length,
    page,
    page_size: pageSize,
    total_pages: Math.ceil(filteredApprovals.length / pageSize),
    has_next: endIndex < filteredApprovals.length,
    has_previous: page > 1
  };
};

/**
 * Bulk approve multiple invoice previews
 */
export const bulkApproveInvoices = async (
  approvals: Array<{
    previewId: string;
    approvedBy: string;
    approverRole: string;
    notes?: string;
  }>
): Promise<Array<{ previewId: string; success: boolean; error?: string }>> => {
  const results = await Promise.allSettled(
    approvals.map(async (approval) => {
      try {
        await approveStep(approval.previewId, {
          approved_by: approval.approvedBy,
          approver_role: approval.approverRole,
          notes: approval.notes
        });
        return { previewId: approval.previewId, success: true };
      } catch (error) {
        return {
          previewId: approval.previewId,
          success: false,
          error: error instanceof Error ? error.message : 'Unknown error'
        };
      }
    })
  );

  return results.map((result, index) => {
    if (result.status === 'fulfilled') {
      return result.value;
    } else {
      return {
        previewId: approvals[index].previewId,
        success: false,
        error: result.reason?.message || 'Promise rejected'
      };
    }
  });
};

/**
 * Create invoice preview with validation
 */
export const createInvoicePreviewWithValidation = async (
  request: InvoicePreviewCreateRequest
): Promise<{
  preview: InvoicePreviewResponse;
  validation: ValidationResponse;
}> => {
  // Create the preview first
  const preview = await createInvoicePreview(request);
  
  // Then validate it for QuickBooks
  const validation = await validatePreviewForQuickBooks(preview.preview_id);
  
  return { preview, validation };
};

/**
 * Complete invoice workflow: create, submit for approval, and track status
 */
export const createAndSubmitInvoice = async (
  createRequest: InvoicePreviewCreateRequest,
  submitRequest: SubmitForApprovalRequest
): Promise<{
  preview: InvoicePreviewResponse;
  submissionResult: ApiResponse;
  workflowStatus: WorkflowStatusResponse;
}> => {
  // Create the preview
  const preview = await createInvoicePreview(createRequest);
  
  // Submit for approval
  const submissionResult = await submitForApproval(preview.preview_id, submitRequest);
  
  // Get the workflow status
  const workflowStatus = await getWorkflowStatus(preview.preview_id);
  
  return { preview, submissionResult, workflowStatus };
};

/**
 * Generate optimized invoice with all enhancements
 */
export const generateOptimizedInvoice = async (
  previewId: string,
  request: GenerateInvoiceRequest,
  optimizationRules?: OptimizationRulesRequest
): Promise<{
  generationResult: GenerateInvoiceResponse;
  optimizationResult?: OptimizeInvoiceResponse;
  validation: ValidationResultResponse;
}> => {
  // Generate the invoice
  const generationResult = await generateInvoice(previewId, request);
  
  // Apply optimization if rules provided
  let optimizationResult: OptimizeInvoiceResponse | undefined;
  if (optimizationRules) {
    optimizationResult = await optimizeInvoiceStructure(
      generationResult.new_preview_id,
      optimizationRules
    );
  }
  
  // Validate the final result
  const validation = await validateInvoiceStructure(generationResult.new_preview_id);
  
  return { generationResult, optimizationResult, validation };
};

// ============================================================================
// Export all functions as default object for easier importing
// ============================================================================

export default {
  // Invoice Preview functions
  createInvoicePreview,
  getInvoicePreview,
  getInvoicePreviewByNumber,
  listInvoicePreviews,
  modifyInvoicePreview,
  cancelInvoicePreview,
  getCalculationDetails,
  validatePreviewForQuickBooks,
  getApprovalHistory,
  
  // Approval Workflow functions
  submitForApproval,
  approveStep,
  rejectStep,
  escalateApproval,
  getWorkflowStatus,
  getPendingApprovalsByRole,
  getAllPendingApprovals,
  getDefaultWorkflowConfig,
  validateWorkflowConfig,
  
  // Invoice Generation functions
  generateInvoice,
  addLineItemToPreview,
  applyDiscountToPreview,
  applyTaxToPreview,
  optimizeInvoiceStructure,
  validateInvoiceStructure,
  getLineItems,
  getInvoiceTotals,
  getAvailableDiscountTypes,
  getAvailableTaxTypes,
  
  // Convenience functions
  getCompleteInvoicePreview,
  getPendingApprovalsWithPagination,
  bulkApproveInvoices,
  createInvoicePreviewWithValidation,
  createAndSubmitInvoice,
  generateOptimizedInvoice
};