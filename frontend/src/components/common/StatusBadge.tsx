import React from 'react';

// Status type definitions
export type InvoiceStatus = 
  | 'draft' 
  | 'pending_approval' 
  | 'approved' 
  | 'rejected' 
  | 'generated' 
  | 'sent' 
  | 'paid' 
  | 'overdue' 
  | 'cancelled';

export type ApprovalStatus = 
  | 'pending' 
  | 'approved' 
  | 'rejected' 
  | 'escalated' 
  | 'in_review';

export type HealthStatus = 
  | 'healthy' 
  | 'degraded' 
  | 'unhealthy' 
  | 'unknown';

export type SystemStatus = 
  | 'online' 
  | 'offline' 
  | 'maintenance' 
  | 'error';

export type StatusType = InvoiceStatus | ApprovalStatus | HealthStatus | SystemStatus;

interface StatusBadgeProps {
  status: StatusType;
  label?: string;
  size?: 'sm' | 'md' | 'lg';
  variant?: 'default' | 'outline' | 'solid';
  showIcon?: boolean;
  className?: string;
}

// Status configuration mapping
const statusConfig: Record<StatusType, {
  color: string;
  icon: string;
  defaultLabel: string;
}> = {
  // Invoice statuses
  draft: {
    color: 'gray',
    icon: '📝',
    defaultLabel: 'Draft'
  },
  pending_approval: {
    color: 'yellow',
    icon: '⏳',
    defaultLabel: 'Pending Approval'
  },
  approved: {
    color: 'green',
    icon: '✅',
    defaultLabel: 'Approved'
  },
  rejected: {
    color: 'red',
    icon: '❌',
    defaultLabel: 'Rejected'
  },
  generated: {
    color: 'blue',
    icon: '🔄',
    defaultLabel: 'Generated'
  },
  sent: {
    color: 'indigo',
    icon: '📤',
    defaultLabel: 'Sent'
  },
  paid: {
    color: 'green',
    icon: '💰',
    defaultLabel: 'Paid'
  },
  overdue: {
    color: 'red',
    icon: '⚠️',
    defaultLabel: 'Overdue'
  },
  cancelled: {
    color: 'gray',
    icon: '🚫',
    defaultLabel: 'Cancelled'
  },
  
  // Approval statuses
  pending: {
    color: 'yellow',
    icon: '⏳',
    defaultLabel: 'Pending'
  },
  escalated: {
    color: 'orange',
    icon: '⬆️',
    defaultLabel: 'Escalated'
  },
  in_review: {
    color: 'blue',
    icon: '👀',
    defaultLabel: 'In Review'
  },
  
  // Health statuses
  healthy: {
    color: 'green',
    icon: '💚',
    defaultLabel: 'Healthy'
  },
  degraded: {
    color: 'yellow',
    icon: '⚠️',
    defaultLabel: 'Degraded'
  },
  unhealthy: {
    color: 'red',
    icon: '💔',
    defaultLabel: 'Unhealthy'
  },
  unknown: {
    color: 'gray',
    icon: '❓',
    defaultLabel: 'Unknown'
  },
  
  // System statuses
  online: {
    color: 'green',
    icon: '🟢',
    defaultLabel: 'Online'
  },
  offline: {
    color: 'red',
    icon: '🔴',
    defaultLabel: 'Offline'
  },
  maintenance: {
    color: 'yellow',
    icon: '🔧',
    defaultLabel: 'Maintenance'
  },
  error: {
    color: 'red',
    icon: '💥',
    defaultLabel: 'Error'
  }
};

// Color variant classes
const colorClasses = {
  default: {
    gray: 'bg-gray-100 text-gray-800 border-gray-200',
    yellow: 'bg-yellow-100 text-yellow-800 border-yellow-200',
    green: 'bg-green-100 text-green-800 border-green-200',
    red: 'bg-red-100 text-red-800 border-red-200',
    blue: 'bg-blue-100 text-blue-800 border-blue-200',
    indigo: 'bg-indigo-100 text-indigo-800 border-indigo-200',
    orange: 'bg-orange-100 text-orange-800 border-orange-200'
  },
  outline: {
    gray: 'bg-white text-gray-700 border-gray-300',
    yellow: 'bg-white text-yellow-700 border-yellow-300',
    green: 'bg-white text-green-700 border-green-300',
    red: 'bg-white text-red-700 border-red-300',
    blue: 'bg-white text-blue-700 border-blue-300',
    indigo: 'bg-white text-indigo-700 border-indigo-300',
    orange: 'bg-white text-orange-700 border-orange-300'
  },
  solid: {
    gray: 'bg-gray-600 text-white border-gray-600',
    yellow: 'bg-yellow-500 text-white border-yellow-500',
    green: 'bg-green-600 text-white border-green-600',
    red: 'bg-red-600 text-white border-red-600',
    blue: 'bg-blue-600 text-white border-blue-600',
    indigo: 'bg-indigo-600 text-white border-indigo-600',
    orange: 'bg-orange-600 text-white border-orange-600'
  }
};

// Size classes
const sizeClasses = {
  sm: 'px-2 py-0.5 text-xs',
  md: 'px-2.5 py-1 text-sm',
  lg: 'px-3 py-1.5 text-base'
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  status,
  label,
  size = 'md',
  variant = 'default',
  showIcon = true,
  className = ''
}) => {
  const config = statusConfig[status];
  const displayLabel = label || config.defaultLabel;
  const colorClass = colorClasses[variant][config.color as keyof typeof colorClasses[typeof variant]];
  const sizeClass = sizeClasses[size];

  return (
    <span
      className={`
        inline-flex items-center justify-center
        rounded-full border font-medium
        ${colorClass}
        ${sizeClass}
        ${className}
      `.trim()}
      title={displayLabel}
    >
      {showIcon && (
        <span className="mr-1" role="img" aria-label={`${status} icon`}>
          {config.icon}
        </span>
      )}
      <span>{displayLabel}</span>
    </span>
  );
};

// Convenience components for specific status types
export const InvoiceStatusBadge: React.FC<Omit<StatusBadgeProps, 'status'> & { status: InvoiceStatus }> = (props) => (
  <StatusBadge {...props} />
);

export const ApprovalStatusBadge: React.FC<Omit<StatusBadgeProps, 'status'> & { status: ApprovalStatus }> = (props) => (
  <StatusBadge {...props} />
);

export const HealthStatusBadge: React.FC<Omit<StatusBadgeProps, 'status'> & { status: HealthStatus }> = (props) => (
  <StatusBadge {...props} />
);

export const SystemStatusBadge: React.FC<Omit<StatusBadgeProps, 'status'> & { status: SystemStatus }> = (props) => (
  <StatusBadge {...props} />
);

export default StatusBadge;