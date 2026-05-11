import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { AxiosError } from 'axios';
import { api } from '../../services/api';
import './SystemSettings.css';

export const SystemSettings: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [systemRows, setSystemRows] = useState<any[]>([]);
  const [rateRows, setRateRows] = useState<any[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [sys, rl] = await Promise.all([
        api.getSystemSettingsList(),
        api.getRateLimitingSettings(),
      ]);
      setSystemRows(Array.isArray(sys) ? sys : []);
      setRateRows(Array.isArray(rl) ? rl : []);
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось загрузить системные настройки',
        { id: 'system-settings-load' },
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const saveRateRow = async (row: any) => {
    try {
      await api.updateRateLimiting(row.role, row.operation, {
        limit_value: Number(row.limit_value),
        window_seconds: Number(row.window_seconds),
      });
      toast.success('Лимит обновлён');
      load();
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
      <div className="system-settings-container">
        <div className="loading-container">
          <div className="spinner" />
        </div>
      </div>
    );
  }

  return (
    <div className="system-settings-container">
      <div className="settings-section">
        <h3 className="settings-section-title">Лимиты запросов (rate limiting)</h3>
        <p className="settings-description">
          Значения из базы. Измените числа в строке и нажмите «Сохранить» для этой записи.
        </p>
        {rateRows.length === 0 ? (
          <p className="settings-description">Нет записей в БД.</p>
        ) : (
          <div className="table-responsive">
            <table className="table table-sm">
              <thead>
                <tr>
                  <th>Роль</th>
                  <th>Операция</th>
                  <th>Лимит</th>
                  <th>Окно (сек)</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {rateRows.map((row) => (
                  <tr key={row.id}>
                    <td>{row.role}</td>
                    <td>{row.operation}</td>
                    <td>
                      <input
                        type="number"
                        className="form-input"
                        style={{ maxWidth: 100 }}
                        defaultValue={row.limit_value}
                        id={`rl-lim-${row.id}`}
                      />
                    </td>
                    <td>
                      <input
                        type="number"
                        className="form-input"
                        style={{ maxWidth: 100 }}
                        defaultValue={row.window_seconds}
                        id={`rl-win-${row.id}`}
                      />
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => {
                          const lim = document.getElementById(
                            `rl-lim-${row.id}`,
                          ) as HTMLInputElement;
                          const win = document.getElementById(
                            `rl-win-${row.id}`,
                          ) as HTMLInputElement;
                          saveRateRow({
                            ...row,
                            limit_value: lim?.value,
                            window_seconds: win?.value,
                          });
                        }}
                      >
                        Сохранить
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="settings-section">
        <h3 className="settings-section-title">Системные ключи</h3>
        {systemRows.length === 0 ? (
          <p className="settings-description">Нет записей в БД.</p>
        ) : (
          <pre
            className="settings-description"
            style={{ whiteSpace: 'pre-wrap', fontSize: 13 }}
          >
            {JSON.stringify(
              systemRows.map((r) => ({
                key: r.setting_key,
                value: r.setting_value,
                description: r.description,
              })),
              null,
              2,
            )}
          </pre>
        )}
      </div>
    </div>
  );
};
