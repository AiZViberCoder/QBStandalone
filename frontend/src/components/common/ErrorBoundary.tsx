import React, { Component, ErrorInfo, ReactNode } from 'react';

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
  onError?: (error: Error, errorInfo: ErrorInfo) => void;
  resetKeys?: Array<string | number | boolean | null | undefined>;
  resetOnPropsChange?: boolean;
  isolate?: boolean;
}

interface State {
  hasError: boolean;
  error?: Error;
  errorInfo?: ErrorInfo;
  eventId?: string;
}

class ErrorBoundary extends Component<Props, State> {
  private resetTimeoutId: number | null = null;

  constructor(props: Props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(error: Error): Partial<State> {
    // Update state so the next render will show the fallback UI
    return {
      hasError: true,
      error,
      eventId: `error-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
    };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    // Log the error to console in development
    if (process.env.NODE_ENV === 'development') {
      console.group('🚨 ErrorBoundary caught an error');
      console.error('Error:', error);
      console.error('Error Info:', errorInfo);
      console.error('Component Stack:', errorInfo.componentStack);
      console.groupEnd();
    }

    // Update state with error info
    this.setState({ errorInfo });

    // Call custom error handler if provided
    if (this.props.onError) {
      this.props.onError(error, errorInfo);
    }

    // In production, you would send this to your error reporting service
    // Example: Sentry, LogRocket, Bugsnag, etc.
    this.reportError(error, errorInfo);
  }

  componentDidUpdate(prevProps: Props) {
    const { resetKeys, resetOnPropsChange } = this.props;
    const { hasError } = this.state;

    // Reset error boundary when resetKeys change
    if (hasError && resetKeys && prevProps.resetKeys) {
      const hasResetKeyChanged = resetKeys.some(
        (key, index) => key !== prevProps.resetKeys![index]
      );
      
      if (hasResetKeyChanged) {
        this.resetErrorBoundary();
      }
    }

    // Reset error boundary when any props change (if enabled)
    if (hasError && resetOnPropsChange && prevProps !== this.props) {
      this.resetErrorBoundary();
    }
  }

  componentWillUnmount() {
    if (this.resetTimeoutId) {
      clearTimeout(this.resetTimeoutId);
    }
  }

  private reportError = (error: Error, errorInfo: ErrorInfo) => {
    // In a real application, you would send this to your error reporting service
    // For now, we'll just log it
    const errorReport = {
      message: error.message,
      stack: error.stack,
      componentStack: errorInfo.componentStack,
      timestamp: new Date().toISOString(),
      userAgent: navigator.userAgent,
      url: window.location.href,
      eventId: this.state.eventId
    };

    // Example: Send to error reporting service
    // errorReportingService.captureException(error, errorReport);
    
    console.warn('Error reported:', errorReport);
  };

  private resetErrorBoundary = () => {
    this.setState({
      hasError: false,
      error: undefined,
      errorInfo: undefined,
      eventId: undefined
    });
  };

  private handleRetry = () => {
    this.resetErrorBoundary();
  };

  private handleReload = () => {
    window.location.reload();
  };

  private copyErrorToClipboard = async () => {
    const { error, errorInfo, eventId } = this.state;
    const errorText = `
Error ID: ${eventId}
Message: ${error?.message}
Stack: ${error?.stack}
Component Stack: ${errorInfo?.componentStack}
URL: ${window.location.href}
Timestamp: ${new Date().toISOString()}
    `.trim();

    try {
      await navigator.clipboard.writeText(errorText);
      alert('Error details copied to clipboard');
    } catch (err) {
      console.error('Failed to copy error details:', err);
    }
  };

  private renderFallbackUI = () => {
    const { error, errorInfo, eventId } = this.state;
    const { isolate } = this.props;

    return (
      <div className={`error-boundary ${isolate ? 'error-boundary--isolated' : ''}`}>
        <div className="error-boundary__container">
          <div className="error-boundary__icon">
            <svg
              className="w-16 h-16 text-red-500"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              xmlns="http://www.w3.org/2000/svg"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z"
              />
            </svg>
          </div>
          
          <div className="error-boundary__content">
            <h2 className="error-boundary__title">
              Oops! Something went wrong
            </h2>
            
            <p className="error-boundary__description">
              We're sorry, but something unexpected happened. The error has been logged and our team has been notified.
            </p>

            {process.env.NODE_ENV === 'development' && (
              <details className="error-boundary__details">
                <summary className="error-boundary__details-summary">
                  Error Details (Development Mode)
                </summary>
                <div className="error-boundary__error-info">
                  <div className="error-boundary__error-section">
                    <h4>Error Message:</h4>
                    <pre className="error-boundary__error-text">{error?.message}</pre>
                  </div>
                  
                  {error?.stack && (
                    <div className="error-boundary__error-section">
                      <h4>Stack Trace:</h4>
                      <pre className="error-boundary__error-text">{error.stack}</pre>
                    </div>
                  )}
                  
                  {errorInfo?.componentStack && (
                    <div className="error-boundary__error-section">
                      <h4>Component Stack:</h4>
                      <pre className="error-boundary__error-text">{errorInfo.componentStack}</pre>
                    </div>
                  )}
                  
                  <div className="error-boundary__error-section">
                    <h4>Error ID:</h4>
                    <code className="error-boundary__error-id">{eventId}</code>
                  </div>
                </div>
              </details>
            )}
          </div>

          <div className="error-boundary__actions">
            <button
              onClick={this.handleRetry}
              className="error-boundary__button error-boundary__button--primary"
              type="button"
            >
              Try Again
            </button>
            
            <button
              onClick={this.handleReload}
              className="error-boundary__button error-boundary__button--secondary"
              type="button"
            >
              Reload Page
            </button>

            {process.env.NODE_ENV === 'development' && (
              <button
                onClick={this.copyErrorToClipboard}
                className="error-boundary__button error-boundary__button--tertiary"
                type="button"
              >
                Copy Error Details
              </button>
            )}
          </div>

          {eventId && (
            <div className="error-boundary__footer">
              <p className="error-boundary__error-id-label">
                Error ID: <code>{eventId}</code>
              </p>
              <p className="error-boundary__support-text">
                Please include this ID when contacting support.
              </p>
            </div>
          )}
        </div>

        <style jsx>{`
          .error-boundary {
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 400px;
            padding: 2rem;
            background-color: #fef2f2;
            border: 1px solid #fecaca;
            border-radius: 0.5rem;
          }

          .error-boundary--isolated {
            min-height: 200px;
            margin: 1rem 0;
          }

          .error-boundary__container {
            max-width: 600px;
            text-align: center;
          }

          .error-boundary__icon {
            margin: 0 auto 1.5rem;
            display: flex;
            justify-content: center;
          }

          .error-boundary__title {
            font-size: 1.5rem;
            font-weight: 600;
            color: #dc2626;
            margin-bottom: 1rem;
          }

          .error-boundary__description {
            color: #6b7280;
            margin-bottom: 2rem;
            line-height: 1.6;
          }

          .error-boundary__details {
            text-align: left;
            margin: 1.5rem 0;
            padding: 1rem;
            background-color: #f9fafb;
            border: 1px solid #e5e7eb;
            border-radius: 0.375rem;
          }

          .error-boundary__details-summary {
            cursor: pointer;
            font-weight: 500;
            color: #374151;
            margin-bottom: 1rem;
          }

          .error-boundary__error-info {
            margin-top: 1rem;
          }

          .error-boundary__error-section {
            margin-bottom: 1rem;
          }

          .error-boundary__error-section h4 {
            font-weight: 500;
            color: #374151;
            margin-bottom: 0.5rem;
          }

          .error-boundary__error-text {
            background-color: #1f2937;
            color: #f9fafb;
            padding: 0.75rem;
            border-radius: 0.375rem;
            font-size: 0.875rem;
            overflow-x: auto;
            white-space: pre-wrap;
            word-break: break-word;
          }

          .error-boundary__error-id {
            background-color: #e5e7eb;
            color: #374151;
            padding: 0.25rem 0.5rem;
            border-radius: 0.25rem;
            font-family: monospace;
            font-size: 0.875rem;
          }

          .error-boundary__actions {
            display: flex;
            gap: 1rem;
            justify-content: center;
            flex-wrap: wrap;
            margin-bottom: 2rem;
          }

          .error-boundary__button {
            padding: 0.75rem 1.5rem;
            border-radius: 0.375rem;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s;
            border: none;
            font-size: 0.875rem;
          }

          .error-boundary__button--primary {
            background-color: #dc2626;
            color: white;
          }

          .error-boundary__button--primary:hover {
            background-color: #b91c1c;
          }

          .error-boundary__button--secondary {
            background-color: #6b7280;
            color: white;
          }

          .error-boundary__button--secondary:hover {
            background-color: #4b5563;
          }

          .error-boundary__button--tertiary {
            background-color: #f3f4f6;
            color: #374151;
            border: 1px solid #d1d5db;
          }

          .error-boundary__button--tertiary:hover {
            background-color: #e5e7eb;
          }

          .error-boundary__footer {
            border-top: 1px solid #e5e7eb;
            padding-top: 1rem;
            margin-top: 1rem;
          }

          .error-boundary__error-id-label {
            font-size: 0.875rem;
            color: #6b7280;
            margin-bottom: 0.5rem;
          }

          .error-boundary__support-text {
            font-size: 0.75rem;
            color: #9ca3af;
          }

          @media (max-width: 640px) {
            .error-boundary {
              padding: 1rem;
            }

            .error-boundary__actions {
              flex-direction: column;
              align-items: center;
            }

            .error-boundary__button {
              width: 100%;
              max-width: 200px;
            }
          }
        `}</style>
      </div>
    );
  };

  render() {
    if (this.state.hasError) {
      // Custom fallback UI takes precedence
      if (this.props.fallback) {
        return this.props.fallback;
      }

      // Render our default fallback UI
      return this.renderFallbackUI();
    }

    return this.props.children;
  }
}

export default ErrorBoundary;

// Convenience wrapper for functional component usage
export const withErrorBoundary = <P extends object>(
  Component: React.ComponentType<P>,
  errorBoundaryProps?: Omit<Props, 'children'>
) => {
  const WrappedComponent = (props: P) => (
    <ErrorBoundary {...errorBoundaryProps}>
      <Component {...props} />
    </ErrorBoundary>
  );

  WrappedComponent.displayName = `withErrorBoundary(${Component.displayName || Component.name})`;
  
  return WrappedComponent;
};

// Hook for manually triggering error boundary (useful for testing)
export const useErrorHandler = () => {
  return (error: Error) => {
    throw error;
  };
};