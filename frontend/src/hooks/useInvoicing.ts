/**
 * Custom React Query hooks for invoicing operations
 * 
 * This module provides React Query hooks for all invoicing operations including:
 * - Invoice Preview management (queries and mutations)
 * - Approval Workflow operations
 * - Invoice Generation and optimization
 * - Caching, loading states, and error handling
 */

import { 
  useQuery, 
  useMutation, 
  useQueryClient, 
  UseQueryOptions, 
  UseMutationOptions,
  UseInfiniteQueryOptions,
  useInfiniteQuery
} from '@tanstack/react-query';
import { toast } from 'react-hot-toast';

import * as invoicingApi from '../api/invoicing';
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
} from '../api/types';

// ============================================================================
// Query Keys for React Query caching
// ============================================================================

export const invoicingKeys = {
  all: ['invoicing'] as const,
  
  // Invoice Preview keys
  previews: () => [...invoicingKeys.all, 'previews'] as const,
  previewsList: (params?: InvoicePreviewListParams) => 
    [...invoicingKeys.previews(), 'list', params] as const,
  preview: (id: string) => [...invoicingKeys.previews(), 'detail', id] as const,
  previewByNumber: (number: string) => 
    [...invoicingKeys.previews(), 'number', number] as const,
  previewCalculations: (id: string) => 
    [...invoicingKeys.preview(id), 'calculations'] as const,
  previewValidation: (id: string) => 
    [...invoicingKeys.preview(id), 'validation'] as const,
  previewApprovalHistory: (id: string) => 
    [...invoicingKeys.preview(id), 'approval-history'] as const,
  previewComplete: (id: string) => 
    [...invoicingKeys.preview(id), 'complete'] as const,
  
  // Approval Workflow keys
  approvals: () => [...invoicingKeys.all, 'approvals'] as const,
  workflowStatus: (previewId: string) => 
    [...invoicingKeys.approvals(), 'status', previewId] as const,
  pendingApprovals: () => [...invoicingKeys.approvals(), 'pending'] as const,
  pendingApprovalsByRole: (role: string) => 
    [...invoicingKeys.pendingApprovals(), 'role', role] as const,
  workflowConfig: () => [...invoicingKeys.approvals(), 'config'] as const,
  
  // Invoice Generation keys
  generation: () => [...invoicingKeys.all, 'generation'] as const,
  lineItems: (previewId: string) => 
    [...invoicingKeys.generation(), 'line-items', previewId] as const,
  invoiceTotals: (previewId: string) => 
    [...invoicingKeys.generation(), 'totals', previewId] as const,
  discountTypes: () => [...invoicingKeys.generation(), 'discount-types'] as const,
  taxTypes: () => [...invoicingKeys.generation(), 'tax-types'] as const,
} as const;

// ============================================================================
// Invoice Preview Hooks
// ============================================================================

/**
 * Hook to fetch a single invoice preview by ID
 */
export const useInvoicePreview = (
  previewId: string,
  options?: Omit<UseQueryOptions<InvoicePreviewResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.preview(previewId),
    queryFn: () => invoicingApi.getInvoicePreview(previewId),
    enabled: !!previewId,
    staleTime: 5 * 60 * 1000, // 5 minutes
    ...options,
  });
};

/**
 * Hook to fetch an invoice preview by invoice number
 */
export const useInvoicePreviewByNumber = (
  invoiceNumber: string,
  options?: Omit<UseQueryOptions<InvoicePreviewResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.previewByNumber(invoiceNumber),
    queryFn: () => invoicingApi.getInvoicePreviewByNumber(invoiceNumber),
    enabled: !!invoiceNumber,
    staleTime: 5 * 60 * 1000,
    ...options,
  });
};

/**
 * Hook to fetch a list of invoice previews with pagination
 */
export const useInvoicePreviews = (
  params?: InvoicePreviewListParams,
  options?: Omit<UseQueryOptions<InvoicePreviewListResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.previewsList(params),
    queryFn: () => invoicingApi.listInvoicePreviews(params),
    staleTime: 2 * 60 * 1000, // 2 minutes
    ...options,
  });
};

/**
 * Hook to fetch invoice previews with infinite scrolling
 */
export const useInfiniteInvoicePreviews = (
  baseParams?: Omit<InvoicePreviewListParams, 'page'>,
  options?: Omit<UseInfiniteQueryOptions<InvoicePreviewListResponse>, 'queryKey' | 'queryFn' | 'getNextPageParam'>
) => {
  return useInfiniteQuery({
    queryKey: invoicingKeys.previewsList(baseParams),
    queryFn: ({ pageParam = 1 }) => 
      invoicingApi.listInvoicePreviews({ ...baseParams, page: pageParam }),
    getNextPageParam: (lastPage) => {
      if (lastPage.has_next) {
        return lastPage.page + 1;
      }
      return undefined;
    },
    staleTime: 2 * 60 * 1000,
    ...options,
  });
};

/**
 * Hook to fetch calculation details for an invoice preview
 */
export const useInvoiceCalculations = (
  previewId: string,
  options?: Omit<UseQueryOptions<CalculationDetailsResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.previewCalculations(previewId),
    queryFn: () => invoicingApi.getCalculationDetails(previewId),
    enabled: !!previewId,
    staleTime: 10 * 60 * 1000, // 10 minutes
    ...options,
  });
};

/**
 * Hook to fetch validation status for an invoice preview
 */
export const useInvoiceValidation = (
  previewId: string,
  options?: Omit<UseQueryOptions<ValidationResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.previewValidation(previewId),
    queryFn: () => invoicingApi.validatePreviewForQuickBooks(previewId),
    enabled: !!previewId,
    staleTime: 5 * 60 * 1000,
    ...options,
  });
};

/**
 * Hook to fetch approval history for an invoice preview
 */
export const useApprovalHistory = (
  previewId: string,
  options?: Omit<UseQueryOptions<ApprovalHistoryResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.previewApprovalHistory(previewId),
    queryFn: () => invoicingApi.getApprovalHistory(previewId),
    enabled: !!previewId,
    staleTime: 2 * 60 * 1000,
    ...options,
  });
};

/**
 * Hook to fetch complete invoice preview data (preview + workflow + calculations)
 */
export const useCompleteInvoicePreview = (
  previewId: string,
  options?: Omit<UseQueryOptions<{
    preview: InvoicePreviewResponse;
    workflowStatus: WorkflowStatusResponse;
    calculationDetails: CalculationDetailsResponse;
  }>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.previewComplete(previewId),
    queryFn: () => invoicingApi.getCompleteInvoicePreview(previewId),
    enabled: !!previewId,
    staleTime: 5 * 60 * 1000,
    ...options,
  });
};

// ============================================================================
// Invoice Preview Mutations
// ============================================================================

/**
 * Hook to create a new invoice preview
 */
export const useCreateInvoicePreview = (
  options?: UseMutationOptions<InvoicePreviewResponse, Error, InvoicePreviewCreateRequest>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: invoicingApi.createInvoicePreview,
    onSuccess: (data) => {
      // Invalidate and refetch preview lists
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previews() });
      
      // Set the new preview in cache
      queryClient.setQueryData(invoicingKeys.preview(data.preview_id), data);
      
      toast.success('Invoice preview created successfully');
    },
    onError: (error) => {
      toast.error(`Failed to create invoice preview: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to create invoice preview with validation
 */
export const useCreateInvoicePreviewWithValidation = (
  options?: UseMutationOptions<{
    preview: InvoicePreviewResponse;
    validation: ValidationResponse;
  }, Error, InvoicePreviewCreateRequest>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: invoicingApi.createInvoicePreviewWithValidation,
    onSuccess: (data) => {
      // Invalidate and refetch preview lists
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previews() });
      
      // Set the new preview and validation in cache
      queryClient.setQueryData(invoicingKeys.preview(data.preview.preview_id), data.preview);
      queryClient.setQueryData(invoicingKeys.previewValidation(data.preview.preview_id), data.validation);
      
      toast.success('Invoice preview created and validated successfully');
    },
    onError: (error) => {
      toast.error(`Failed to create invoice preview: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to modify an invoice preview
 */
export const useModifyInvoicePreview = (
  options?: UseMutationOptions<InvoicePreviewResponse, Error, {
    previewId: string;
    request: InvoicePreviewModifyRequest;
    modifiedBy: string;
    notes?: string;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request, modifiedBy, notes }) =>
      invoicingApi.modifyInvoicePreview(previewId, request, modifiedBy, notes),
    onSuccess: (data, variables) => {
      // Update the preview in cache
      queryClient.setQueryData(invoicingKeys.preview(variables.previewId), data);
      
      // Invalidate related queries
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previewCalculations(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previewValidation(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previews() });
      
      toast.success('Invoice preview updated successfully');
    },
    onError: (error) => {
      toast.error(`Failed to update invoice preview: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to cancel an invoice preview
 */
export const useCancelInvoicePreview = (
  options?: UseMutationOptions<InvoicePreviewResponse, Error, {
    previewId: string;
    cancelledBy: string;
    notes?: string;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, cancelledBy, notes }) =>
      invoicingApi.cancelInvoicePreview(previewId, cancelledBy, notes),
    onSuccess: (data, variables) => {
      // Update the preview in cache
      queryClient.setQueryData(invoicingKeys.preview(variables.previewId), data);
      
      // Invalidate preview lists
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previews() });
      
      toast.success('Invoice preview cancelled successfully');
    },
    onError: (error) => {
      toast.error(`Failed to cancel invoice preview: ${error.message}`);
    },
    ...options,
  });
};

// ============================================================================
// Approval Workflow Hooks
// ============================================================================

/**
 * Hook to fetch workflow status for an invoice preview
 */
export const useWorkflowStatus = (
  previewId: string,
  options?: Omit<UseQueryOptions<WorkflowStatusResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.workflowStatus(previewId),
    queryFn: () => invoicingApi.getWorkflowStatus(previewId),
    enabled: !!previewId,
    staleTime: 1 * 60 * 1000, // 1 minute
    ...options,
  });
};

/**
 * Hook to fetch pending approvals for all roles
 */
export const usePendingApprovals = (
  options?: Omit<UseQueryOptions<PendingApprovalListResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.pendingApprovals(),
    queryFn: invoicingApi.getAllPendingApprovals,
    staleTime: 30 * 1000, // 30 seconds
    refetchInterval: 60 * 1000, // Refetch every minute
    ...options,
  });
};

/**
 * Hook to fetch pending approvals for a specific role
 */
export const usePendingApprovalsByRole = (
  approverRole: string,
  options?: Omit<UseQueryOptions<PendingApprovalListResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.pendingApprovalsByRole(approverRole),
    queryFn: () => invoicingApi.getPendingApprovalsByRole(approverRole),
    enabled: !!approverRole,
    staleTime: 30 * 1000,
    refetchInterval: 60 * 1000,
    ...options,
  });
};

/**
 * Hook to fetch pending approvals with pagination
 */
export const usePendingApprovalsWithPagination = (
  params?: PendingApprovalParams,
  options?: Omit<UseQueryOptions<PaginatedResponse<PendingApprovalResponse>>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: [...invoicingKeys.pendingApprovals(), 'paginated', params],
    queryFn: () => invoicingApi.getPendingApprovalsWithPagination(params),
    staleTime: 30 * 1000,
    refetchInterval: 60 * 1000,
    ...options,
  });
};

/**
 * Hook to fetch default workflow configuration
 */
export const useDefaultWorkflowConfig = (
  options?: Omit<UseQueryOptions<WorkflowConfigResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.workflowConfig(),
    queryFn: invoicingApi.getDefaultWorkflowConfig,
    staleTime: 30 * 60 * 1000, // 30 minutes
    ...options,
  });
};

// ============================================================================
// Approval Workflow Mutations
// ============================================================================

/**
 * Hook to submit an invoice for approval
 */
export const useSubmitForApproval = (
  options?: UseMutationOptions<ApiResponse, Error, {
    previewId: string;
    request: SubmitForApprovalRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request }) =>
      invoicingApi.submitForApproval(previewId, request),
    onSuccess: (data, variables) => {
      // Invalidate workflow status and pending approvals
      queryClient.invalidateQueries({ queryKey: invoicingKeys.workflowStatus(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.pendingApprovals() });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(variables.previewId) });
      
      toast.success('Invoice submitted for approval successfully');
    },
    onError: (error) => {
      toast.error(`Failed to submit for approval: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to approve an invoice step
 */
export const useApproveStep = (
  options?: UseMutationOptions<ApiResponse, Error, {
    previewId: string;
    request: ApprovalActionRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request }) =>
      invoicingApi.approveStep(previewId, request),
    onSuccess: (data, variables) => {
      // Invalidate related queries
      queryClient.invalidateQueries({ queryKey: invoicingKeys.workflowStatus(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.pendingApprovals() });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previewApprovalHistory(variables.previewId) });
      
      toast.success('Invoice step approved successfully');
    },
    onError: (error) => {
      toast.error(`Failed to approve step: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to reject an invoice step
 */
export const useRejectStep = (
  options?: UseMutationOptions<ApiResponse, Error, {
    previewId: string;
    request: ApprovalActionRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request }) =>
      invoicingApi.rejectStep(previewId, request),
    onSuccess: (data, variables) => {
      // Invalidate related queries
      queryClient.invalidateQueries({ queryKey: invoicingKeys.workflowStatus(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.pendingApprovals() });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previewApprovalHistory(variables.previewId) });
      
      toast.success('Invoice step rejected successfully');
    },
    onError: (error) => {
      toast.error(`Failed to reject step: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to escalate an approval
 */
export const useEscalateApproval = (
  options?: UseMutationOptions<ApiResponse, Error, {
    previewId: string;
    request: EscalationRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request }) =>
      invoicingApi.escalateApproval(previewId, request),
    onSuccess: (data, variables) => {
      // Invalidate related queries
      queryClient.invalidateQueries({ queryKey: invoicingKeys.workflowStatus(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.pendingApprovals() });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previewApprovalHistory(variables.previewId) });
      
      toast.success('Approval escalated successfully');
    },
    onError: (error) => {
      toast.error(`Failed to escalate approval: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to bulk approve multiple invoices
 */
export const useBulkApproveInvoices = (
  options?: UseMutationOptions<Array<{ previewId: string; success: boolean; error?: string }>, Error, Array<{
    previewId: string;
    approvedBy: string;
    approverRole: string;
    notes?: string;
  }>>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: invoicingApi.bulkApproveInvoices,
    onSuccess: (results) => {
      // Invalidate all approval-related queries
      queryClient.invalidateQueries({ queryKey: invoicingKeys.pendingApprovals() });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previews() });
      
      // Invalidate individual preview queries for successful approvals
      results.forEach(result => {
        if (result.success) {
          queryClient.invalidateQueries({ queryKey: invoicingKeys.workflowStatus(result.previewId) });
          queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(result.previewId) });
        }
      });
      
      const successCount = results.filter(r => r.success).length;
      const failureCount = results.filter(r => !r.success).length;
      
      if (successCount > 0) {
        toast.success(`${successCount} invoice(s) approved successfully`);
      }
      if (failureCount > 0) {
        toast.error(`${failureCount} invoice(s) failed to approve`);
      }
    },
    onError: (error) => {
      toast.error(`Bulk approval failed: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to validate workflow configuration
 */
export const useValidateWorkflowConfig = (
  options?: UseMutationOptions<WorkflowValidationResponse, Error, ApprovalWorkflowConfigRequest>
) => {
  return useMutation({
    mutationFn: invoicingApi.validateWorkflowConfig,
    onError: (error) => {
      toast.error(`Workflow validation failed: ${error.message}`);
    },
    ...options,
  });
};

// ============================================================================
// Invoice Generation Hooks
// ============================================================================

/**
 * Hook to fetch line items for an invoice preview
 */
export const useLineItems = (
  previewId: string,
  options?: Omit<UseQueryOptions<LineItemsResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.lineItems(previewId),
    queryFn: () => invoicingApi.getLineItems(previewId),
    enabled: !!previewId,
    staleTime: 5 * 60 * 1000,
    ...options,
  });
};

/**
 * Hook to fetch invoice totals
 */
export const useInvoiceTotals = (
  previewId: string,
  options?: Omit<UseQueryOptions<InvoiceTotalsResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.invoiceTotals(previewId),
    queryFn: () => invoicingApi.getInvoiceTotals(previewId),
    enabled: !!previewId,
    staleTime: 5 * 60 * 1000,
    ...options,
  });
};

/**
 * Hook to fetch available discount types
 */
export const useDiscountTypes = (
  options?: Omit<UseQueryOptions<DiscountTypesResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.discountTypes(),
    queryFn: invoicingApi.getAvailableDiscountTypes,
    staleTime: 60 * 60 * 1000, // 1 hour
    ...options,
  });
};

/**
 * Hook to fetch available tax types
 */
export const useTaxTypes = (
  options?: Omit<UseQueryOptions<TaxTypesResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: invoicingKeys.taxTypes(),
    queryFn: invoicingApi.getAvailableTaxTypes,
    staleTime: 60 * 60 * 1000, // 1 hour
    ...options,
  });
};

// ============================================================================
// Invoice Generation Mutations
// ============================================================================

/**
 * Hook to generate an invoice from a preview
 */
export const useGenerateInvoice = (
  options?: UseMutationOptions<GenerateInvoiceResponse, Error, {
    previewId: string;
    request: GenerateInvoiceRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request }) =>
      invoicingApi.generateInvoice(previewId, request),
    onSuccess: (data, variables) => {
      // Invalidate preview lists and update the original preview
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previews() });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(variables.previewId) });
      
      // Set the new generated preview in cache if available
      if (data.new_preview_id) {
        queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(data.new_preview_id) });
      }
      
      toast.success('Invoice generated successfully');
    },
    onError: (error) => {
      toast.error(`Failed to generate invoice: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to generate optimized invoice with all enhancements
 */
export const useGenerateOptimizedInvoice = (
  options?: UseMutationOptions<{
    generationResult: GenerateInvoiceResponse;
    optimizationResult?: OptimizeInvoiceResponse;
    validation: ValidationResultResponse;
  }, Error, {
    previewId: string;
    request: GenerateInvoiceRequest;
    optimizationRules?: OptimizationRulesRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request, optimizationRules }) =>
      invoicingApi.generateOptimizedInvoice(previewId, request, optimizationRules),
    onSuccess: (data, variables) => {
      // Invalidate preview lists and update the original preview
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previews() });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(variables.previewId) });
      
      // Set the new generated preview in cache if available
      if (data.generationResult.new_preview_id) {
        queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(data.generationResult.new_preview_id) });
      }
      
      toast.success('Optimized invoice generated successfully');
    },
    onError: (error) => {
      toast.error(`Failed to generate optimized invoice: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to add a line item to an invoice preview
 */
export const useAddLineItem = (
  options?: UseMutationOptions<AddLineItemResponse, Error, {
    previewId: string;
    request: AddLineItemRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request }) =>
      invoicingApi.addLineItemToPreview(previewId, request),
    onSuccess: (data, variables) => {
      // Invalidate related queries
      queryClient.invalidateQueries({ queryKey: invoicingKeys.lineItems(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.invoiceTotals(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previewCalculations(variables.previewId) });
      
      toast.success('Line item added successfully');
    },
    onError: (error) => {
      toast.error(`Failed to add line item: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to apply a discount to an invoice preview
 */
export const useApplyDiscount = (
  options?: UseMutationOptions<ApplyDiscountResponse, Error, {
    previewId: string;
    request: ApplyDiscountRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request }) =>
      invoicingApi.applyDiscountToPreview(previewId, request),
    onSuccess: (data, variables) => {
      // Invalidate related queries
      queryClient.invalidateQueries({ queryKey: invoicingKeys.invoiceTotals(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previewCalculations(variables.previewId) });
      
      toast.success('Discount applied successfully');
    },
    onError: (error) => {
      toast.error(`Failed to apply discount: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to apply a tax to an invoice preview
 */
export const useApplyTax = (
  options?: UseMutationOptions<ApplyTaxResponse, Error, {
    previewId: string;
    request: ApplyTaxRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request }) =>
      invoicingApi.applyTaxToPreview(previewId, request),
    onSuccess: (data, variables) => {
      // Invalidate related queries
      queryClient.invalidateQueries({ queryKey: invoicingKeys.invoiceTotals(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previewCalculations(variables.previewId) });
      
      toast.success('Tax applied successfully');
    },
    onError: (error) => {
      toast.error(`Failed to apply tax: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to optimize invoice structure
 */
export const useOptimizeInvoice = (
  options?: UseMutationOptions<OptimizeInvoiceResponse, Error, {
    previewId: string;
    request: OptimizationRulesRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, request }) =>
      invoicingApi.optimizeInvoiceStructure(previewId, request),
    onSuccess: (data, variables) => {
      // Invalidate all related queries
      queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.lineItems(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.invoiceTotals(variables.previewId) });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previewCalculations(variables.previewId) });
      
      toast.success('Invoice optimized successfully');
    },
    onError: (error) => {
      toast.error(`Failed to optimize invoice: ${error.message}`);
    },
    ...options,
  });
};

/**
 * Hook to validate invoice structure
 */
export const useValidateInvoiceStructure = (
  previewId: string,
  options?: Omit<UseQueryOptions<ValidationResultResponse>, 'queryKey' | 'queryFn'>
) => {
  return useQuery({
    queryKey: [...invoicingKeys.generation(), 'validation', previewId],
    queryFn: () => invoicingApi.validateInvoiceStructure(previewId),
    enabled: !!previewId,
    staleTime: 2 * 60 * 1000,
    ...options,
  });
};

// ============================================================================
// Composite Hooks for Complex Operations
// ============================================================================

/**
 * Hook to create and submit an invoice in one operation
 */
export const useCreateAndSubmitInvoice = (
  options?: UseMutationOptions<{
    preview: InvoicePreviewResponse;
    submissionResult: ApiResponse;
    workflowStatus: WorkflowStatusResponse;
  }, Error, {
    createRequest: InvoicePreviewCreateRequest;
    submitRequest: SubmitForApprovalRequest;
  }>
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ createRequest, submitRequest }) =>
      invoicingApi.createAndSubmitInvoice(createRequest, submitRequest),
    onSuccess: (data) => {
      // Invalidate all relevant queries
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previews() });
      queryClient.invalidateQueries({ queryKey: invoicingKeys.pendingApprovals() });
      
      // Set the new data in cache
      queryClient.setQueryData(invoicingKeys.preview(data.preview.preview_id), data.preview);
      queryClient.setQueryData(invoicingKeys.workflowStatus(data.preview.preview_id), data.workflowStatus);
      
      toast.success('Invoice created and submitted for approval successfully');
    },
    onError: (error) => {
      toast.error(`Failed to create and submit invoice: ${error.message}`);
    },
    ...options,
  });
};

// ============================================================================
// Utility Hooks
// ============================================================================

/**
 * Hook to invalidate all invoicing-related queries
 */
export const useInvalidateInvoicingQueries = () => {
  const queryClient = useQueryClient();

  return {
    invalidateAll: () => {
      queryClient.invalidateQueries({ queryKey: invoicingKeys.all });
    },
    invalidatePreviews: () => {
      queryClient.invalidateQueries({ queryKey: invoicingKeys.previews() });
    },
    invalidateApprovals: () => {
      queryClient.invalidateQueries({ queryKey: invoicingKeys.approvals() });
    },
    invalidateGeneration: () => {
      queryClient.invalidateQueries({ queryKey: invoicingKeys.generation() });
    },
    invalidatePreview: (previewId: string) => {
      queryClient.invalidateQueries({ queryKey: invoicingKeys.preview(previewId) });
    },
  };
};

/**
 * Hook to prefetch invoice preview data
 */
export const usePrefetchInvoicePreview = () => {
  const queryClient = useQueryClient();

  return {
    prefetchPreview: (previewId: string) => {
      queryClient.prefetchQuery({
        queryKey: invoicingKeys.preview(previewId),
        queryFn: () => invoicingApi.getInvoicePreview(previewId),
        staleTime: 5 * 60 * 1000,
      });
    },
    prefetchCompletePreview: (previewId: string) => {
      queryClient.prefetchQuery({
        queryKey: invoicingKeys.previewComplete(previewId),
        queryFn: () => invoicingApi.getCompleteInvoicePreview(previewId),
        staleTime: 5 * 60 * 1000,
      });
    },
  };
};

// ============================================================================
// Export all hooks
// ============================================================================

export {
  // Query keys
  invoicingKeys,
  
  // Invoice Preview hooks
  useInvoicePreview,
  useInvoicePreviewByNumber,
  useInvoicePreviews,
  useInfiniteInvoicePreviews,
  useInvoiceCalculations,
  useInvoiceValidation,
  useApprovalHistory,
  useCompleteInvoicePreview,
  
  // Invoice Preview mutations
  useCreateInvoicePreview,
  useCreateInvoicePreviewWithValidation,
  useModifyInvoicePreview,
  useCancelInvoicePreview,
  
  // Approval Workflow hooks
  useWorkflowStatus,
  usePendingApprovals,
  usePendingApprovalsByRole,
  usePendingApprovalsWithPagination,
  useDefaultWorkflowConfig,
  
  // Approval Workflow mutations
  useSubmitForApproval,
  useApproveStep,
  useRejectStep,
  useEscalateApproval,
  useBulkApproveInvoices,
  useValidateWorkflowConfig,
  
  // Invoice Generation hooks
  useLineItems,
  useInvoiceTotals,
  useDiscountTypes,
  useTaxTypes,
  useValidateInvoiceStructure,
  
  // Invoice Generation mutations
  useGenerateInvoice,
  useGenerateOptimizedInvoice,
  useAddLineItem,
  useApplyDiscount,
  useApplyTax,
  useOptimizeInvoice,
  
  // Composite hooks
  useCreateAndSubmitInvoice,
  
  // Utility hooks
  useInvalidateInvoicingQueries,
  usePrefetchInvoicePreview,
};