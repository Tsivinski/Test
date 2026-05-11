/**
 * Dashboard page component.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AxiosError } from 'axios';
import { api } from '../services/api';
import {
  API_UNAVAILABLE_MESSAGE,
  axiosApiErrorMessage,
  isAxiosNetworkError,
} from '../utils/apiErrors';
import { Statistics, Document } from '../types';
import { LineChart } from '../components/charts/LineChart';
import { PieChart } from '../components/charts/PieChart';
import { useRealtimeStore } from '../store/realtimeStore';
import { authenticityStatusRu, documentStatusRu } from '../utils/ruLabels';
import toast from 'react-hot-toast';
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  FileText,
  FolderOpen,
  Settings,
  Upload,
  XCircle,
} from 'lucide-react';
import './Dashboard.css';

function dashboardLoadErrorMessage(error: unknown): string {
  if (isAxiosNetworkError(error)) {
    return API_UNAVAILABLE_MESSAGE;
  }
  if (error instanceof AxiosError && error.response?.status === 401) {
    return 'Сессия истекла. Войдите снова.';
  }
  if (error instanceof AxiosError) {
    const fromBody = axiosApiErrorMessage(error, '');
    if (fromBody) {
      return fromBody;
    }
    if (error.response?.status) {
      return `Ошибка API (${error.response.status}). Проверьте логи бэкенда.`;
    }
  }
  return 'Не удалось загрузить данные панели. Проверьте API (порт 8000).';
}

export const Dashboard: React.FC = () => {
  const [stats, setStats] = useState<Statistics>({
    total_documents: 0,
    authentic: 0,
    suspicious: 0,
    fake: 0,
    processing: 0,
    failed: 0,
  });
  const [recentDocuments, setRecentDocuments] = useState<Document[]>([]);
  const [documentsForCharts, setDocumentsForCharts] = useState<Document[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const { events, isConnected } = useRealtimeStore();

  const applyDocuments = useCallback((documents: Document[]) => {
    setDocumentsForCharts(documents);
    setRecentDocuments(documents.slice(0, 5));
    setStats({
      total_documents: documents.length,
      authentic: documents.filter((d: Document) => d.authenticity_status === 'authentic').length,
      suspicious: documents.filter((d: Document) => d.authenticity_status === 'suspicious').length,
      fake: documents.filter((d: Document) => d.authenticity_status === 'fake').length,
      processing: documents.filter((d: Document) => d.status === 'processing').length,
      failed: documents.filter((d: Document) => d.status === 'failed').length,
    });
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setIsLoading(true);
      try {
        const allDocs = await api.getDocuments({ limit: 1000 });
        const documents = allDocs.items || [];
        if (cancelled) {
          return;
        }
        applyDocuments(documents);
        toast.dismiss('dashboard-load-error');
      } catch (error) {
        if (!cancelled) {
          console.error('Failed to load dashboard data:', error);
          toast.error(dashboardLoadErrorMessage(error), { id: 'dashboard-load-error' });
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [applyDocuments]);

  useEffect(() => {
    const lastEvent = events[0];
    if (!lastEvent || !['document_uploaded', 'document_processed'].includes(lastEvent.type)) {
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const allDocs = await api.getDocuments({ limit: 1000 });
        const documents = allDocs.items || [];
        if (cancelled) {
          return;
        }
        applyDocuments(documents);
        toast.dismiss('dashboard-load-error');
      } catch (error) {
        if (!cancelled) {
          toast.error(dashboardLoadErrorMessage(error), { id: 'dashboard-load-error' });
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [events, applyDocuments]);

  if (isLoading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
      </div>
    );
  }

  const { weeklyLabels, weeklyCounts } = (() => {
    const labels: string[] = [];
    const counts: number[] = [];
    const now = new Date();
    for (let i = 6; i >= 0; i--) {
      const start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - i);
      start.setHours(0, 0, 0, 0);
      const end = new Date(start);
      end.setDate(end.getDate() + 1);
      labels.push(
        start.toLocaleDateString('ru-RU', { weekday: 'short', day: 'numeric', month: 'short' }),
      );
      let c = 0;
      for (const d of documentsForCharts) {
        if (!d.created_at) {
          continue;
        }
        const t = new Date(d.created_at);
        if (t >= start && t < end) {
          c += 1;
        }
      }
      counts.push(c);
    }
    return { weeklyLabels: labels, weeklyCounts: counts };
  })();

  const weeklyActivityData = {
    labels: weeklyLabels,
    datasets: [
      {
        label: 'Новых документов по дням',
        data: weeklyCounts,
        borderColor: 'rgba(59, 130, 246, 1)',
        backgroundColor: 'rgba(59, 130, 246, 0.1)',
      },
    ],
  };

  const statusPieData = {
    labels: ['Подлинные', 'Подозрительные', 'Поддельные', 'В обработке'],
    datasets: [
      {
        data: [stats.authentic, stats.suspicious, stats.fake, stats.processing],
        backgroundColor: [
          'rgba(16, 185, 129, 0.8)',
          'rgba(245, 158, 11, 0.8)',
          'rgba(239, 68, 68, 0.8)',
          'rgba(100, 116, 139, 0.8)',
        ],
      },
    ],
  };

  return (
    <div className="dashboard">
      <div className="dashboard-header">
        <div>
          <h2>Панель управления</h2>
          {isConnected && (
            <span className="connection-indicator">
              🟢 Обновления в реальном времени
            </span>
          )}
        </div>
        <div className="dashboard-actions">
          <Link to="/documents?view=upload" className="btn btn-primary">
            <Upload size={18} style={{ marginRight: '0.35rem', verticalAlign: 'middle' }} />
            Загрузить документ
          </Link>
          <Link to="/analytics" className="btn btn-secondary">
            <BarChart3 size={18} style={{ marginRight: '0.35rem', verticalAlign: 'middle' }} />
            Аналитика
          </Link>
        </div>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-icon" aria-hidden>
            <FileText strokeWidth={1.75} />
          </div>
          <div className="stat-info">
            <div className="stat-value">{stats.total_documents}</div>
            <div className="stat-label">Всего документов</div>
          </div>
        </div>

        <div className="stat-card success">
          <div className="stat-icon" aria-hidden>
            <CheckCircle2 strokeWidth={1.75} />
          </div>
          <div className="stat-info">
            <div className="stat-value">{stats.authentic}</div>
            <div className="stat-label">Подлинных</div>
          </div>
        </div>

        <div className="stat-card warning">
          <div className="stat-icon" aria-hidden>
            <AlertTriangle strokeWidth={1.75} />
          </div>
          <div className="stat-info">
            <div className="stat-value">{stats.suspicious}</div>
            <div className="stat-label">Подозрительных</div>
          </div>
        </div>

        <div className="stat-card danger">
          <div className="stat-icon" aria-hidden>
            <XCircle strokeWidth={1.75} />
          </div>
          <div className="stat-info">
            <div className="stat-value">{stats.fake}</div>
            <div className="stat-label">Поддельных</div>
          </div>
        </div>
      </div>

      <div className="dashboard-charts">
        <div className="chart-card">
          <h3 className="chart-title">Новые документы за 7 дней</h3>
          <LineChart data={weeklyActivityData} height={250} />
        </div>
        <div className="chart-card">
          <h3 className="chart-title">Распределение статусов</h3>
          <PieChart data={statusPieData} height={250} />
        </div>
      </div>

      <div className="quick-actions-section">
        <h3>Быстрые действия</h3>
        <div className="quick-actions-grid">
          <Link to="/documents?view=upload" className="quick-action-card">
            <span className="quick-action-icon" aria-hidden>
              <Upload strokeWidth={1.75} />
            </span>
            <span className="quick-action-label">Загрузить документ</span>
          </Link>
          <Link to="/documents" className="quick-action-card">
            <span className="quick-action-icon" aria-hidden>
              <FolderOpen strokeWidth={1.75} />
            </span>
            <span className="quick-action-label">Все документы</span>
          </Link>
          <Link to="/analytics" className="quick-action-card">
            <span className="quick-action-icon" aria-hidden>
              <BarChart3 strokeWidth={1.75} />
            </span>
            <span className="quick-action-label">Аналитика</span>
          </Link>
          <Link to="/settings" className="quick-action-card">
            <span className="quick-action-icon" aria-hidden>
              <Settings strokeWidth={1.75} />
            </span>
            <span className="quick-action-label">Настройки</span>
          </Link>
        </div>
      </div>

      <div className="recent-section">
        <div className="section-header">
          <h3>Последние документы</h3>
          <Link to="/documents" className="link">
            Смотреть все →
          </Link>
        </div>

        {recentDocuments.length === 0 ? (
          <div className="empty-state">
            <p>Нет документов</p>
            <Link to="/documents?view=upload" className="btn btn-primary">
              Загрузить первый документ
            </Link>
          </div>
        ) : (
          <div className="documents-table">
            <table>
              <thead>
                <tr>
                  <th>Файл</th>
                  <th>Статус</th>
                  <th>Подлинность</th>
                  <th>Банк</th>
                  <th>Сумма</th>
                  <th>Дата</th>
                </tr>
              </thead>
              <tbody>
                {recentDocuments.map((doc) => (
                  <tr key={doc.document_id}>
                    <td>
                      <Link to={`/documents/${doc.document_id}`} className="link">
                        {doc.file_name}
                      </Link>
                    </td>
                    <td>
                      <span className={`badge badge-${doc.status === 'completed' ? 'success' : 'info'}`}>
                        {documentStatusRu(doc.status)}
                      </span>
                    </td>
                    <td>
                      {doc.authenticity_status ? (
                        <span className={`badge badge-${
                          doc.authenticity_status === 'authentic' ? 'success' :
                          doc.authenticity_status === 'suspicious' ? 'warning' : 'danger'
                        }`}>
                          {authenticityStatusRu(doc.authenticity_status)}
                        </span>
                      ) : (
                        <span className="text-muted">-</span>
                      )}
                    </td>
                    <td>{doc.bank_name || '-'}</td>
                    <td>{doc.extracted_amount ? `${doc.extracted_amount} ₽` : '-'}</td>
                    <td>
                      {doc.check_date
                        ? new Date(doc.check_date).toLocaleDateString('ru-RU')
                        : '-'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

