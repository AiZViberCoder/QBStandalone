/**
 * Utility functions for formatting currency, dates, numbers, and other data display formatting
 * used throughout the QBStandalone application.
 */

// ============================================================================
// CURRENCY FORMATTING
// ============================================================================

/**
 * Format a number as currency with proper locale and currency code
 */
export const formatCurrency = (
  amount: number | string,
  currency: string = 'USD',
  locale: string = 'en-US',
  options: Intl.NumberFormatOptions = {}
): string => {
  const numericAmount = typeof amount === 'string' ? parseFloat(amount) : amount;
  
  if (isNaN(numericAmount)) {
    return `${getCurrencySymbol(currency)}0.00`;
  }

  return new Intl.NumberFormat(locale, {
    style: 'currency',
    currency: currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
    ...options,
  }).format(numericAmount);
};

/**
 * Format currency for compact display (e.g., $1.2K, $1.5M)
 */
export const formatCurrencyCompact = (
  amount: number | string,
  currency: string = 'USD',
  locale: string = 'en-US'
): string => {
  const numericAmount = typeof amount === 'string' ? parseFloat(amount) : amount;
  
  if (isNaN(numericAmount)) {
    return `${getCurrencySymbol(currency)}0`;
  }

  return new Intl.NumberFormat(locale, {
    style: 'currency',
    currency: currency,
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(numericAmount);
};

/**
 * Get currency symbol for a given currency code
 */
export const getCurrencySymbol = (currency: string): string => {
  const symbols: Record<string, string> = {
    USD: '$',
    EUR: '€',
    GBP: '£',
    JPY: '¥',
    CAD: 'C$',
    AUD: 'A$',
    CHF: 'CHF',
    CNY: '¥',
    SEK: 'kr',
    NZD: 'NZ$',
  };
  
  return symbols[currency.toUpperCase()] || currency.toUpperCase();
};

/**
 * Parse currency string to number
 */
export const parseCurrency = (currencyString: string): number => {
  // Remove currency symbols, spaces, and commas
  const cleaned = currencyString.replace(/[^\d.-]/g, '');
  const parsed = parseFloat(cleaned);
  return isNaN(parsed) ? 0 : parsed;
};

// ============================================================================
// DATE FORMATTING
// ============================================================================

/**
 * Format date for display in various formats
 */
export const formatDate = (
  date: string | Date,
  format: 'short' | 'medium' | 'long' | 'full' = 'medium',
  locale: string = 'en-US'
): string => {
  const dateObj = typeof date === 'string' ? new Date(date) : date;
  
  if (isNaN(dateObj.getTime())) {
    return 'Invalid Date';
  }

  const options: Intl.DateTimeFormatOptions = {
    short: { month: 'numeric', day: 'numeric', year: '2-digit' },
    medium: { month: 'short', day: 'numeric', year: 'numeric' },
    long: { month: 'long', day: 'numeric', year: 'numeric' },
    full: { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' },
  }[format];

  return new Intl.DateTimeFormat(locale, options).format(dateObj);
};

/**
 * Format date and time for display
 */
export const formatDateTime = (
  date: string | Date,
  format: 'short' | 'medium' | 'long' = 'medium',
  locale: string = 'en-US'
): string => {
  const dateObj = typeof date === 'string' ? new Date(date) : date;
  
  if (isNaN(dateObj.getTime())) {
    return 'Invalid Date';
  }

  const options: Intl.DateTimeFormatOptions = {
    short: { 
      month: 'numeric', 
      day: 'numeric', 
      year: '2-digit',
      hour: 'numeric',
      minute: '2-digit',
    },
    medium: { 
      month: 'short', 
      day: 'numeric', 
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    },
    long: { 
      month: 'long', 
      day: 'numeric', 
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
      second: '2-digit',
    },
  }[format];

  return new Intl.DateTimeFormat(locale, options).format(dateObj);
};

/**
 * Format relative time (e.g., "2 hours ago", "in 3 days")
 */
export const formatRelativeTime = (
  date: string | Date,
  locale: string = 'en-US'
): string => {
  const dateObj = typeof date === 'string' ? new Date(date) : date;
  const now = new Date();
  const diffInSeconds = Math.floor((now.getTime() - dateObj.getTime()) / 1000);

  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: 'auto' });

  const intervals = [
    { label: 'year', seconds: 31536000 },
    { label: 'month', seconds: 2592000 },
    { label: 'week', seconds: 604800 },
    { label: 'day', seconds: 86400 },
    { label: 'hour', seconds: 3600 },
    { label: 'minute', seconds: 60 },
    { label: 'second', seconds: 1 },
  ] as const;

  for (const interval of intervals) {
    const count = Math.floor(Math.abs(diffInSeconds) / interval.seconds);
    if (count >= 1) {
      return rtf.format(diffInSeconds > 0 ? -count : count, interval.label);
    }
  }

  return rtf.format(0, 'second');
};

/**
 * Format date for ISO string (API usage)
 */
export const formatDateISO = (date: string | Date): string => {
  const dateObj = typeof date === 'string' ? new Date(date) : date;
  return dateObj.toISOString().split('T')[0];
};

/**
 * Format date for input fields
 */
export const formatDateForInput = (date: string | Date): string => {
  const dateObj = typeof date === 'string' ? new Date(date) : date;
  return dateObj.toISOString().split('T')[0];
};

// ============================================================================
// NUMBER FORMATTING
// ============================================================================

/**
 * Format number with locale-specific formatting
 */
export const formatNumber = (
  value: number | string,
  options: Intl.NumberFormatOptions = {},
  locale: string = 'en-US'
): string => {
  const numericValue = typeof value === 'string' ? parseFloat(value) : value;
  
  if (isNaN(numericValue)) {
    return '0';
  }

  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
    ...options,
  }).format(numericValue);
};

/**
 * Format percentage with proper symbol
 */
export const formatPercentage = (
  value: number | string,
  decimals: number = 1,
  locale: string = 'en-US'
): string => {
  const numericValue = typeof value === 'string' ? parseFloat(value) : value;
  
  if (isNaN(numericValue)) {
    return '0%';
  }

  return new Intl.NumberFormat(locale, {
    style: 'percent',
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(numericValue / 100);
};

/**
 * Format decimal number with specific precision
 */
export const formatDecimal = (
  value: number | string,
  decimals: number = 2,
  locale: string = 'en-US'
): string => {
  const numericValue = typeof value === 'string' ? parseFloat(value) : value;
  
  if (isNaN(numericValue)) {
    return '0';
  }

  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(numericValue);
};

/**
 * Format number in compact notation (e.g., 1.2K, 1.5M)
 */
export const formatNumberCompact = (
  value: number | string,
  locale: string = 'en-US'
): string => {
  const numericValue = typeof value === 'string' ? parseFloat(value) : value;
  
  if (isNaN(numericValue)) {
    return '0';
  }

  return new Intl.NumberFormat(locale, {
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(numericValue);
};

// ============================================================================
// STATUS AND BADGE FORMATTING
// ============================================================================

/**
 * Format invoice status for display
 */
export const formatInvoiceStatus = (status: string): string => {
  const statusMap: Record<string, string> = {
    draft: 'Draft',
    pending_approval: 'Pending Approval',
    approved: 'Approved',
    sent: 'Sent',
    paid: 'Paid',
    overdue: 'Overdue',
    cancelled: 'Cancelled',
    rejected: 'Rejected',
  };

  return statusMap[status.toLowerCase()] || status;
};

/**
 * Get status color class for styling
 */
export const getStatusColor = (status: string): string => {
  const colorMap: Record<string, string> = {
    draft: 'gray',
    pending_approval: 'yellow',
    approved: 'green',
    sent: 'blue',
    paid: 'green',
    overdue: 'red',
    cancelled: 'gray',
    rejected: 'red',
  };

  return colorMap[status.toLowerCase()] || 'gray';
};

/**
 * Format approval level for display
 */
export const formatApprovalLevel = (level: string): string => {
  const levelMap: Record<string, string> = {
    level_1: 'Level 1',
    level_2: 'Level 2',
    level_3: 'Level 3',
    manager: 'Manager',
    director: 'Director',
    executive: 'Executive',
  };

  return levelMap[level.toLowerCase()] || level;
};

// ============================================================================
// TEXT AND STRING FORMATTING
// ============================================================================

/**
 * Truncate text with ellipsis
 */
export const truncateText = (text: string, maxLength: number): string => {
  if (text.length <= maxLength) {
    return text;
  }
  return text.substring(0, maxLength - 3) + '...';
};

/**
 * Capitalize first letter of each word
 */
export const capitalizeWords = (text: string): string => {
  return text.replace(/\w\S*/g, (txt) => 
    txt.charAt(0).toUpperCase() + txt.substr(1).toLowerCase()
  );
};

/**
 * Format phone number
 */
export const formatPhoneNumber = (phone: string): string => {
  const cleaned = phone.replace(/\D/g, '');
  
  if (cleaned.length === 10) {
    return `(${cleaned.slice(0, 3)}) ${cleaned.slice(3, 6)}-${cleaned.slice(6)}`;
  } else if (cleaned.length === 11 && cleaned[0] === '1') {
    return `+1 (${cleaned.slice(1, 4)}) ${cleaned.slice(4, 7)}-${cleaned.slice(7)}`;
  }
  
  return phone;
};

/**
 * Format email for display (truncate if too long)
 */
export const formatEmail = (email: string, maxLength: number = 30): string => {
  if (email.length <= maxLength) {
    return email;
  }
  
  const [localPart, domain] = email.split('@');
  const truncatedLocal = localPart.substring(0, maxLength - domain.length - 4);
  return `${truncatedLocal}...@${domain}`;
};

// ============================================================================
// INVOICE-SPECIFIC FORMATTING
// ============================================================================

/**
 * Format invoice number with prefix
 */
export const formatInvoiceNumber = (invoiceNumber: string, prefix: string = 'INV'): string => {
  if (invoiceNumber.startsWith(prefix)) {
    return invoiceNumber;
  }
  return `${prefix}-${invoiceNumber}`;
};

/**
 * Format line item description
 */
export const formatLineItemDescription = (description: string, maxLength: number = 50): string => {
  return truncateText(description, maxLength);
};

/**
 * Format quantity with proper units
 */
export const formatQuantity = (quantity: number | string, unit?: string): string => {
  const numericQuantity = typeof quantity === 'string' ? parseFloat(quantity) : quantity;
  const formattedQuantity = formatDecimal(numericQuantity, 2);
  
  if (unit) {
    return `${formattedQuantity} ${unit}`;
  }
  
  return formattedQuantity;
};

/**
 * Format rate with currency
 */
export const formatRate = (rate: number | string, currency: string = 'USD'): string => {
  return formatCurrency(rate, currency);
};

// ============================================================================
// UTILITY FUNCTIONS
// ============================================================================

/**
 * Check if a value is a valid number
 */
export const isValidNumber = (value: any): boolean => {
  return !isNaN(parseFloat(value)) && isFinite(value);
};

/**
 * Check if a date string is valid
 */
export const isValidDate = (dateString: string): boolean => {
  const date = new Date(dateString);
  return !isNaN(date.getTime());
};

/**
 * Format file size in human readable format
 */
export const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 Bytes';
  
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
};

/**
 * Format duration in human readable format
 */
export const formatDuration = (seconds: number): string => {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remainingSeconds = seconds % 60;
  
  if (hours > 0) {
    return `${hours}h ${minutes}m`;
  } else if (minutes > 0) {
    return `${minutes}m ${remainingSeconds}s`;
  } else {
    return `${remainingSeconds}s`;
  }
};

/**
 * Format address for display
 */
export const formatAddress = (address: {
  street?: string;
  city?: string;
  state?: string;
  zipCode?: string;
  country?: string;
}): string => {
  const parts = [
    address.street,
    address.city,
    address.state && address.zipCode ? `${address.state} ${address.zipCode}` : address.state || address.zipCode,
    address.country,
  ].filter(Boolean);
  
  return parts.join(', ');
};

// ============================================================================
// EXPORT ALL FORMATTERS
// ============================================================================

export default {
  // Currency
  formatCurrency,
  formatCurrencyCompact,
  getCurrencySymbol,
  parseCurrency,
  
  // Date
  formatDate,
  formatDateTime,
  formatRelativeTime,
  formatDateISO,
  formatDateForInput,
  
  // Number
  formatNumber,
  formatPercentage,
  formatDecimal,
  formatNumberCompact,
  
  // Status
  formatInvoiceStatus,
  getStatusColor,
  formatApprovalLevel,
  
  // Text
  truncateText,
  capitalizeWords,
  formatPhoneNumber,
  formatEmail,
  
  // Invoice-specific
  formatInvoiceNumber,
  formatLineItemDescription,
  formatQuantity,
  formatRate,
  
  // Utility
  isValidNumber,
  isValidDate,
  formatFileSize,
  formatDuration,
  formatAddress,
};