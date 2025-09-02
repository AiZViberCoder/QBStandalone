import React, { useState } from 'react';

interface SettingsSection {
  id: string;
  name: string;
  description: string;
}

const settingsSections: SettingsSection[] = [
  {
    id: 'general',
    name: 'General',
    description: 'Basic application settings',
  },
  {
    id: 'invoicing',
    name: 'Invoicing',
    description: 'Invoice generation settings',
  },
  {
    id: 'quickbooks',
    name: 'QuickBooks',
    description: 'QuickBooks integration settings',
  },
  {
    id: 'notifications',
    name: 'Notifications',
    description: 'Email and system notifications',
  },
];

export const Settings: React.FC = () => {
  const [activeSection, setActiveSection] = useState('general');

  return (
    <div className="min-h-screen bg-gray-100">
      <div className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
        <div className="px-4 py-6 sm:px-0">
          <div className="bg-white shadow rounded-lg">
            <div className="px-4 py-5 sm:p-6">
              <h1 className="text-2xl font-bold text-gray-900 mb-6">Settings</h1>
              
              <div className="flex">
                {/* Sidebar */}
                <div className="w-64 pr-8">
                  <nav className="space-y-1">
                    {settingsSections.map((section) => (
                      <button
                        key={section.id}
                        onClick={() => setActiveSection(section.id)}
                        className={`w-full text-left px-3 py-2 rounded-md text-sm font-medium ${
                          activeSection === section.id
                            ? 'bg-blue-50 text-blue-700 border-blue-200'
                            : 'text-gray-600 hover:bg-gray-50'
                        }`}
                      >
                        <div>{section.name}</div>
                        <div className="text-xs text-gray-500">{section.description}</div>
                      </button>
                    ))}
                  </nav>
                </div>

                {/* Content */}
                <div className="flex-1">
                  <div className="border-l border-gray-200 pl-8">
                    {activeSection === 'general' && (
                      <div>
                        <h2 className="text-lg font-medium text-gray-900 mb-4">General Settings</h2>
                        <div className="space-y-4">
                          <div>
                            <label className="block text-sm font-medium text-gray-700">
                              Application Name
                            </label>
                            <input
                              type="text"
                              className="mt-1 block w-full border border-gray-300 rounded-md px-3 py-2"
                              defaultValue="UFlow Invoicing System"
                            />
                          </div>
                          <div>
                            <label className="block text-sm font-medium text-gray-700">
                              Time Zone
                            </label>
                            <select className="mt-1 block w-full border border-gray-300 rounded-md px-3 py-2">
                              <option>UTC</option>
                              <option>America/New_York</option>
                              <option>America/Chicago</option>
                              <option>America/Los_Angeles</option>
                            </select>
                          </div>
                        </div>
                      </div>
                    )}

                    {activeSection === 'invoicing' && (
                      <div>
                        <h2 className="text-lg font-medium text-gray-900 mb-4">Invoicing Settings</h2>
                        <div className="space-y-4">
                          <div>
                            <label className="flex items-center">
                              <input type="checkbox" className="mr-2" />
                              <span className="text-sm text-gray-700">Auto-generate invoices</span>
                            </label>
                          </div>
                          <div>
                            <label className="flex items-center">
                              <input type="checkbox" className="mr-2" />
                              <span className="text-sm text-gray-700">Require approval for all invoices</span>
                            </label>
                          </div>
                        </div>
                      </div>
                    )}

                    {activeSection === 'quickbooks' && (
                      <div>
                        <h2 className="text-lg font-medium text-gray-900 mb-4">QuickBooks Integration</h2>
                        <div className="space-y-4">
                          <div className="bg-yellow-50 border border-yellow-200 rounded-md p-4">
                            <p className="text-sm text-yellow-800">
                              QuickBooks integration settings are managed in the QuickBooks Integration page.
                            </p>
                          </div>
                        </div>
                      </div>
                    )}

                    {activeSection === 'notifications' && (
                      <div>
                        <h2 className="text-lg font-medium text-gray-900 mb-4">Notification Settings</h2>
                        <div className="space-y-4">
                          <div>
                            <label className="flex items-center">
                              <input type="checkbox" className="mr-2" />
                              <span className="text-sm text-gray-700">Email notifications</span>
                            </label>
                          </div>
                          <div>
                            <label className="flex items-center">
                              <input type="checkbox" className="mr-2" />
                              <span className="text-sm text-gray-700">Desktop notifications</span>
                            </label>
                          </div>
                        </div>
                      </div>
                    )}

                    <div className="mt-6 pt-6 border-t border-gray-200">
                      <button className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700">
                        Save Changes
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Settings;