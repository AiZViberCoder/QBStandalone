import React from 'react';
import { Outlet } from 'react-router-dom';
import Header from './Header';
import Navigation from './Navigation';

// Mock data types for the header props
interface User {
  id: string;
  name: string;
  email: string;
  role: string;
  avatarUrl?: string;
}

interface Notification {
  id: string;
  title: string;
  message: string;
  type: 'info' | 'warning' | 'error' | 'success';
  timestamp: string;
  read: boolean;
  actionUrl?: string;
}

interface QuickBooksStatus {
  connected: boolean;
  companyName?: string;
  lastSync?: string;
  syncInProgress: boolean;
  error?: string;
}

interface SystemHealth {
  status: 'healthy' | 'warning' | 'error';
  database: boolean;
  redis: boolean;
  quickbooks: boolean;
  lastCheck: string;
}

interface LayoutProps {
  children?: React.ReactNode;
}

const Layout: React.FC<LayoutProps> = ({ children }) => {
  // Mock data - in a real app, this would come from context/hooks
  const mockUser: User = {
    id: '1',
    name: 'John Doe',
    email: 'john.doe@company.com',
    role: 'admin',
  };

  const mockNotifications: Notification[] = [
    {
      id: '1',
      title: 'Invoice Approval Required',
      message: 'Invoice #INV-2024-001 requires your approval',
      type: 'info',
      timestamp: new Date(Date.now() - 30 * 60 * 1000).toISOString(),
      read: false,
    },
    {
      id: '2',
      title: 'QuickBooks Sync Complete',
      message: 'Successfully synced 15 transactions',
      type: 'success',
      timestamp: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(),
      read: true,
    },
  ];

  const mockQuickBooksStatus: QuickBooksStatus = {
    connected: true,
    companyName: 'Acme Corp',
    lastSync: new Date(Date.now() - 60 * 60 * 1000).toISOString(),
    syncInProgress: false,
  };

  const mockSystemHealth: SystemHealth = {
    status: 'healthy',
    database: true,
    redis: true,
    quickbooks: true,
    lastCheck: new Date().toISOString(),
  };

  // Mock handlers - in a real app, these would be connected to actual functionality
  const handleUserMenuAction = (action: 'profile' | 'settings' | 'logout') => {
    console.log('User menu action:', action);
    // TODO: Implement actual user menu actions
  };

  const handleNotificationClick = (notification: Notification) => {
    console.log('Notification clicked:', notification);
    // TODO: Implement notification handling
  };

  const handleMarkAllNotificationsRead = () => {
    console.log('Mark all notifications as read');
    // TODO: Implement mark all as read
  };

  const handleQuickBooksConnect = () => {
    console.log('Connect to QuickBooks');
    // TODO: Implement QuickBooks connection
  };

  const handleQuickBooksDisconnect = () => {
    console.log('Disconnect from QuickBooks');
    // TODO: Implement QuickBooks disconnection
  };

  const handleRefreshHealth = () => {
    console.log('Refresh system health');
    // TODO: Implement health refresh
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <Header
        user={mockUser}
        notifications={mockNotifications}
        quickBooksStatus={mockQuickBooksStatus}
        systemHealth={mockSystemHealth}
        onUserMenuAction={handleUserMenuAction}
        onNotificationClick={handleNotificationClick}
        onMarkAllNotificationsRead={handleMarkAllNotificationsRead}
        onQuickBooksConnect={handleQuickBooksConnect}
        onQuickBooksDisconnect={handleQuickBooksDisconnect}
        onRefreshHealth={handleRefreshHealth}
      />

      {/* Navigation */}
      <Navigation />

      {/* Main Content Area */}
      <main className="flex-1">
        <div className="max-w-7xl mx-auto">
          {/* Content Container with proper spacing */}
          <div className="px-4 sm:px-6 lg:px-8 py-6">
            {/* Page Content */}
            <div className="bg-white rounded-lg shadow-sm border border-gray-200 min-h-[calc(100vh-200px)]">
              <div className="p-6">
                {children || <Outlet />}
              </div>
            </div>
          </div>
        </div>
      </main>

      {/* Footer (optional) */}
      <footer className="bg-white border-t border-gray-200 mt-auto">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div className="text-sm text-gray-500">
              © 2024 QBStandalone. All rights reserved.
            </div>
            <div className="flex items-center space-x-6 text-sm text-gray-500">
              <a href="#" className="hover:text-gray-700 transition-colors">
                Documentation
              </a>
              <a href="#" className="hover:text-gray-700 transition-colors">
                Support
              </a>
              <a href="#" className="hover:text-gray-700 transition-colors">
                API Status
              </a>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default Layout;