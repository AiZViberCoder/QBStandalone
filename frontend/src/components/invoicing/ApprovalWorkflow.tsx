import React, { useState } from 'react';
import { CheckCircleIcon, XCircleIcon, ExclamationTriangleIcon, ClockIcon, ArrowUpIcon, UserIcon, CalendarIcon } from '@heroicons/react/24/outline';
import { CheckCircleIcon as CheckCircleIconSolid, XCircleIcon as XCircleIconSolid } from '@heroicons/react/24/solid';

interface ApprovalHistoryItem {
  step: number;
  level: string;
  approver_role: string;
  action: 'approved' | 'rejected' | 'escalated';
  approved_by?: string;
  rejected_by?: string;
  escalated_by?: string;
  notes?: string;
  timestamp: string;
}

interface EscalationItem {
  escalated_by: string;
  escalation_reason: string;
  target_role?: string;
  timestamp: string;
}

interface ApprovalWorkflowProps {
  previewId: string;
  hasWorkflow: boolean;
  status?: string;
  currentStep?: number;
  currentLevel?: string;
  currentApproverRole?: string;
  approvalHistory: ApprovalHistoryItem[];
  escalations: EscalationItem[];
  submittedBy?: string;
  submittedAt?: string;
  onApprove?: (notes?: string) => Promise<void>;
  onReject?: (notes?: string) => Promise<void>;
  onEscalate?: (reason: string, targetRole?: string) => Promise<void>;
  userRole?: string;
  isLoading?: boolean;
}

const ApprovalWorkflow: React.FC<ApprovalWorkflowProps> = ({
  previewId,
  hasWorkflow,
  status,
  currentStep,
  currentLevel,
  currentApproverRole,
  approvalHistory,
  escalations,
  submittedBy,
  submittedAt,
  onApprove,
  onReject,
  onEscalate,
  userRole,
  isLoading = false
}) => {
  const [showActionModal, setShowActionModal] = useState<'approve' | 'reject' | 'escalate' | null>(null);
  const [actionNotes, setActionNotes] = useState('');
  const [escalationReason, setEscalationReason] = useState('');
  const [escalationTargetRole, setEscalationTargetRole] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const getStatusColor = (status?: string) => {
    switch (status) {
      case 'approved':
        return 'text-green-600 bg-green-50 border-green-200';
      case 'rejected':
        return 'text-red-600 bg-red-50 border-red-200';
      case 'pending':
        return 'text-yellow-600 bg-yellow-50 border-yellow-200';
      case 'escalated':
        return 'text-orange-600 bg-orange-50 border-orange-200';
      default:
        return 'text-gray-600 bg-gray-50 border-gray-200';
    }
  };

  const getActionIcon = (action: string) => {
    switch (action) {
      case 'approved':
        return <CheckCircleIconSolid className="h-5 w-5 text-green-500" />;
      case 'rejected':
        return <XCircleIconSolid className="h-5 w-5 text-red-500" />;
      case 'escalated':
        return <ArrowUpIcon className="h-5 w-5 text-orange-500" />;
      default:
        return <ClockIcon className="h-5 w-5 text-gray-400" />;
    }
  };

  const formatDateTime = (dateString: string) => {
    return new Date(dateString).toLocaleString();
  };

  const canUserApprove = () => {
    return userRole === currentApproverRole && status === 'pending';
  };

  const handleAction = async (action: 'approve' | 'reject' | 'escalate') => {
    if (!onApprove || !onReject || !onEscalate) return;

    setIsSubmitting(true);
    try {
      switch (action) {
        case 'approve':
          await onApprove(actionNotes || undefined);
          break;
        case 'reject':
          await onReject(actionNotes || undefined);
          break;
        case 'escalate':
          await onEscalate(escalationReason, escalationTargetRole || undefined);
          break;
      }
      setShowActionModal(null);
      setActionNotes('');
      setEscalationReason('');
      setEscalationTargetRole('');
    } catch (error) {
      console.error(`Error ${action}ing:`, error);
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!hasWorkflow) {
    return (
      <div className="bg-gray-50 border border-gray-200 rounded-lg p-6">
        <div className="text-center">
          <ClockIcon className="mx-auto h-12 w-12 text-gray-400" />
          <h3 className="mt-2 text-sm font-medium text-gray-900">No Approval Workflow</h3>
          <p className="mt-1 text-sm text-gray-500">
            This invoice preview has not been submitted for approval.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Workflow Status Header */}
      <div className="bg-white border border-gray-200 rounded-lg p-6">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-lg font-medium text-gray-900">Approval Workflow</h3>
            <p className="mt-1 text-sm text-gray-500">
              Invoice Preview ID: {previewId}
            </p>
          </div>
          <div className={`px-3 py-1 rounded-full text-sm font-medium border ${getStatusColor(status)}`}>
            {status?.charAt(0).toUpperCase() + status?.slice(1) || 'Unknown'}
          </div>
        </div>

        {submittedBy && submittedAt && (
          <div className="mt-4 flex items-center text-sm text-gray-500">
            <UserIcon className="h-4 w-4 mr-2" />
            Submitted by {submittedBy}
            <CalendarIcon className="h-4 w-4 ml-4 mr-2" />
            {formatDateTime(submittedAt)}
          </div>
        )}
      </div>

      {/* Current Step */}
      {status === 'pending' && currentStep !== undefined && currentLevel && currentApproverRole && (
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-6">
          <div className="flex items-center">
            <ClockIcon className="h-6 w-6 text-yellow-600 mr-3" />
            <div>
              <h4 className="text-sm font-medium text-yellow-800">
                Pending Approval - Step {currentStep}
              </h4>
              <p className="text-sm text-yellow-700">
                Level: {currentLevel} | Awaiting: {currentApproverRole}
              </p>
            </div>
          </div>

          {/* Action Buttons */}
          {canUserApprove() && (
            <div className="mt-4 flex space-x-3">
              <button
                onClick={() => setShowActionModal('approve')}
                disabled={isLoading || isSubmitting}
                className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-green-600 hover:bg-green-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500 disabled:opacity-50"
              >
                <CheckCircleIcon className="h-4 w-4 mr-2" />
                Approve
              </button>
              <button
                onClick={() => setShowActionModal('reject')}
                disabled={isLoading || isSubmitting}
                className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-red-600 hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500 disabled:opacity-50"
              >
                <XCircleIcon className="h-4 w-4 mr-2" />
                Reject
              </button>
              <button
                onClick={() => setShowActionModal('escalate')}
                disabled={isLoading || isSubmitting}
                className="inline-flex items-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
              >
                <ArrowUpIcon className="h-4 w-4 mr-2" />
                Escalate
              </button>
            </div>
          )}
        </div>
      )}

      {/* Approval History */}
      <div className="bg-white border border-gray-200 rounded-lg p-6">
        <h4 className="text-lg font-medium text-gray-900 mb-4">Approval History</h4>
        
        {approvalHistory.length === 0 ? (
          <p className="text-sm text-gray-500">No approval actions yet.</p>
        ) : (
          <div className="space-y-4">
            {approvalHistory.map((item, index) => (
              <div key={index} className="flex items-start space-x-3 p-4 bg-gray-50 rounded-lg">
                <div className="flex-shrink-0">
                  {getActionIcon(item.action)}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-medium text-gray-900">
                      Step {item.step} - {item.level}
                    </p>
                    <p className="text-sm text-gray-500">
                      {formatDateTime(item.timestamp)}
                    </p>
                  </div>
                  <p className="text-sm text-gray-600">
                    {item.action === 'approved' && item.approved_by && `Approved by ${item.approved_by}`}
                    {item.action === 'rejected' && item.rejected_by && `Rejected by ${item.rejected_by}`}
                    {item.action === 'escalated' && item.escalated_by && `Escalated by ${item.escalated_by}`}
                    {' '}({item.approver_role})
                  </p>
                  {item.notes && (
                    <p className="mt-1 text-sm text-gray-500 italic">
                      "{item.notes}"
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Escalations */}
      {escalations.length > 0 && (
        <div className="bg-white border border-gray-200 rounded-lg p-6">
          <h4 className="text-lg font-medium text-gray-900 mb-4">Escalations</h4>
          <div className="space-y-4">
            {escalations.map((escalation, index) => (
              <div key={index} className="flex items-start space-x-3 p-4 bg-orange-50 rounded-lg">
                <ExclamationTriangleIcon className="h-5 w-5 text-orange-500 flex-shrink-0 mt-0.5" />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-medium text-gray-900">
                      Escalated by {escalation.escalated_by}
                    </p>
                    <p className="text-sm text-gray-500">
                      {formatDateTime(escalation.timestamp)}
                    </p>
                  </div>
                  <p className="text-sm text-gray-600">
                    Reason: {escalation.escalation_reason}
                  </p>
                  {escalation.target_role && (
                    <p className="text-sm text-gray-600">
                      Target Role: {escalation.target_role}
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Action Modals */}
      {showActionModal && (
        <div className="fixed inset-0 bg-gray-600 bg-opacity-50 overflow-y-auto h-full w-full z-50">
          <div className="relative top-20 mx-auto p-5 border w-96 shadow-lg rounded-md bg-white">
            <div className="mt-3">
              <h3 className="text-lg font-medium text-gray-900 mb-4">
                {showActionModal === 'approve' && 'Approve Invoice'}
                {showActionModal === 'reject' && 'Reject Invoice'}
                {showActionModal === 'escalate' && 'Escalate Approval'}
              </h3>

              {showActionModal === 'escalate' ? (
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Escalation Reason *
                    </label>
                    <textarea
                      value={escalationReason}
                      onChange={(e) => setEscalationReason(e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      rows={3}
                      placeholder="Explain why this needs to be escalated..."
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Target Role (optional)
                    </label>
                    <input
                      type="text"
                      value={escalationTargetRole}
                      onChange={(e) => setEscalationTargetRole(e.target.value)}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      placeholder="e.g., senior_manager, director"
                    />
                  </div>
                </div>
              ) : (
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Notes (optional)
                  </label>
                  <textarea
                    value={actionNotes}
                    onChange={(e) => setActionNotes(e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    rows={3}
                    placeholder="Add any comments about your decision..."
                  />
                </div>
              )}

              <div className="flex justify-end space-x-3 mt-6">
                <button
                  onClick={() => setShowActionModal(null)}
                  disabled={isSubmitting}
                  className="px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
                >
                  Cancel
                </button>
                <button
                  onClick={() => handleAction(showActionModal)}
                  disabled={isSubmitting || (showActionModal === 'escalate' && !escalationReason.trim())}
                  className={`px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white focus:outline-none focus:ring-2 focus:ring-offset-2 disabled:opacity-50 ${
                    showActionModal === 'approve'
                      ? 'bg-green-600 hover:bg-green-700 focus:ring-green-500'
                      : showActionModal === 'reject'
                      ? 'bg-red-600 hover:bg-red-700 focus:ring-red-500'
                      : 'bg-orange-600 hover:bg-orange-700 focus:ring-orange-500'
                  }`}
                >
                  {isSubmitting ? 'Processing...' : showActionModal.charAt(0).toUpperCase() + showActionModal.slice(1)}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ApprovalWorkflow;