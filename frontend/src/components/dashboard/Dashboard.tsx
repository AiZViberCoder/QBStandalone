import React, { useEffect, useState } from 'react';
import { useAuthStore } from '../../stores/authStore';
import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

interface SystemInfo {
  app_name: string;
  version: string;
  environment: string;
  debug: boolean;
  features: {
    authentication: boolean;
    jwt_tokens: boolean;
    cors: boolean;
    quickbooks_oauth: boolean;
    invoice_processing: boolean;
    transaction_processing: boolean;
  };
}

interface ProcessingStatus {
  is_processing: boolean;
  active_batches: string[];
  processing_stats: Record<string, any>;
}

interface SchedulerStatus {
  is_running: boolean;
  active_tasks: string[];
  task_status: Record<string, boolean>;
  intervals: Record<string, number>;
}

export const Dashboard: React.FC = () => {
  const { user, logout } = useAuthStore();
  const [systemInfo, setSystemInfo] = useState<SystemInfo | null>(null);
  const [processingStatus, setProcessingStatus] = useState<ProcessingStatus | null>(null);
  const [schedulerStatus, setSchedulerStatus] = useState<SchedulerStatus | null>(null);
  const [quickbooksStatus, setQuickbooksStatus] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadDashboardData();
  }, []);

  const loadDashboardData = async () => {
    setLoading(true);
    try {
      // Load system info
      const infoResponse = await axios.get(`${API_BASE_URL}/api/v1/info`);
      setSystemInfo(infoResponse.data);

      // Load processing status
      try {
        const processingResponse = await axios.get(`${API_BASE_URL}/api/v1/transactions/status`);
        setProcessingStatus(processingResponse.data);
      } catch (error) {
        console.log('Processing status not available');
      }

      // Load scheduler status
      try {
        const schedulerResponse = await axios.get(`${API_BASE_URL}/api/v1/scheduler/status`);
        setSchedulerStatus(schedulerResponse.data);
      } catch (error) {
        console.log('Scheduler status not available');
      }

      // Load QuickBooks status
      try {
        const qbResponse = await axios.get(`${API_BASE_URL}/api/v1/quickbooks/connection-status`);
        setQuickbooksStatus(qbResponse.data);
      } catch (error) {
        console.log('QuickBooks status not available');
      }

    } catch (error) {
      console.error('Failed to load dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  const processTransactions = async () => {
    try {
      const response = await axios.post(`${API_BASE_URL}/api/v1/transactions/process-background`, {
        batch_size: 100
      });
      
      alert('Transaction processing started in background');
      loadDashboardData(); // Refresh data
    } catch (error) {
      alert('Failed to start transaction processing');
    }
  };

  const toggleScheduler = async () => {
    try {
      if (schedulerStatus?.is_running) {
        await axios.post(`${API_BASE_URL}/api/v1/scheduler/stop`);
        alert('Scheduler stopped');
      } else {
        await axios.post(`${API_BASE_URL}/api/v1/scheduler/start`);
        alert('Scheduler started');
      }
      loadDashboardData(); // Refresh data
    } catch (error) {
      alert('Failed to toggle scheduler');
    }
  };

  const triggerManualProcessing = async () => {
    try {
      const response = await axios.post(`${API_BASE_URL}/api/v1/scheduler/trigger/processing`);
      if (response.data.success) {
        alert(`Manual processing completed: ${response.data.metrics?.success_count || 0} successful`);
      } else {
        alert(`Processing failed: ${response.data.message}`);
      }
      loadDashboardData(); // Refresh data
    } catch (error) {
      alert('Failed to trigger manual processing');
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-indigo-600"></div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <nav className="bg-white shadow">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex h-16 justify-between">
            <div className="flex items-center">
              <h1 className="text-xl font-semibold text-gray-900">
                QBStandalone Admin
              </h1>
            </div>
            <div className="flex items-center space-x-4">
              <span className="text-sm text-gray-700">
                Welcome, {user?.username}
              </span>
              <button
                onClick={logout}
                className="text-sm text-gray-500 hover:text-gray-700"
              >
                Sign out
              </button>
            </div>
          </div>
        </div>
      </nav>

      {/* Main Content */}
      <div className="mx-auto max-w-7xl py-6 sm:px-6 lg:px-8">
        {/* System Status Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          {/* System Info */}
          <div className="bg-white overflow-hidden shadow rounded-lg">
            <div className="p-5">
              <div className="flex items-center">
                <div className="flex-shrink-0">
                  <div className="w-8 h-8 bg-blue-500 rounded-full flex items-center justify-center">
                    <span className="text-white text-sm font-bold">S</span>
                  </div>
                </div>
                <div className="ml-5 w-0 flex-1">
                  <dl>
                    <dt className="text-sm font-medium text-gray-500 truncate">
                      System Status
                    </dt>
                    <dd className="text-lg font-medium text-gray-900">
                      {systemInfo?.app_name} v{systemInfo?.version}
                    </dd>
                    <dd className="text-sm text-gray-500">
                      Environment: {systemInfo?.environment}
                    </dd>
                  </dl>
                </div>
              </div>
            </div>
          </div>

          {/* Processing Status */}
          <div className="bg-white overflow-hidden shadow rounded-lg">
            <div className="p-5">
              <div className="flex items-center">
                <div className="flex-shrink-0">
                  <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                    processingStatus?.is_processing ? 'bg-green-500' : 'bg-gray-400'
                  }`}>
                    <span className="text-white text-sm font-bold">P</span>
                  </div>
                </div>
                <div className="ml-5 w-0 flex-1">
                  <dl>
                    <dt className="text-sm font-medium text-gray-500 truncate">
                      Processing Status
                    </dt>
                    <dd className="text-lg font-medium text-gray-900">
                      {processingStatus?.is_processing ? 'Active' : 'Idle'}
                    </dd>
                    <dd className="text-sm text-gray-500">
                      Active batches: {processingStatus?.active_batches?.length || 0}
                    </dd>
                  </dl>
                </div>
              </div>
            </div>
          </div>

          {/* Scheduler Status */}
          <div className="bg-white overflow-hidden shadow rounded-lg">
            <div className="p-5">
              <div className="flex items-center">
                <div className="flex-shrink-0">
                  <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                    schedulerStatus?.is_running ? 'bg-green-500' : 'bg-gray-400'
                  }`}>
                    <span className="text-white text-sm font-bold">S</span>
                  </div>
                </div>
                <div className="ml-5 w-0 flex-1">
                  <dl>
                    <dt className="text-sm font-medium text-gray-500 truncate">
                      Scheduler Status
                    </dt>
                    <dd className="text-lg font-medium text-gray-900">
                      {schedulerStatus?.is_running ? 'Running' : 'Stopped'}
                    </dd>
                    <dd className="text-sm text-gray-500">
                      Active tasks: {schedulerStatus?.active_tasks?.length || 0}
                    </dd>
                  </dl>
                </div>
              </div>
            </div>
          </div>

          {/* QuickBooks Status */}
          <div className="bg-white overflow-hidden shadow rounded-lg">
            <div className="p-5">
              <div className="flex items-center">
                <div className="flex-shrink-0">
                  <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                    quickbooksStatus?.status === 'connected' ? 'bg-green-500' : 'bg-red-500'
                  }`}>
                    <span className="text-white text-sm font-bold">Q</span>
                  </div>
                </div>
                <div className="ml-5 w-0 flex-1">
                  <dl>
                    <dt className="text-sm font-medium text-gray-500 truncate">
                      QuickBooks Status
                    </dt>
                    <dd className="text-lg font-medium text-gray-900">
                      {quickbooksStatus?.status || 'Unknown'}
                    </dd>
                    <dd className="text-sm text-gray-500">
                      {quickbooksStatus?.message || 'Not configured'}
                    </dd>
                  </dl>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Features Overview */}
        <div className="bg-white shadow rounded-lg mb-8">
          <div className="px-4 py-5 sm:p-6">
            <h3 className="text-lg leading-6 font-medium text-gray-900 mb-4">
              System Features
            </h3>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              {systemInfo?.features && Object.entries(systemInfo.features).map(([feature, enabled]) => (
                <div key={feature} className="flex items-center">
                  <div className={`w-3 h-3 rounded-full mr-2 ${
                    enabled ? 'bg-green-500' : 'bg-gray-300'
                  }`}></div>
                  <span className="text-sm text-gray-700 capitalize">
                    {feature.replace(/_/g, ' ')}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Actions */}
        <div className="bg-white shadow rounded-lg">
          <div className="px-4 py-5 sm:p-6">
            <h3 className="text-lg leading-6 font-medium text-gray-900 mb-4">
              Quick Actions
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <button
                onClick={toggleScheduler}
                className={`font-medium py-2 px-4 rounded-md transition-colors ${
                  schedulerStatus?.is_running 
                    ? 'bg-red-600 hover:bg-red-700 text-white' 
                    : 'bg-green-600 hover:bg-green-700 text-white'
                }`}
              >
                {schedulerStatus?.is_running ? 'Stop Scheduler' : 'Start Scheduler'}
              </button>

              <button
                onClick={triggerManualProcessing}
                className="bg-indigo-600 hover:bg-indigo-700 text-white font-medium py-2 px-4 rounded-md transition-colors"
              >
                Manual Processing
              </button>
              
              <button
                onClick={loadDashboardData}
                className="bg-gray-600 hover:bg-gray-700 text-white font-medium py-2 px-4 rounded-md transition-colors"
              >
                Refresh Status
              </button>
              
              <button
                onClick={() => window.open('/docs', '_blank')}
                className="bg-green-600 hover:bg-green-700 text-white font-medium py-2 px-4 rounded-md transition-colors"
              >
                API Documentation
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};