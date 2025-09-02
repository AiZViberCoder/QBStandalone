import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

interface User {
  username: string;
  role: string;
  permissions: string[];
}

interface AuthState {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  refreshAuth: () => Promise<void>;
  checkAuth: () => Promise<boolean>;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      isLoading: false,

      login: async (username: string, password: string) => {
        set({ isLoading: true });
        
        try {
          const response = await axios.post(`${API_BASE_URL}/api/v1/auth/login`, {
            username,
            password
          });

          const { access_token, refresh_token, user } = response.data;

          set({
            user,
            accessToken: access_token,
            refreshToken: refresh_token,
            isAuthenticated: true,
            isLoading: false
          });

          // Set default authorization header
          axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;

        } catch (error) {
          set({ isLoading: false });
          throw new Error('Invalid credentials');
        }
      },

      logout: () => {
        set({
          user: null,
          accessToken: null,
          refreshToken: null,
          isAuthenticated: false,
          isLoading: false
        });
        
        // Remove authorization header
        delete axios.defaults.headers.common['Authorization'];
      },

      refreshAuth: async () => {
        const { refreshToken } = get();
        
        if (!refreshToken) {
          throw new Error('No refresh token available');
        }

        try {
          const response = await axios.post(`${API_BASE_URL}/api/v1/auth/refresh`, {
            refresh_token: refreshToken
          });

          const { access_token } = response.data;

          set({
            accessToken: access_token
          });

          // Update authorization header
          axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;

        } catch (error) {
          // Refresh failed, logout user
          get().logout();
          throw new Error('Session expired');
        }
      },

      checkAuth: async () => {
        const { accessToken } = get();
        
        if (!accessToken) {
          return false;
        }

        try {
          // Set header for this request
          axios.defaults.headers.common['Authorization'] = `Bearer ${accessToken}`;
          
          const response = await axios.get(`${API_BASE_URL}/api/v1/auth/me`);
          
          if (response.data) {
            set({
              user: response.data,
              isAuthenticated: true
            });
            return true;
          }
          
          return false;
        } catch (error) {
          // Try to refresh token
          try {
            await get().refreshAuth();
            return true;
          } catch (refreshError) {
            get().logout();
            return false;
          }
        }
      }
    }),
    {
      name: 'auth-store',
      partialize: (state) => ({
        user: state.user,
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        isAuthenticated: state.isAuthenticated
      })
    }
  )
);