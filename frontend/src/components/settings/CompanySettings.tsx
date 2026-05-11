import React, { useEffect, useState } from 'react';
import { AxiosError } from 'axios';
import toast from 'react-hot-toast';
import { useAuthStore } from '../../store/authStore';
import { api } from '../../services/api';
import { axiosApiErrorMessage } from '../../utils/apiErrors';
import './CompanySettings.css';

export const CompanySettings: React.FC = () => {
  const { user } = useAuthStore();
  const isAdmin = user?.role === 'admin';
  const [loading, setLoading] = useState(true);
  const [companyData, setCompanyData] = useState({
    name: '',
    industry: 'Financial Services',
    size: '50-100',
  });

  const [exportPreferences, setExportPreferences] = useState({
    defaultFormat: 'pdf',
    includeImages: true,
    includeMetadata: true,
  });

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const c = await api.getCurrentCompany();
        if (cancelled) {
          return;
        }
        const s = (c.settings || {}) as Record<string, any>;
        setCompanyData({
          name: c.name || '',
          industry: s.industry || 'Financial Services',
          size: s.size || '50-100',
        });
        const ex = s.export || {};
        setExportPreferences({
          defaultFormat: ex.defaultFormat || 'pdf',
          includeImages: ex.includeImages !== false,
          includeMetadata: ex.includeMetadata !== false,
        });
      } catch (err) {
        if (!cancelled) {
          toast.error(
            axiosApiErrorMessage(err, 'Не удалось загрузить данные компании'),
            { id: 'company-settings-load' },
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const buildSettingsPayload = () => ({
    industry: companyData.industry,
    size: companyData.size,
    export: exportPreferences,
  });

  const handleSaveCompanyInfo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isAdmin) {
      toast.error('Изменение названия доступно только администраторам');
      return;
    }
    try {
      await api.updateCurrentCompany({
        name: companyData.name,
        settings: buildSettingsPayload(),
      });
      toast.success('Данные компании сохранены');
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось сохранить',
      );
    }
  };

  const handleSaveExportPreferences = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isAdmin) {
      toast.error('Изменение настроек доступно только администраторам');
      return;
    }
    try {
      await api.updateCurrentCompany({
        name: companyData.name,
        settings: buildSettingsPayload(),
      });
      toast.success('Настройки экспорта сохранены');
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось сохранить',
      );
    }
  };

  if (loading) {
    return (
      <div className="company-settings-container">
        <div className="loading-container">
          <div className="spinner" />
        </div>
      </div>
    );
  }

  return (
    <div className="company-settings-container">
      {!isAdmin && (
        <p className="settings-description" style={{ marginBottom: '1rem' }}>
          Редактирование компании доступно только пользователям с ролью администратора. Ниже —
          текущие данные (только просмотр для полей, требующих прав).
        </p>
      )}
      <div className="settings-section">
        <h3 className="settings-section-title">Сведения о компании</h3>
        <form onSubmit={handleSaveCompanyInfo} className="settings-form">
          <div className="form-group">
            <label className="form-label">Название компании</label>
            <input
              type="text"
              className="form-input"
              value={companyData.name}
              onChange={(e) => setCompanyData({ ...companyData, name: e.target.value })}
              disabled={!isAdmin}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Отрасль (в настройках)</label>
            <select
              className="form-input"
              value={companyData.industry}
              onChange={(e) => setCompanyData({ ...companyData, industry: e.target.value })}
              disabled={!isAdmin}
            >
              <option value="Financial Services">Финансы</option>
              <option value="Healthcare">Медицина</option>
              <option value="Technology">Технологии</option>
              <option value="Retail">Розница</option>
              <option value="Manufacturing">Производство</option>
              <option value="Other">Другое</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Размер компании (в настройках)</label>
            <select
              className="form-input"
              value={companyData.size}
              onChange={(e) => setCompanyData({ ...companyData, size: e.target.value })}
              disabled={!isAdmin}
            >
              <option value="1-10">1–10 сотрудников</option>
              <option value="10-50">10–50 сотрудников</option>
              <option value="50-100">50–100 сотрудников</option>
              <option value="100-500">100–500 сотрудников</option>
              <option value="500+">500+ сотрудников</option>
            </select>
          </div>
          <div className="form-actions">
            <button type="submit" className="btn btn-primary" disabled={!isAdmin}>
              Сохранить
            </button>
          </div>
        </form>
      </div>

      <div className="settings-section">
        <h3 className="settings-section-title">Настройки экспорта</h3>
        <form onSubmit={handleSaveExportPreferences} className="settings-form">
          <div className="form-group">
            <label className="form-label">Формат экспорта по умолчанию</label>
            <select
              className="form-input"
              value={exportPreferences.defaultFormat}
              onChange={(e) =>
                setExportPreferences({ ...exportPreferences, defaultFormat: e.target.value })
              }
              disabled={!isAdmin}
            >
              <option value="pdf">PDF</option>
              <option value="csv">CSV</option>
              <option value="excel">Excel</option>
              <option value="json">JSON</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-checkbox-label">
              <input
                type="checkbox"
                checked={exportPreferences.includeImages}
                onChange={(e) =>
                  setExportPreferences({
                    ...exportPreferences,
                    includeImages: e.target.checked,
                  })
                }
                disabled={!isAdmin}
              />
              <span>Включать изображения документов в экспорт</span>
            </label>
          </div>
          <div className="form-group">
            <label className="form-checkbox-label">
              <input
                type="checkbox"
                checked={exportPreferences.includeMetadata}
                onChange={(e) =>
                  setExportPreferences({
                    ...exportPreferences,
                    includeMetadata: e.target.checked,
                  })
                }
                disabled={!isAdmin}
              />
              <span>Включать метаданные в экспорт</span>
            </label>
          </div>
          <div className="form-actions">
            <button type="submit" className="btn btn-primary" disabled={!isAdmin}>
              Сохранить настройки
            </button>
          </div>
        </form>
      </div>

      <div className="settings-section">
        <h3 className="settings-section-title">Использование и лимиты</h3>
        <p className="settings-description">
          Агрегированная статистика квот и хранилища будет отображаться здесь после подключения
          соответствующего API.
        </p>
      </div>
    </div>
  );
};
