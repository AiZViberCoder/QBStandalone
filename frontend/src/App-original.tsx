import React, { Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ReactQueryDevtools } from '@tanstack/react-query-devtools';

// Layout Components
import Layout from './components/layout/Layout';
import ErrorBoundary from './components/common/ErrorBoundary';
import LoadingSpinner from './components/common/LoadingSpinner';

// Lazy-loaded Pages
const Dashboard = React.lazy(() => import('./pages/Dashboard'));
const InvoicePreviews = React.lazy(() => import('./pages/InvoicePreviews'));
const InvoicePreviewDetail = React.lazy(() => import('./pages/InvoicePreviewDetail'));
const CreateInvoicePreview = React.lazy(() => import('./pages/CreateInvoicePreview'));
const PendingApprovals = React.lazy(() => import('./pages/PendingApprovals'));
const QuickBooksIntegration = React.lazy(() => import('./pages/QuickBooksIntegration'));
const Settings = React.lazy(() => import('./pages/Settings'));

// Error Boundary Component for Routes
const RouteErrorBoundary: React.FC = () => {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="max-w-md w-full bg-white shadow-lg rounded-lg p-6">
        <div className="flex items-center justify-center w-12 h-12 mx-auto bg-red-100 rounded-full">
          <svg
            className="w-6 h-6 text-red-600"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L3.732 16.5c-.77.833.192 2.5 1.732 2.5z"
            />
          </svg>
        </div>
        <div className="mt-4 text-center">
          <h3 className="text-lg font-medium text-gray-900">
            Something went wrong
          </h3>
          <p className="mt-2 text-sm text-gray-500">
            We encountered an error while loading this page. Please try refreshing or contact support if the problem persists.
          </p>
          <div className="mt-6">
            <button
              onClick={() => window.location.reload()}
              className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              Refresh Page
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

// Loading Component
const PageLoadingSpinner: React.FC = () => {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="text-center">
        <LoadingSpinner size="large" />
        <p className="mt-4 text-sm text-gray-500">Loading...</p>
      </div>
    </div>
  );
};

// Create React Query client
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 3,
      retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 30000),
      staleTime: 5 * 60 * 1000, // 5 minutes
      gcTime: 10 * 60 * 1000, // 10 minutes
      refetchOnWindowFocus: false,
    },
    mutations: {
      retry: 1,
    },
  },
});

const App: React.FC = () => {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <div className="min-h-screen bg-gray-50">
            <Suspense fallback={<PageLoadingSpinner />}>
              <Routes>
                {/* Main Application Routes with Layout */}
                <Route
                  path="/"
                  element={<Layout />}
                  errorElement={<RouteErrorBoundary />}
                >
                  {/* Dashboard - Default Route */}
                  <Route
                    index
                    element={<Dashboard />}
                    errorElement={<RouteErrorBoundary />}
                  />
                  
                  {/* Invoice Previews Routes */}
                  <Route
                    path="invoice-previews"
                    element={<InvoicePreviews />}
                    errorElement={<RouteErrorBoundary />}
                  />
                  <Route
                    path="invoice-previews/create"
                    element={<CreateInvoicePreview />}
                    errorElement={<RouteErrorBoundary />}
                  />
                  <Route
                    path="invoice-previews/:id"
                    element={<InvoicePreviewDetail />}
                    errorElement={<RouteErrorBoundary />}
                  />
                  
                  {/* Approval Workflow Routes */}
                  <Route
                    path="pending-approvals"
                    element={<PendingApprovals />}
                    errorElement={<RouteErrorBoundary />}
                  />
                  
                  {/* QuickBooks Integration */}
                  <Route
                    path="quickbooks"
                    element={<QuickBooksIntegration />}
                    errorElement={<RouteErrorBoundary />}
                  />
                  
                  {/* Settings */}
                  <Route
                    path="settings"
                    element={<Settings />}
                    errorElement={<RouteErrorBoundary />}
                  />
                  
                  {/* Redirect legacy routes */}
                  <Route
                    path="dashboard"
                    element={<Navigate to="/" replace />}
                  />
                  
                  {/* 404 Not Found */}
                  <Route
                    path="*"
                    element={
                      <div className="min-h-screen flex items-center justify-center bg-gray-50">
                        <div className="max-w-md w-full bg-white shadow-lg rounded-lg p-6 text-center">
                          <div className="flex items-center justify-center w-12 h-12 mx-auto bg-gray-100 rounded-full">
                            <svg
                              className="w-6 h-6 text-gray-600"
                              fill="none"
                              stroke="currentColor"
                              viewBox="0 0 24 24"
                            >
                              <path
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                strokeWidth={2}
                                d="M9.172 16.172a4 4 0 015.656 0M9 12h6m-6-4h6m2 5.291A7.962 7.962 0 0112 15c-2.34 0-4.47-.881-6.08-2.33"
                              />
                            </svg>
                          </div>
                          <h3 className="mt-4 text-lg font-medium text-gray-900">
                            Page Not Found
                          </h3>
                          <p className="mt-2 text-sm text-gray-500">
                            The page you're looking for doesn't exist.
                          </p>
                          <div className="mt-6">
                            <button
                              onClick={() => window.history.back()}
                              className="inline-flex items-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 mr-3"
                            >
                              Go Back
                            </button>
                            <button
                              onClick={() => window.location.href = '/'}
                              className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                            >
                              Go Home
                            </button>
                          </div>
                        </div>
                      </div>
                    }
                    errorElement={<RouteErrorBoundary />}
                  />
                </Route>
              </Routes>
            </Suspense>
          </div>
        </BrowserRouter>
        
        {/* React Query DevTools - Only in development */}
        {import.meta.env.DEV && (
          <ReactQueryDevtools initialIsOpen={false} />
        )}
      </QueryClientProvider>
    </ErrorBoundary>
  );
};

export default App;