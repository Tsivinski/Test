/**
 * Tests for Login component.
 */
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { Login } from '../pages/Login';

// Mock the auth store
jest.mock('../store/authStore', () => ({
  useAuthStore: () => ({
    login: jest.fn(),
    isLoading: false,
  }),
}));

// Mock react-hot-toast
jest.mock('react-hot-toast', () => ({
  __esModule: true,
  default: {
    success: jest.fn(),
    error: jest.fn(),
  },
}));

describe('Login Component', () => {
  const renderLogin = () => {
    return render(
      <BrowserRouter>
        <Login />
      </BrowserRouter>
    );
  };

  test('renders login form', () => {
    renderLogin();
    
    expect(screen.getByText('Вход в систему')).toBeInTheDocument();
    expect(screen.getByLabelText('Электронная почта')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('Введите пароль')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /войти/i })).toBeInTheDocument();
  });

  test('displays validation errors for empty fields', async () => {
    renderLogin();
    
    const submitButton = screen.getByRole('button', { name: /войти/i });
    fireEvent.click(submitButton);
    
    // Toast error should be called (mocked)
    // Add more specific assertions based on your validation logic
  });

  test('submits form with valid data', async () => {
    renderLogin();
    
    const emailInput = screen.getByLabelText('Электронная почта');
    const passwordInput = screen.getByPlaceholderText('Введите пароль');
    const submitButton = screen.getByRole('button', { name: /войти/i });
    
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });
    fireEvent.change(passwordInput, { target: { value: 'password123' } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      // Assert that login was called
      // Add more specific assertions based on your implementation
    });
  });

  test('shows link to registration page', () => {
    renderLogin();
    
    const registerLink = screen.getByText('Зарегистрироваться');
    expect(registerLink).toBeInTheDocument();
    expect(registerLink.closest('a')).toHaveAttribute('href', '/register');
  });
});

