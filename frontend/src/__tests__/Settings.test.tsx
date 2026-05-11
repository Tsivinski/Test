import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { Settings } from '../pages/Settings';
import { useAuthStore } from '../store/authStore';
import { api } from '../services/api';

jest.mock('../store/authStore');
jest.mock('../services/api');

const mockApi = api as jest.Mocked<typeof api>;

const mockUseAuthStore = useAuthStore as jest.MockedFunction<typeof useAuthStore>;

describe('Settings Page', () => {
  beforeEach(() => {
    mockApi.getCurrentCompany.mockResolvedValue({
      id: 1,
      name: 'Test Co',
      settings: {},
      is_active: true,
      created_at: new Date().toISOString(),
      updated_at: null,
      created_by: null,
    });
    mockApi.getAiSettingsList.mockResolvedValue([]);
    mockApi.getSystemSettingsList.mockResolvedValue([]);
    mockApi.getRateLimitingSettings.mockResolvedValue([]);
    mockUseAuthStore.mockReturnValue({
      user: {
        id: 1,
        name: 'Test User',
        email: 'test@example.com',
        role: 'admin',
      },
      isAuthenticated: true,
      isLoading: false,
      login: jest.fn(),
      register: jest.fn(),
      logout: jest.fn(),
      loadUser: jest.fn(),
      setUser: jest.fn(),
    });
  });

  it('renders settings page correctly', () => {
    render(
      <BrowserRouter>
        <Settings />
      </BrowserRouter>
    );

    expect(screen.getByText('Настройки')).toBeInTheDocument();
  });

  it('shows all tabs for admin user', () => {
    render(
      <BrowserRouter>
        <Settings />
      </BrowserRouter>
    );

    expect(screen.getByText('👤 Пользователь')).toBeInTheDocument();
    expect(screen.getByText('🏢 Компания')).toBeInTheDocument();
    expect(screen.getByText('⚙️ Система')).toBeInTheDocument();
    expect(screen.getByText('🤖 ИИ')).toBeInTheDocument();
  });

  it('switches tabs correctly', async () => {
    render(
      <BrowserRouter>
        <Settings />
      </BrowserRouter>
    );

    const aiTab = screen.getByRole('button', { name: '🤖 ИИ' });
    fireEvent.click(aiTab);

    await waitFor(() => {
      expect(aiTab.classList.contains('tab-btn-active')).toBe(true);
    });
  });

  it('hides admin tabs for non-admin users', () => {
    mockUseAuthStore.mockReturnValue({
      user: {
        id: 1,
        name: 'Test User',
        email: 'test@example.com',
        role: 'user',
      },
      isAuthenticated: true,
      isLoading: false,
      login: jest.fn(),
      register: jest.fn(),
      logout: jest.fn(),
      loadUser: jest.fn(),
      setUser: jest.fn(),
    });

    render(
      <BrowserRouter>
        <Settings />
      </BrowserRouter>
    );

    expect(screen.queryByText('⚙️ Система')).not.toBeInTheDocument();
    expect(screen.queryByText('🤖 ИИ')).not.toBeInTheDocument();
  });
});
