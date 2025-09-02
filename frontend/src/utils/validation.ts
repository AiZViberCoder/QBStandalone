/**
 * Validation utility functions for form validation, data validation, and input sanitization.
 * Used throughout the QBStandalone frontend for forms and data entry.
 */

// Types for validation results
export type ValidationResult<T = string> = 
  | { isValid: true; value: T; error?: never }
  | { isValid: false; value?: never; error: string };

export interface ValidationRule<T = string> {
  required?: boolean;
  minLength?: number;
  maxLength?: number;
  pattern?: RegExp;
  custom?: (value: T) => string | null;
}

export interface FieldValidationResult {
  isValid: boolean;
  error?: string;
  warnings?: string[];
}

export interface FormValidationResult {
  isValid: boolean;
  errors: Record<string, string>;
  warnings: Record<string, string[]>;
}

// Email validation
export function validateEmail(email: string): ValidationResult<string> {
  if (!email || email.trim() === '') {
    return { isValid: false, error: 'Email is required' };
  }

  const emailPattern = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
  const trimmedEmail = email.trim().toLowerCase();

  if (!emailPattern.test(trimmedEmail)) {
    return { isValid: false, error: 'Please enter a valid email address' };
  }

  if (trimmedEmail.length > 254) {
    return { isValid: false, error: 'Email address is too long' };
  }

  return { isValid: true, value: trimmedEmail };
}

// Phone number validation
export function validatePhoneNumber(phone: string): ValidationResult<string> {
  if (!phone || phone.trim() === '') {
    return { isValid: false, error: 'Phone number is required' };
  }

  // Remove all non-digit characters except + for international format
  const cleanPhone = phone.replace(/[^\d+]/g, '');
  
  // International format: +1234567890 (7-15 digits after optional +)
  const internationalPattern = /^\+\d{7,15}$/;
  // US format: 1234567890 (10 digits)
  const usPattern = /^\d{10}$/;
  // US format with country code: 11234567890 (11 digits starting with 1)
  const usWithCountryPattern = /^1\d{10}$/;

  if (internationalPattern.test(cleanPhone) || 
      usPattern.test(cleanPhone) || 
      usWithCountryPattern.test(cleanPhone)) {
    return { isValid: true, value: cleanPhone };
  }

  return { 
    isValid: false, 
    error: 'Please enter a valid phone number (10 digits for US, or international format with +)' 
  };
}

// Currency validation
export function validateCurrency(value: string): ValidationResult<number> {
  if (!value || value.trim() === '') {
    return { isValid: false, error: 'Amount is required' };
  }

  // Remove currency symbols and whitespace
  const cleanValue = value.replace(/[$,\s]/g, '');
  
  // Check for valid decimal format
  const currencyPattern = /^\d+(\.\d{1,2})?$/;
  
  if (!currencyPattern.test(cleanValue)) {
    return { isValid: false, error: 'Please enter a valid amount (e.g., 123.45)' };
  }

  const numericValue = parseFloat(cleanValue);
  
  if (isNaN(numericValue)) {
    return { isValid: false, error: 'Please enter a valid numeric amount' };
  }

  if (numericValue < 0) {
    return { isValid: false, error: 'Amount cannot be negative' };
  }

  if (numericValue > 999999999.99) {
    return { isValid: false, error: 'Amount is too large' };
  }

  return { isValid: true, value: numericValue };
}

// Date validation
export function validateDate(dateStr: string): ValidationResult<Date> {
  if (!dateStr || dateStr.trim() === '') {
    return { isValid: false, error: 'Date is required' };
  }

  const date = new Date(dateStr);
  
  if (isNaN(date.getTime())) {
    return { isValid: false, error: 'Please enter a valid date' };
  }

  // Check for reasonable date range (1900 to 2100)
  const year = date.getFullYear();
  if (year < 1900 || year > 2100) {
    return { isValid: false, error: 'Date must be between 1900 and 2100' };
  }

  return { isValid: true, value: date };
}

// Invoice date validation (cannot be too far in the past or future)
export function validateInvoiceDate(dateStr: string): ValidationResult<Date> {
  const dateResult = validateDate(dateStr);
  if (!dateResult.isValid) {
    return dateResult;
  }

  const date = dateResult.value;
  const now = new Date();
  const oneYearAgo = new Date(now.getFullYear() - 1, now.getMonth(), now.getDate());
  const oneYearFromNow = new Date(now.getFullYear() + 1, now.getMonth(), now.getDate());

  if (date < oneYearAgo) {
    return { isValid: false, error: 'Invoice date cannot be more than one year in the past' };
  }

  if (date > oneYearFromNow) {
    return { isValid: false, error: 'Invoice date cannot be more than one year in the future' };
  }

  return { isValid: true, value: date };
}

// Due date validation (must be after invoice date)
export function validateDueDate(dueDateStr: string, invoiceDateStr?: string): ValidationResult<Date> {
  const dateResult = validateDate(dueDateStr);
  if (!dateResult.isValid) {
    return dateResult;
  }

  const dueDate = dateResult.value;

  if (invoiceDateStr) {
    const invoiceDate = new Date(invoiceDateStr);
    if (!isNaN(invoiceDate.getTime()) && dueDate <= invoiceDate) {
      return { isValid: false, error: 'Due date must be after invoice date' };
    }
  }

  return { isValid: true, value: dueDate };
}

// Required field validation
export function validateRequired(value: string, fieldName: string = 'Field'): ValidationResult<string> {
  if (!value || value.trim() === '') {
    return { isValid: false, error: `${fieldName} is required` };
  }
  return { isValid: true, value: value.trim() };
}

// String length validation
export function validateLength(
  value: string, 
  minLength: number = 0, 
  maxLength: number = Infinity,
  fieldName: string = 'Field'
): ValidationResult<string> {
  if (value.length < minLength) {
    return { 
      isValid: false, 
      error: `${fieldName} must be at least ${minLength} characters long` 
    };
  }

  if (value.length > maxLength) {
    return { 
      isValid: false, 
      error: `${fieldName} cannot exceed ${maxLength} characters` 
    };
  }

  return { isValid: true, value };
}

// Numeric validation
export function validateNumber(
  value: string, 
  min: number = -Infinity, 
  max: number = Infinity,
  fieldName: string = 'Number'
): ValidationResult<number> {
  if (!value || value.trim() === '') {
    return { isValid: false, error: `${fieldName} is required` };
  }

  const numericValue = parseFloat(value);
  
  if (isNaN(numericValue)) {
    return { isValid: false, error: `${fieldName} must be a valid number` };
  }

  if (numericValue < min) {
    return { isValid: false, error: `${fieldName} must be at least ${min}` };
  }

  if (numericValue > max) {
    return { isValid: false, error: `${fieldName} cannot exceed ${max}` };
  }

  return { isValid: true, value: numericValue };
}

// Percentage validation (0-100)
export function validatePercentage(value: string): ValidationResult<number> {
  return validateNumber(value, 0, 100, 'Percentage');
}

// Client ID validation (alphanumeric with hyphens and underscores)
export function validateClientId(clientId: string): ValidationResult<string> {
  if (!clientId || clientId.trim() === '') {
    return { isValid: false, error: 'Client ID is required' };
  }

  const pattern = /^[a-zA-Z0-9_-]+$/;
  const trimmedId = clientId.trim();

  if (!pattern.test(trimmedId)) {
    return { 
      isValid: false, 
      error: 'Client ID can only contain letters, numbers, hyphens, and underscores' 
    };
  }

  if (trimmedId.length < 2 || trimmedId.length > 50) {
    return { 
      isValid: false, 
      error: 'Client ID must be between 2 and 50 characters long' 
    };
  }

  return { isValid: true, value: trimmedId };
}

// Invoice number validation
export function validateInvoiceNumber(invoiceNumber: string): ValidationResult<string> {
  if (!invoiceNumber || invoiceNumber.trim() === '') {
    return { isValid: false, error: 'Invoice number is required' };
  }

  const pattern = /^[a-zA-Z0-9_-]+$/;
  const trimmedNumber = invoiceNumber.trim();

  if (!pattern.test(trimmedNumber)) {
    return { 
      isValid: false, 
      error: 'Invoice number can only contain letters, numbers, hyphens, and underscores' 
    };
  }

  if (trimmedNumber.length < 1 || trimmedNumber.length > 20) {
    return { 
      isValid: false, 
      error: 'Invoice number must be between 1 and 20 characters long' 
    };
  }

  return { isValid: true, value: trimmedNumber };
}

// Line item description validation
export function validateLineItemDescription(description: string): ValidationResult<string> {
  if (!description || description.trim() === '') {
    return { isValid: false, error: 'Line item description is required' };
  }

  const trimmedDescription = description.trim();

  if (trimmedDescription.length < 3) {
    return { 
      isValid: false, 
      error: 'Line item description must be at least 3 characters long' 
    };
  }

  if (trimmedDescription.length > 500) {
    return { 
      isValid: false, 
      error: 'Line item description cannot exceed 500 characters' 
    };
  }

  return { isValid: true, value: trimmedDescription };
}

// Quantity validation (positive number)
export function validateQuantity(quantity: string): ValidationResult<number> {
  const result = validateNumber(quantity, 0.01, 999999, 'Quantity');
  if (!result.isValid) {
    return result;
  }

  // Check for reasonable decimal places (max 4)
  const decimalPlaces = (quantity.split('.')[1] || '').length;
  if (decimalPlaces > 4) {
    return { 
      isValid: false, 
      error: 'Quantity cannot have more than 4 decimal places' 
    };
  }

  return result;
}

// Rate validation (positive currency amount)
export function validateRate(rate: string): ValidationResult<number> {
  const result = validateCurrency(rate);
  if (!result.isValid) {
    return { ...result, error: result.error.replace('Amount', 'Rate') };
  }

  if (result.value === 0) {
    return { isValid: false, error: 'Rate must be greater than zero' };
  }

  return result;
}

// Notes validation (optional but limited length)
export function validateNotes(notes: string): ValidationResult<string> {
  if (!notes) {
    return { isValid: true, value: '' };
  }

  const trimmedNotes = notes.trim();

  if (trimmedNotes.length > 2000) {
    return { 
      isValid: false, 
      error: 'Notes cannot exceed 2000 characters' 
    };
  }

  return { isValid: true, value: trimmedNotes };
}

// Generic field validation with rules
export function validateField(
  value: string, 
  rules: ValidationRule, 
  fieldName: string = 'Field'
): FieldValidationResult {
  const warnings: string[] = [];

  // Required validation
  if (rules.required && (!value || value.trim() === '')) {
    return { isValid: false, error: `${fieldName} is required` };
  }

  // Skip other validations if field is empty and not required
  if (!value || value.trim() === '') {
    return { isValid: true, warnings };
  }

  // Length validation
  if (rules.minLength !== undefined && value.length < rules.minLength) {
    return { 
      isValid: false, 
      error: `${fieldName} must be at least ${rules.minLength} characters long` 
    };
  }

  if (rules.maxLength !== undefined && value.length > rules.maxLength) {
    return { 
      isValid: false, 
      error: `${fieldName} cannot exceed ${rules.maxLength} characters` 
    };
  }

  // Pattern validation
  if (rules.pattern && !rules.pattern.test(value)) {
    return { 
      isValid: false, 
      error: `${fieldName} format is invalid` 
    };
  }

  // Custom validation
  if (rules.custom) {
    const customError = rules.custom(value);
    if (customError) {
      return { isValid: false, error: customError };
    }
  }

  return { isValid: true, warnings };
}

// Form validation helper
export function validateForm(
  formData: Record<string, string>, 
  validationRules: Record<string, ValidationRule>
): FormValidationResult {
  const errors: Record<string, string> = {};
  const warnings: Record<string, string[]> = {};

  for (const [fieldName, rules] of Object.entries(validationRules)) {
    const value = formData[fieldName] || '';
    const result = validateField(value, rules, fieldName);

    if (!result.isValid && result.error) {
      errors[fieldName] = result.error;
    }

    if (result.warnings && result.warnings.length > 0) {
      warnings[fieldName] = result.warnings;
    }
  }

  return {
    isValid: Object.keys(errors).length === 0,
    errors,
    warnings
  };
}

// Input sanitization
export function sanitizeInput(input: string): string {
  if (!input) return '';
  
  return input
    .trim()
    .replace(/[<>]/g, '') // Remove potential HTML tags
    .replace(/['"]/g, '') // Remove quotes that could break JSON
    .substring(0, 1000); // Limit length
}

// Sanitize HTML content (basic)
export function sanitizeHtml(html: string): string {
  if (!html) return '';
  
  return html
    .replace(/<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>/gi, '')
    .replace(/<iframe\b[^<]*(?:(?!<\/iframe>)<[^<]*)*<\/iframe>/gi, '')
    .replace(/javascript:/gi, '')
    .replace(/on\w+\s*=/gi, '');
}

// URL validation
export function validateUrl(url: string): ValidationResult<string> {
  if (!url || url.trim() === '') {
    return { isValid: false, error: 'URL is required' };
  }

  try {
    const urlObj = new URL(url);
    if (!['http:', 'https:'].includes(urlObj.protocol)) {
      return { isValid: false, error: 'URL must use HTTP or HTTPS protocol' };
    }
    return { isValid: true, value: url };
  } catch {
    return { isValid: false, error: 'Please enter a valid URL' };
  }
}

// Tax rate validation (0-100 with up to 4 decimal places)
export function validateTaxRate(rate: string): ValidationResult<number> {
  const result = validateNumber(rate, 0, 100, 'Tax rate');
  if (!result.isValid) {
    return result;
  }

  // Check for reasonable decimal places (max 4)
  const decimalPlaces = (rate.split('.')[1] || '').length;
  if (decimalPlaces > 4) {
    return { 
      isValid: false, 
      error: 'Tax rate cannot have more than 4 decimal places' 
    };
  }

  return result;
}

// Discount validation
export function validateDiscount(discount: string, discountType: 'percentage' | 'amount'): ValidationResult<number> {
  if (discountType === 'percentage') {
    return validatePercentage(discount);
  } else {
    return validateCurrency(discount);
  }
}

// Batch validation for arrays
export function validateArray<T>(
  items: T[], 
  validator: (item: T, index: number) => ValidationResult<T>
): { isValid: boolean; errors: string[]; validItems: T[] } {
  const errors: string[] = [];
  const validItems: T[] = [];

  items.forEach((item, index) => {
    const result = validator(item, index);
    if (result.isValid) {
      validItems.push(result.value);
    } else {
      errors.push(`Item ${index + 1}: ${result.error}`);
    }
  });

  return {
    isValid: errors.length === 0,
    errors,
    validItems
  };
}