import React, { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { X } from 'lucide-react';
import { api } from '../../services/api';
import { axiosApiErrorMessage } from '../../utils/apiErrors';
import { AdminUserRow } from './UserTable';
import './AdminUserModal.css';

export type CompanyOption = { id: number; name: string };

interface AdminUserModalProps {
  open: boolean;
  mode: 'create' | 'edit';
  user: AdminUserRow | null;
  companies: CompanyOption[];
  onClose: () => void;
  onSaved: () => void;
}

export const AdminUserModal: React.FC<AdminUserModalProps> = ({
  open,
  mode,
  user,
  companies,
  onClose,
  onSaved,
}) => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [phone, setPhone] = useState('');
  const [role, setRole] = useState<'user' | 'vip' | 'admin'>('user');
  const [companyId, setCompanyId] = useState(0);
  const [isActive, setIsActive] = useState(true);
  const [telegramId, setTelegramId] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) {
      return;
    }
    const defaultCo = companies[0]?.id ?? 0;
    if (mode === 'edit' && user) {
      setEmail(user.email === '—' ? '' : user.email);
      setPassword('');
      setFirstName(user.first_name ?? '');
      setLastName(user.last_name ?? '');
      setPhone(user.phone ?? '');
      setRole(user.role);
      setCompanyId(user.company_id || defaultCo);
      setIsActive(user.is_active);
      setTelegramId(user.telegram_id != null ? String(user.telegram_id) : '');
    } else {
      setEmail('');
      setPassword('');
      setFirstName('');
      setLastName('');
      setPhone('');
      setRole('user');
      setCompanyId(defaultCo);
      setIsActive(true);
      setTelegramId('');
    }
  }, [open, mode, user, companies]);

  if (!open) {
    return null;
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!companyId && companies.length) {
      toast.error('Выберите компанию');
      return;
    }
    const t = telegramId.trim();
    let telegramPayload: number | null | undefined;
    if (t === '') {
      telegramPayload = mode === 'edit' ? null : undefined;
    } else {
      if (!/^\d+$/.test(t)) {
        toast.error('Telegram ID — только цифры');
        setSaving(false);
        return;
      }
      const n = Number(t);
      if (!Number.isSafeInteger(n) || n <= 0) {
        toast.error('Некорректный Telegram ID');
        setSaving(false);
        return;
      }
      telegramPayload = n;
    }

    setSaving(true);
    try {
      if (mode === 'create') {
        if (!email.trim()) {
          toast.error('Укажите email');
          setSaving(false);
          return;
        }
        if (!password || password.length < 4) {
          toast.error('Пароль не менее 4 символов');
          setSaving(false);
          return;
        }
        await api.createUser({
          email: email.trim(),
          password,
          first_name: firstName.trim() || undefined,
          last_name: lastName.trim() || undefined,
          phone: phone.trim() || undefined,
          company_id: companyId,
          role,
          ...(telegramPayload !== undefined ? { telegram_id: telegramPayload } : {}),
        });
        toast.success('Пользователь создан');
      } else if (user) {
        await api.updateUser(user.id, {
          email: email.trim() || undefined,
          first_name: firstName.trim() || undefined,
          last_name: lastName.trim() || undefined,
          phone: phone.trim() || undefined,
          role,
          company_id: companyId,
          is_active: isActive,
          is_blocked: !isActive,
          telegram_id: telegramPayload,
        });
        toast.success('Сохранено');
      }
      onSaved();
      onClose();
    } catch (err: unknown) {
      toast.error(axiosApiErrorMessage(err, 'Не удалось сохранить'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="admin-modal-overlay" role="dialog" aria-modal="true">
      <div className="admin-modal">
        <div className="admin-modal-header">
          <h2>{mode === 'create' ? 'Новый пользователь' : 'Редактирование пользователя'}</h2>
          <button type="button" className="admin-modal-close" onClick={onClose} aria-label="Закрыть">
            <X size={22} strokeWidth={1.75} />
          </button>
        </div>
        <form onSubmit={handleSubmit} className="admin-modal-form">
          {mode === 'create' && (
            <>
              <div className="form-group">
                <label className="form-label">Email</label>
                <input
                  type="email"
                  className="form-input"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  autoComplete="off"
                />
              </div>
              <div className="form-group">
                <label className="form-label">Пароль</label>
                <input
                  type="password"
                  className="form-input"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={4}
                  autoComplete="new-password"
                />
              </div>
            </>
          )}
          {mode === 'edit' && (
            <div className="form-group">
              <label className="form-label">Email</label>
              <input
                type="email"
                className="form-input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoComplete="off"
              />
            </div>
          )}
          <div className="form-group">
            <label className="form-label">Имя</label>
            <input
              type="text"
              className="form-input"
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Фамилия</label>
            <input
              type="text"
              className="form-input"
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Телефон</label>
            <input
              type="text"
              className="form-input"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Telegram ID</label>
            <input
              type="text"
              className="form-input"
              value={telegramId}
              onChange={(e) => setTelegramId(e.target.value)}
              placeholder="Только цифры; пусто — отвязать (при редактировании)"
              autoComplete="off"
            />
          </div>
          <div className="form-group">
            <label className="form-label">Роль</label>
            <select
              className="form-input"
              value={role}
              onChange={(e) => setRole(e.target.value as 'user' | 'vip' | 'admin')}
            >
              <option value="user">Пользователь</option>
              <option value="vip">VIP</option>
              <option value="admin">Администратор</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Компания</label>
            <select
              className="form-input"
              value={companyId || ''}
              onChange={(e) => setCompanyId(Number(e.target.value))}
            >
              {companies.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          {mode === 'edit' && (
            <div className="form-group">
              <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <input
                  type="checkbox"
                  checked={isActive}
                  onChange={(e) => setIsActive(e.target.checked)}
                />
                Активен
              </label>
            </div>
          )}
          <div className="admin-modal-actions">
            <button type="button" className="btn btn-secondary" onClick={onClose} disabled={saving}>
              Отмена
            </button>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? 'Сохранение…' : 'Сохранить'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
