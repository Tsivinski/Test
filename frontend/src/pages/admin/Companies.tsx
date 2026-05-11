import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { AxiosError } from 'axios';
import { api } from '../../services/api';
import './AdminPages.css';

interface CompanyRow {
  id: number;
  name: string;
  is_active: boolean;
  created_at: string;
}

export const AdminCompanies: React.FC = () => {
  const [companies, setCompanies] = useState<CompanyRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getCompanies({ page: 1, page_size: 100 });
      const items = (res.items || []).map((c: any) => ({
        id: c.id,
        name: c.name,
        is_active: !!c.is_active,
        created_at: c.created_at,
      }));
      setCompanies(items);
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось загрузить компании',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const filteredCompanies = companies.filter((company) =>
    company.name.toLowerCase().includes(searchTerm.toLowerCase()),
  );

  const handleCreateCompany = async () => {
    const name = window.prompt('Название новой компании');
    if (!name?.trim()) {
      return;
    }
    try {
      await api.createCompany({ name: name.trim() });
      toast.success('Компания создана');
      load();
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось создать компанию',
      );
    }
  };

  if (loading) {
    return (
      <div className="admin-page">
        <div className="loading-container">
          <div className="spinner" />
        </div>
      </div>
    );
  }

  return (
    <div className="admin-page">
      <div className="admin-page-header">
        <div>
          <h1 className="admin-page-title">Компании</h1>
          <p className="admin-page-subtitle">Организации в системе</p>
        </div>
        <button className="btn btn-primary" onClick={handleCreateCompany}>
          + Создать компанию
        </button>
      </div>

      <div className="admin-page-stats">
        <div className="stat-card">
          <span className="stat-label">Всего компаний</span>
          <span className="stat-value">{companies.length}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Активных</span>
          <span className="stat-value stat-success">
            {companies.filter((c) => c.is_active).length}
          </span>
        </div>
      </div>

      <div className="admin-page-content">
        <div className="search-section">
          <input
            type="text"
            placeholder="Поиск компаний…"
            className="search-input"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>

        <div className="companies-grid">
          {filteredCompanies.map((company) => (
            <div key={company.id} className="company-card">
              <div className="company-card-header">
                <h3 className="company-card-title">{company.name}</h3>
                <span
                  className={`status-badge ${
                    company.is_active ? 'status-active' : 'status-suspended'
                  }`}
                >
                  {company.is_active ? 'Активна' : 'Неактивна'}
                </span>
              </div>
              <div className="company-card-info">
                <div className="info-item">
                  <span className="info-label">ID:</span>
                  <span className="info-value">{company.id}</span>
                </div>
                <div className="info-item">
                  <span className="info-label">Создана:</span>
                  <span className="info-value">
                    {new Date(company.created_at).toLocaleDateString('ru-RU')}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
