/**
 * Login page component.
 */
import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { AxiosError } from 'axios';
import { useAuthStore } from '../store/authStore';
import toast from 'react-hot-toast';
import { API_UNAVAILABLE_MESSAGE, isAxiosNetworkError } from '../utils/apiErrors';

function loginErrorMessage(error: unknown): string {
  if (isAxiosNetworkError(error)) {
    return API_UNAVAILABLE_MESSAGE;
  }
  const ax = error as AxiosError<{ detail?: string | Array<{ msg?: string }>; message?: string }>;
  const data = ax.response?.data;
  if (typeof data?.detail === 'string') {
    return data.detail;
  }
  const details = data?.detail;
  if (Array.isArray(details)) {
    return details.map((item) => item?.msg ?? String(item)).join(', ');
  }
  if (data?.message) {
    return data.message;
  }
  return 'Ошибка входа';
}

export const Login: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  
  const { login } = useAuthStore();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!email || !password) {
      toast.error('Заполните все поля');
      return;
    }

    setIsLoading(true);
    
    try {
      await login(email, password, rememberMe);
      toast.success('Вход выполнен успешно!');
      navigate('/');
    } catch (error: unknown) {
      console.error('Login error:', error);
      toast.error(loginErrorMessage(error));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <div className="auth-card">
        <div className="auth-header">
          <h1>PDF Check</h1>
          <p>Вход в систему</p>
        </div>

        <form onSubmit={handleSubmit} className="auth-form">
          <div className="form-group">
            <label className="label" htmlFor="login-email">
              Электронная почта
            </label>
            <input
              id="login-email"
              type="email"
              className="input"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Введите email"
              disabled={isLoading}
              required
              autoComplete="email"
            />
          </div>

          <div className="form-group">
            <label className="label" htmlFor="login-password">
              <span>Пароль</span>
              <Link to="/forgot-password" className="forgot-link">
                Забыли пароль?
              </Link>
            </label>
            <input
              id="login-password"
              type="password"
              className="input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Введите пароль"
              disabled={isLoading}
              required
              autoComplete="current-password"
            />
          </div>

          <div className="form-group">
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
              />
              <span>Запомнить меня</span>
            </label>
          </div>

          <button
            type="submit"
            className="btn btn-primary btn-full"
            disabled={isLoading}
          >
            {isLoading ? 'Вход...' : 'Войти'}
          </button>
        </form>

        <div className="auth-footer">
          <p>
            Нет аккаунта?{' '}
            <Link to="/register" className="link">
              Зарегистрироваться
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

