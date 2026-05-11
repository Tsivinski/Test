import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { RefreshCw } from 'lucide-react';
import { MetricsPanel } from '../../components/admin/MetricsPanel';
import { api } from '../../services/api';
import { axiosApiErrorMessage } from '../../utils/apiErrors';
import './AdminPages.css';

type MonitoringError = {
  id: number;
  level: string;
  message: string;
  source?: string;
  timestamp?: string;
  details?: unknown;
};

export const AdminMonitoring: React.FC = () => {
  const [metrics, setMetrics] = useState({
    cpu: 0,
    memory: 0,
    disk: 0,
    activeConnections: 0,
    requestsPerMinute: 0,
    errorRate: 0,
  });
  const [recentErrors, setRecentErrors] = useState<MonitoringError[]>([]);
  const [queueRows, setQueueRows] = useState<{ name: string; size: number; active: number }[]>(
    [],
  );
  const [queueMeta, setQueueMeta] = useState<{
    brokerReachable: boolean;
    inspectReplied: boolean;
    workersOnline: number;
    message: string | null;
  }>({
    brokerReachable: false,
    inspectReplied: false,
    workersOnline: 0,
    message: null,
  });
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const loadAll = useCallback(async () => {
    setRefreshing(true);
    try {
      const [sys, queues, errs] = await Promise.all([
        api.getAdminMonitoringSystem(),
        api.getAdminMonitoringQueues(),
        api.getAdminMonitoringErrors(30),
      ]);

      setMetrics({
        cpu: Number(sys?.cpu?.usage_percent ?? 0),
        memory: Number(sys?.memory?.usage_percent ?? 0),
        disk: Number(sys?.disk?.usage_percent ?? 0),
        activeConnections: Number(sys?.active_connections ?? 0),
        requestsPerMinute: Number(sys?.traffic?.requests_per_minute ?? 0),
        errorRate: Number(sys?.traffic?.error_rate_percent ?? 0),
      });

      setQueueMeta({
        brokerReachable: !!queues?.broker_reachable,
        inspectReplied: !!queues?.inspect_replied,
        workersOnline: Number(queues?.workers_online ?? 0),
        message: typeof queues?.message === 'string' ? queues.message : null,
      });
      const qlist = queues?.queues || [];
      setQueueRows(
        qlist.map((q: { name: string; size: number; active_tasks: number }) => ({
          name: q.name,
          size: q.size,
          active: q.active_tasks,
        })),
      );

      setRecentErrors(errs?.errors || []);
    } catch (e) {
      toast.error(axiosApiErrorMessage(e, 'Не удалось загрузить мониторинг'), {
        id: 'admin-monitoring-load',
      });
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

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
          <h1 className="admin-page-title">Мониторинг системы</h1>
          <p className="admin-page-subtitle">Метрики хоста и API (окно 60 с для запросов/ошибок)</p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => loadAll()}
          disabled={refreshing}
        >
          <RefreshCw
            size={18}
            style={{
              marginRight: '0.35rem',
              verticalAlign: 'middle',
              animation: refreshing ? 'spin 0.8s linear infinite' : undefined,
            }}
          />
          Обновить
        </button>
      </div>

      <div className="admin-page-content">
        <div className="monitoring-section">
          <h3 className="section-title">Ресурсы сервера</h3>
          <MetricsPanel metrics={metrics} />
        </div>

        <div className="monitoring-section">
          <h3 className="section-title">Очереди задач</h3>
          <p className="admin-page-subtitle queue-status-hint" style={{ marginBottom: '0.75rem' }}>
            {!queueMeta.brokerReachable && (
              <>Redis недоступен — метрики очередей могут быть неполными.</>
            )}
            {queueMeta.brokerReachable && !queueMeta.inspectReplied && (
              <>
                Брокер доступен, воркеры Celery не ответили на inspect (запущены ли workers?). Глубина
                очереди — по Redis LLEN.
              </>
            )}
            {queueMeta.brokerReachable &&
              queueMeta.inspectReplied &&
              queueMeta.workersOnline === 0 && <>Нет активных воркеров по данным inspect.</>}
            {queueMeta.brokerReachable &&
              queueMeta.inspectReplied &&
              queueMeta.workersOnline > 0 && (
                <>
                  Онлайн воркеров: {queueMeta.workersOnline}. Данные: inspect + Redis.
                </>
              )}
            {queueMeta.message && (
              <>
                <br />
                <span className="queue-status-detail">{queueMeta.message}</span>
              </>
            )}
          </p>
          <div className="queue-grid">
            {queueRows.map((q) => (
              <div key={q.name} className="queue-card">
                <span className="queue-name">{q.name}</span>
                <span className="queue-size">
                  {q.size} в очереди, {q.active} активных
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="monitoring-section">
          <h3 className="section-title">Последние ошибки (system_logs, 24 ч)</h3>
          <div className="errors-list">
            {recentErrors.length === 0 ? (
              <div className="table-empty">Записей нет</div>
            ) : (
              recentErrors.map((error, idx) => (
                <div
                  key={`${error.id}-${idx}`}
                  className={`error-item ${
                    String(error.level).toUpperCase() === 'WARNING'
                      ? 'error-warning'
                      : 'error-error'
                  }`}
                >
                  <div className="error-header">
                    <span className="error-level">{error.level}</span>
                    <span className="error-timestamp">
                      {error.timestamp
                        ? new Date(error.timestamp).toLocaleString('ru-RU')
                        : '—'}
                    </span>
                  </div>
                  <div className="error-message">{error.message}</div>
                  <div className="error-source">
                    Источник: {error.source || '—'}
                    {error.details != null && (
                      <pre className="error-details">
                        {typeof error.details === 'string'
                          ? error.details.slice(0, 4000)
                          : JSON.stringify(error.details, null, 2).slice(0, 4000)}
                      </pre>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
