/**
 * Authentication store using Zustand.
 */
import { create } from 'zustand';
import { AxiosError } from 'axios';
import { User } from '../types';
import { api } from '../services/api';
import { setTokens, clearTokens, getAccessToken } from '../utils/tokenStorage';

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string, rememberMe?: boolean) => Promise<void>;
  register: (data: any, rememberMe?: boolean) => Promise<void>;
  logout: () => Promise<void>;
  loadUser: () => Promise<void>;
  setUser: (user: User | null) => void;
}

function shouldLogAuthError(error: unknown): boolean {
  const axiosError = error as AxiosError | undefined;
  const status = axiosError?.response?.status;
  // 401/403 часто ожидаемы при протухшем токене или после logout.
  return status !== 401 && status !== 403;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: false,
  isLoading: true,

  login: async (email: string, password: string, rememberMe = true) => {
    try {
      const tokens = await api.login(email, password);
      setTokens(tokens.access_token, tokens.refresh_token, rememberMe);

      const user = await api.getCurrentUser();
      set({ user, isAuthenticated: true });
    } catch (error) {
      console.error('Login error:', error);
      throw error;
    }
  },

  register: async (data: any, rememberMe = true) => {
    try {
      const tokens = await api.register(data);
      setTokens(tokens.access_token, tokens.refresh_token, rememberMe);

      const user = await api.getCurrentUser();
      set({ user, isAuthenticated: true });
    } catch (error) {
      console.error('Register error:', error);
      throw error;
    }
  },

  logout: async () => {
    try {
      await api.logout();
    } catch (error) {
      if (shouldLogAuthError(error)) {
        console.error('Logout error:', error);
      }
    } finally {
      clearTokens();
      set({ user: null, isAuthenticated: false });
    }
  },

  loadUser: async () => {
    try {
      const token = getAccessToken();
      if (!token) {
        set({ isLoading: false });
        return;
      }

      const user = await api.getCurrentUser();
      set({ user, isAuthenticated: true, isLoading: false });
    } catch (error) {
      if (shouldLogAuthError(error)) {
        console.error('Load user error:', error);
      }
      clearTokens();
      set({ user: null, isAuthenticated: false, isLoading: false });
    }
  },

  setUser: (user: User | null) => {
    set({ user, isAuthenticated: !!user });
  },
}));
