/**
 * Tests for auth store.
 */
import { renderHook, act } from '@testing-library/react';
import { useAuthStore } from '../store/authStore';

// Mock the API
jest.mock('../services/api', () => ({
  api: {
    login: jest.fn(),
    register: jest.fn(),
    logout: jest.fn(),
    getCurrentUser: jest.fn(),
  },
}));

describe('Auth Store', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  test('initial state is correct', () => {
    const { result } = renderHook(() => useAuthStore());
    
    expect(result.current.user).toBeNull();
    expect(result.current.isAuthenticated).toBe(false);
  });

  test('setUser updates user and isAuthenticated', () => {
    const { result } = renderHook(() => useAuthStore());
    
    const mockUser = {
      id: '1',
      email: 'test@example.com',
      role: 'user' as const,
      company_id: '1',
      is_active: true,
      email_verified: true,
      created_at: new Date().toISOString(),
    };
    
    act(() => {
      result.current.setUser(mockUser);
    });
    
    expect(result.current.user).toEqual(mockUser);
    expect(result.current.isAuthenticated).toBe(true);
  });

  test('setUser with null clears authentication', () => {
    const { result } = renderHook(() => useAuthStore());
    
    act(() => {
      result.current.setUser(null);
    });
    
    expect(result.current.user).toBeNull();
    expect(result.current.isAuthenticated).toBe(false);
  });
});

