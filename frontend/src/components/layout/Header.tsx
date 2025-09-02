import React, { useState, useRef, useEffect } from 'react';
import { Link } from 'react-router-dom';

// Types for the component props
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

interface HeaderProps {
  user?: User;
  notifications: Notification[];
  quickBooksStatus: QuickBooksStatus;
  systemHealth: SystemHealth;
  onUserMenuAction: (action: 'profile' | 'settings' | 'logout') => void;
  onNotificationClick: (notification: Notification) => void;
  onMarkAllNotificationsRead: () => void;
  onQuickBooksConnect: () => void;
  onQuickBooksDisconnect: () => void;
  onRefreshHealth: () => void;
}

const Header: React.FC<HeaderProps> = ({
  user,
  notifications,
  quickBooksStatus,
  systemHealth,
  onUserMenuAction,
  onNotificationClick,
  onMarkAllNotificationsRead,
  onQuickBooksConnect,
  onQuickBooksDisconnect,
  onRefreshHealth,
}) => {
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [showHealthDetails, setShowHealthDetails] = useState(false);
  
  const userMenuRef = useRef<HTMLDivElement>(null);
  const notificationsRef = useRef<HTMLDivElement>(null);
  const healthRef = useRef<HTMLDivElement>(null);

  // Close dropdowns when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (userMenuRef.current && !userMenuRef.current.contains(event.target as Node)) {
        setShowUserMenu(false);
      }
      if (notificationsRef.current && !notificationsRef.current.contains(event.target as Node)) {
        setShowNotifications(false);
      }
      if (healthRef.current && !healthRef.current.contains(event.target as Node)) {
        setShowHealthDetails(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const unreadNotifications = notifications.filter(n => !n.read);
  
  const getHealthStatusColor = (status: string) => {
    switch (status) {
      case 'healthy': return 'text-green-500';
      case 'warning': return 'text-yellow-500';
      case 'error': return 'text-red-500';
      default: return 'text-gray-500';
    }
  };

  const getHealthStatusIcon = (status: string) => {
    switch (status) {
      case 'healthy': return '●';
      case 'warning': return '⚠';
      case 'error': return '●';
      default: return '●';
    }
  };

  const formatTimestamp = (timestamp: string) => {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    
    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffMins < 1440) return `${Math.floor(diffMins / 60)}h ago`;
    return date.toLocaleDateString();
  };

  return (
    <header className="bg-white shadow-sm border-b border-gray-200 px-4 py-3">
      <div className="flex items-center justify-between max-w-7xl mx-auto">
        {/* Left: Branding */}
        <div className="flex items-center space-x-4">
          <Link to="/" className="flex items-center space-x-2">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <span className="text-white font-bold text-sm">QB</span>
            </div>
            <span className="text-xl font-semibold text-gray-900">QBStandalone</span>
          </Link>
        </div>

        {/* Center: Status Indicators */}
        <div className="flex items-center space-x-6">
          {/* QuickBooks Status */}
          <div className="flex items-center space-x-2">
            <div className="flex items-center space-x-1">
              <div className={`w-2 h-2 rounded-full ${
                quickBooksStatus.connected ? 'bg-green-500' : 'bg-red-500'
              }`} />
              <span className="text-sm font-medium text-gray-700">QuickBooks</span>
            </div>
            {quickBooksStatus.connected ? (
              <div className="text-xs text-gray-500">
                {quickBooksStatus.companyName && (
                  <span className="block">{quickBooksStatus.companyName}</span>
                )}
                {quickBooksStatus.lastSync && (
                  <span>Last sync: {formatTimestamp(quickBooksStatus.lastSync)}</span>
                )}
                {quickBooksStatus.syncInProgress && (
                  <span className="text-blue-500">Syncing...</span>
                )}
              </div>
            ) : (
              <button
                onClick={onQuickBooksConnect}
                className="text-xs text-blue-600 hover:text-blue-800 underline"
              >
                Connect
              </button>
            )}
            {quickBooksStatus.error && (
              <span className="text-xs text-red-500" title={quickBooksStatus.error}>
                ⚠
              </span>
            )}
          </div>

          {/* System Health */}
          <div className="relative" ref={healthRef}>
            <button
              onClick={() => setShowHealthDetails(!showHealthDetails)}
              className="flex items-center space-x-1 hover:bg-gray-50 px-2 py-1 rounded"
            >
              <span className={`text-sm ${getHealthStatusColor(systemHealth.status)}`}>
                {getHealthStatusIcon(systemHealth.status)}
              </span>
              <span className="text-sm font-medium text-gray-700">System</span>
            </button>

            {/* Health Details Dropdown */}
            {showHealthDetails && (
              <div className="absolute top-full right-0 mt-1 w-64 bg-white rounded-lg shadow-lg border border-gray-200 py-2 z-50">
                <div className="px-3 py-2 border-b border-gray-100">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-gray-900">System Health</span>
                    <button
                      onClick={onRefreshHealth}
                      className="text-xs text-blue-600 hover:text-blue-800"
                    >
                      Refresh
                    </button>
                  </div>
                  <span className="text-xs text-gray-500">
                    Last check: {formatTimestamp(systemHealth.lastCheck)}
                  </span>
                </div>
                <div className="px-3 py-2 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-gray-700">Database</span>
                    <span className={`text-sm ${systemHealth.database ? 'text-green-500' : 'text-red-500'}`}>
                      {systemHealth.database ? '●' : '●'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-gray-700">Redis</span>
                    <span className={`text-sm ${systemHealth.redis ? 'text-green-500' : 'text-red-500'}`}>
                      {systemHealth.redis ? '●' : '●'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-gray-700">QuickBooks</span>
                    <span className={`text-sm ${systemHealth.quickbooks ? 'text-green-500' : 'text-red-500'}`}>
                      {systemHealth.quickbooks ? '●' : '●'}
                    </span>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right: Notifications and User Menu */}
        <div className="flex items-center space-x-4">
          {/* Notifications */}
          <div className="relative" ref={notificationsRef}>
            <button
              onClick={() => setShowNotifications(!showNotifications)}
              className="relative p-2 text-gray-600 hover:text-gray-900 hover:bg-gray-50 rounded-lg"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 17h5l-5 5v-5zM11 19H6.334c-.706 0-1.334-.895-1.334-2V9c0-3.866 3.582-7 8-7s8 3.134 8 7v8c0 1.105-.628 2-1.334 2H15" />
              </svg>
              {unreadNotifications.length > 0 && (
                <span className="absolute -top-1 -right-1 bg-red-500 text-white text-xs rounded-full h-5 w-5 flex items-center justify-center">
                  {unreadNotifications.length > 9 ? '9+' : unreadNotifications.length}
                </span>
              )}
            </button>

            {/* Notifications Dropdown */}
            {showNotifications && (
              <div className="absolute top-full right-0 mt-1 w-80 bg-white rounded-lg shadow-lg border border-gray-200 z-50">
                <div className="px-4 py-3 border-b border-gray-100">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-gray-900">Notifications</span>
                    {unreadNotifications.length > 0 && (
                      <button
                        onClick={onMarkAllNotificationsRead}
                        className="text-xs text-blue-600 hover:text-blue-800"
                      >
                        Mark all read
                      </button>
                    )}
                  </div>
                </div>
                <div className="max-h-96 overflow-y-auto">
                  {notifications.length === 0 ? (
                    <div className="px-4 py-6 text-center text-gray-500">
                      No notifications
                    </div>
                  ) : (
                    notifications.slice(0, 10).map((notification) => (
                      <div
                        key={notification.id}
                        onClick={() => onNotificationClick(notification)}
                        className={`px-4 py-3 border-b border-gray-50 hover:bg-gray-50 cursor-pointer ${
                          !notification.read ? 'bg-blue-50' : ''
                        }`}
                      >
                        <div className="flex items-start space-x-3">
                          <div className={`w-2 h-2 rounded-full mt-2 ${
                            notification.type === 'error' ? 'bg-red-500' :
                            notification.type === 'warning' ? 'bg-yellow-500' :
                            notification.type === 'success' ? 'bg-green-500' :
                            'bg-blue-500'
                          }`} />
                          <div className="flex-1 min-w-0">
                            <p className="text-sm font-medium text-gray-900 truncate">
                              {notification.title}
                            </p>
                            <p className="text-sm text-gray-600 line-clamp-2">
                              {notification.message}
                            </p>
                            <p className="text-xs text-gray-500 mt-1">
                              {formatTimestamp(notification.timestamp)}
                            </p>
                          </div>
                        </div>
                      </div>
                    ))
                  )}
                </div>
                {notifications.length > 10 && (
                  <div className="px-4 py-2 border-t border-gray-100">
                    <Link
                      to="/notifications"
                      className="text-sm text-blue-600 hover:text-blue-800"
                    >
                      View all notifications
                    </Link>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* User Menu */}
          {user && (
            <div className="relative" ref={userMenuRef}>
              <button
                onClick={() => setShowUserMenu(!showUserMenu)}
                className="flex items-center space-x-2 p-2 text-gray-600 hover:text-gray-900 hover:bg-gray-50 rounded-lg"
              >
                {user.avatarUrl ? (
                  <img
                    src={user.avatarUrl}
                    alt={user.name}
                    className="w-6 h-6 rounded-full"
                  />
                ) : (
                  <div className="w-6 h-6 bg-gray-300 rounded-full flex items-center justify-center">
                    <span className="text-xs font-medium text-gray-700">
                      {user.name.charAt(0).toUpperCase()}
                    </span>
                  </div>
                )}
                <span className="text-sm font-medium hidden md:block">{user.name}</span>
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                </svg>
              </button>

              {/* User Menu Dropdown */}
              {showUserMenu && (
                <div className="absolute top-full right-0 mt-1 w-56 bg-white rounded-lg shadow-lg border border-gray-200 py-1 z-50">
                  <div className="px-4 py-3 border-b border-gray-100">
                    <p className="text-sm font-medium text-gray-900">{user.name}</p>
                    <p className="text-xs text-gray-500">{user.email}</p>
                    <p className="text-xs text-gray-500 capitalize">{user.role}</p>
                  </div>
                  <button
                    onClick={() => {
                      onUserMenuAction('profile');
                      setShowUserMenu(false);
                    }}
                    className="w-full text-left px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
                  >
                    Profile
                  </button>
                  <button
                    onClick={() => {
                      onUserMenuAction('settings');
                      setShowUserMenu(false);
                    }}
                    className="w-full text-left px-4 py-2 text-sm text-gray-700 hover:bg-gray-50"
                  >
                    Settings
                  </button>
                  <div className="border-t border-gray-100 my-1" />
                  <button
                    onClick={() => {
                      onUserMenuAction('logout');
                      setShowUserMenu(false);
                    }}
                    className="w-full text-left px-4 py-2 text-sm text-red-600 hover:bg-red-50"
                  >
                    Sign out
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
};

export default Header;