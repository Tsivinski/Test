/**
 * Запрос сброса пароля (письмо с токеном на стороне API пока может не отправляться).
 */
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { AxiosError } from 'axios';
import toast from 'react-hot-toast';
import { api } from '../services/api';
import { API_UNAVAILABLE_MESSAGE } from '../utils/apiErrors';
import './Auth.css';

export const ForgotPassword: React.FC = () => {
  const [email, setEmail] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [sent, setSent] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim()) {
      toast.error('Укажите email');
      return;
    }
    setIsLoading(true);
    try {
      await api.requestPasswordReset(email.trim());
      setSent(true);
      toast.success('Если аккаунт существует, инструкции отправлены на почту');
    } catch (err) {
      const ax = err as AxiosError<{ detail?: string }>;
      toast.error(
        ax.code === 'ERR_NETWORK'
          ? API_UNAVAILABLE_MESSAGE
          : typeof ax.response?.data?.detail === 'string'
            ? ax.response.data.detail
            : 'Не удалось отправить запрос',
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <div className="auth-card">
        <div className="auth-header">
          <h1>PDF Check</h1>
          <p>Восстановление пароля</p>
        </div>

        {sent ? (
          <p className="auth-footer" style={{ textAlign: 'center' }}>
            Проверьте почту.{' '}
            <Link to="/login" className="link">
              Вернуться ко входу
            </Link>
          </p>
        ) : (
          <form onSubmit={handleSubmit} className="auth-form">
            <div className="form-group">
              <label className="label" htmlFor="forgot-email">
                Электронная почта
              </label>
              <input
                id="forgot-email"
                type="email"
                className="input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Укажите email аккаунта"
                disabled={isLoading}
                required
                autoComplete="email"
              />
            </div>
            <button type="submit" className="btn btn-primary btn-full" disabled={isLoading}>
              {isLoading ? 'Отправка…' : 'Сбросить пароль'}
            </button>
          </form>
        )}

        <div className="auth-footer">
          <Link to="/login" className="link">
            ← Назад ко входу
          </Link>
        </div>
      </div>
    </div>
  );
};
