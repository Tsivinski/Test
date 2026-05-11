import React, { useEffect, useState } from 'react';
import { AxiosError } from 'axios';
import { MessageCircle, X } from 'lucide-react';
import { useAuthStore } from '../../store/authStore';
import { User } from '../../types';
import { userRoleRu } from '../../utils/ruLabels';
import { api } from '../../services/api';
import toast from 'react-hot-toast';
import { axiosApiErrorMessage } from '../../utils/apiErrors';
import './UserSettings.css';
import '../admin/AdminUserModal.css';

export const UserSettings: React.FC = () => {
  const { user, setUser } = useAuthStore();
  const isAdmin = user?.role === 'admin';
  const [isEditing, setIsEditing] = useState(false);
  const [formData, setFormData] = useState({
    first_name: '',
    last_name: '',
    phone: '',
    role: 'user' as User['role'],
  });
  const [passwordData, setPasswordData] = useState({
    currentPassword: '',
    newPassword: '',
    confirmPassword: '',
  });
  const [telegramModalOpen, setTelegramModalOpen] = useState(false);
  const [telegramIdInput, setTelegramIdInput] = useState('');
  const [telegramSaving, setTelegramSaving] = useState(false);

  useEffect(() => {
    setFormData({
      first_name: user?.first_name || '',
      last_name: user?.last_name || '',
      phone: user?.phone || '',
      role: (user?.role as User['role']) || 'user',
    });
  }, [user]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const payload: Record<string, unknown> = {
        first_name: formData.first_name || undefined,
        last_name: formData.last_name || undefined,
        phone: formData.phone || undefined,
      };
      if (isAdmin) {
        payload.role = formData.role;
      }
      const updated = await api.updateCurrentUser(payload as any);
      setUser({ ...updated, id: String(updated.id) } as User);
      toast.success('Профиль сохранён');
      setIsEditing(false);
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string | { msg?: string }[] }>;
      const d = ax.response?.data?.detail;
      const msg =
        typeof d === 'string'
          ? d
          : Array.isArray(d)
            ? d.map((x) => (typeof x === 'object' && x?.msg ? x.msg : String(x))).join(', ')
            : 'Не удалось сохранить профиль';
      toast.error(msg);
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (passwordData.newPassword !== passwordData.confirmPassword) {
      toast.error('Пароли не совпадают');
      return;
    }
    if (passwordData.newPassword.length < 4) {
      toast.error('Новый пароль слишком короткий');
      return;
    }
    try {
      await api.changePassword(passwordData.currentPassword, passwordData.newPassword);
      toast.success('Пароль изменён');
      setPasswordData({ currentPassword: '', newPassword: '', confirmPassword: '' });
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось сменить пароль',
      );
    }
  };

  const openTelegramModal = () => {
    setTelegramIdInput(user?.telegram_id != null ? String(user.telegram_id) : '');
    setTelegramModalOpen(true);
  };

  const handleSaveTelegram = async () => {
    const trimmed = telegramIdInput.trim();
    let tid: number | null = null;
    if (trimmed !== '') {
      if (!/^\d+$/.test(trimmed)) {
        toast.error('Telegram ID — только цифры (например из @userinfobot)');
        return;
      }
      tid = Number(trimmed);
      if (!Number.isSafeInteger(tid) || tid <= 0) {
        toast.error('Некорректный Telegram ID');
        return;
      }
    }
    setTelegramSaving(true);
    try {
      const updated = await api.updateCurrentUser({ telegram_id: tid } as any);
      setUser({ ...updated, id: String(updated.id) } as User);
      toast.success(tid == null ? 'Telegram отвязан' : 'Telegram привязан');
      setTelegramModalOpen(false);
    } catch (err: unknown) {
      toast.error(axiosApiErrorMessage(err, 'Не удалось сохранить Telegram ID'));
    } finally {
      setTelegramSaving(false);
    }
  };

  const telegramLinked = user?.telegram_id != null;

  return (
    <div className="user-settings-container">
      <div className="settings-section settings-section-profile">
        <div className="settings-section-head">
          <h3 className="settings-section-title">Профиль</h3>
          {!isEditing ? (
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setIsEditing(true)}
            >
              Редактировать
            </button>
          ) : (
            <div className="settings-section-head-actions">
              <button type="submit" form="profile-form" className="btn btn-primary">
                Сохранить
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setIsEditing(false);
                  setFormData({
                    first_name: user?.first_name || '',
                    last_name: user?.last_name || '',
                    phone: user?.phone || '',
                    role: (user?.role as User['role']) || 'user',
                  });
                }}
              >
                Отмена
              </button>
            </div>
          )}
        </div>
        <form id="profile-form" onSubmit={handleSaveProfile} className="settings-form">
          <div className="form-group">
            <label className="form-label">Имя</label>
            <input
              type="text"
              className="form-input"
              value={formData.first_name}
              onChange={(e) => setFormData({ ...formData, first_name: e.target.value })}
              disabled={!isEditing}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Фамилия</label>
            <input
              type="text"
              className="form-input"
              value={formData.last_name}
              onChange={(e) => setFormData({ ...formData, last_name: e.target.value })}
              disabled={!isEditing}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Телефон</label>
            <input
              type="text"
              className="form-input"
              value={formData.phone}
              onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
              disabled={!isEditing}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Электронная почта</label>
            <input type="email" className="form-input" value={user?.email || ''} disabled />
          </div>
          <div className="form-group">
            <label className="form-label">Роль</label>
            {isAdmin && isEditing ? (
              <select
                className="form-input"
                value={formData.role}
                onChange={(e) =>
                  setFormData({ ...formData, role: e.target.value as User['role'] })
                }
              >
                <option value="user">Пользователь</option>
                <option value="vip">VIP</option>
                <option value="admin">Администратор</option>
              </select>
            ) : (
              <input
                type="text"
                className="form-input"
                value={userRoleRu(user?.role)}
                disabled
              />
            )}
          </div>
          <div className="form-actions form-actions-profile-footer">
            {!isEditing ? (
              <p className="settings-hint-muted">
                Нажмите «Редактировать» в заголовке, чтобы изменить имя, телефон и др.
              </p>
            ) : (
              <p className="settings-hint-muted">Сохранить или отменить — кнопки вверху справа.</p>
            )}
          </div>
        </form>
      </div>

      <div className="settings-section">
        <h3 className="settings-section-title">Смена пароля</h3>
        <form onSubmit={handleChangePassword} className="settings-form">
          <div className="form-group">
            <label className="form-label">Текущий пароль</label>
            <input
              type="password"
              className="form-input"
              value={passwordData.currentPassword}
              onChange={(e) =>
                setPasswordData({ ...passwordData, currentPassword: e.target.value })
              }
              required
            />
          </div>
          <div className="form-group">
            <label className="form-label">Новый пароль</label>
            <input
              type="password"
              className="form-input"
              value={passwordData.newPassword}
              onChange={(e) =>
                setPasswordData({ ...passwordData, newPassword: e.target.value })
              }
              required
              minLength={4}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Подтверждение пароля</label>
            <input
              type="password"
              className="form-input"
              value={passwordData.confirmPassword}
              onChange={(e) =>
                setPasswordData({ ...passwordData, confirmPassword: e.target.value })
              }
              required
            />
          </div>
          <div className="form-actions">
            <button type="submit" className="btn btn-primary">
              Сменить пароль
            </button>
          </div>
        </form>
      </div>

      {isAdmin && (
        <div className="settings-section">
          <h3 className="settings-section-title">Интеграция с Telegram</h3>
          <p className="settings-description">
            Привяжите числовой Telegram ID (узнать можно у @userinfobot). После привязки бот сможет
            сопоставить ваш аккаунт.
          </p>
          <div className="telegram-status">
            <span
              className={`status-badge ${telegramLinked ? 'status-badge-active' : 'status-badge-inactive'}`}
            >
              {telegramLinked ? `Подключено: ${user?.telegram_id}` : 'Не подключено'}
            </span>
            <button type="button" className="btn btn-primary" onClick={openTelegramModal}>
              <MessageCircle size={18} style={{ marginRight: 6, verticalAlign: 'middle' }} />
              {telegramLinked ? 'Изменить / отвязать' : 'Привязать Telegram'}
            </button>
          </div>
        </div>
      )}

      {telegramModalOpen && isAdmin && (
        <div className="admin-modal-overlay" role="dialog" aria-modal="true">
          <div className="admin-modal">
            <div className="admin-modal-header">
              <h2>Telegram ID</h2>
              <button
                type="button"
                className="admin-modal-close"
                onClick={() => setTelegramModalOpen(false)}
                aria-label="Закрыть"
              >
                <X size={22} strokeWidth={1.75} />
              </button>
            </div>
            <div className="admin-modal-form">
              <div className="form-group">
                <label className="form-label">Ваш Telegram ID (только цифры)</label>
                <input
                  type="text"
                  className="form-input"
                  value={telegramIdInput}
                  onChange={(e) => setTelegramIdInput(e.target.value)}
                  placeholder="Например 123456789"
                />
              </div>
              <p className="settings-description" style={{ margin: 0 }}>
                Очистите поле и сохраните, чтобы отвязать аккаунт.
              </p>
              <div className="admin-modal-actions">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setTelegramModalOpen(false)}
                  disabled={telegramSaving}
                >
                  Отмена
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => void handleSaveTelegram()}
                  disabled={telegramSaving}
                >
                  {telegramSaving ? 'Сохранение…' : 'Сохранить'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
