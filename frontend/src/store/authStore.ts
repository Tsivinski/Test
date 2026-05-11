/**
 * Authentication store using Zustand.
 */
import { create } from 'zustand';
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
      console.error('Logout error:', error);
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
      console.error('Load user error:', error);
      clearTokens();
      set({ user: null, isAuthenticated: false, isLoading: false });
    }
  },

  setUser: (user: User | null) => {
    set({ user, isAuthenticated: !!user });
  },
}));
