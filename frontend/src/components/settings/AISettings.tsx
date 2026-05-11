import React, { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { AxiosError } from 'axios';
import { api } from '../../services/api';
import './AISettings.css';

export const AISettings: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [rows, setRows] = useState<any[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>('');
  const [jsonText, setJsonText] = useState('{}');

  const load = async () => {
    setLoading(true);
    try {
      const list = await api.getAiSettingsList();
      const arr = Array.isArray(list) ? list : [];
      setRows(arr);
      setSelectedCategory((prev) => {
        if (prev && arr.some((r) => r.category === prev)) {
          return prev;
        }
        return arr[0]?.category ?? '';
      });
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось загрузить настройки ИИ',
        { id: 'ai-settings-load' },
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    const row = rows.find((r) => r.category === selectedCategory);
    if (row) {
      setJsonText(JSON.stringify(row.settings ?? {}, null, 2));
    }
  }, [selectedCategory, rows]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCategory) {
      return;
    }
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(jsonText);
    } catch {
      toast.error('Некорректный JSON');
      return;
    }
    try {
      await api.updateAiSettingsCategory(selectedCategory, parsed);
      toast.success('Настройки ИИ сохранены');
      await load();
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось сохранить',
      );
    }
  };

  if (loading && rows.length === 0) {
    return (
      <div className="ai-settings-container">
        <div className="loading-container">
          <div className="spinner" />
        </div>
      </div>
    );
  }

  return (
    <div className="ai-settings-container">
      <div className="settings-section">
        <h3 className="settings-section-title">Категории настроек ИИ</h3>
        <p className="settings-description">
          Редактирование JSON для категории (API <code>PUT /settings/ai/&#123;category&#125;</code>).
        </p>
        {rows.length === 0 ? (
          <p className="settings-description">Нет записей AiSettings в базе.</p>
        ) : (
          <form onSubmit={handleSave} className="settings-form">
            <div className="form-group">
              <label className="form-label">Категория</label>
              <select
                className="form-input"
                value={selectedCategory}
                onChange={(e) => setSelectedCategory(e.target.value)}
              >
                {rows.map((r) => (
                  <option key={r.id} value={r.category}>
                    {r.category} (v{r.version})
                  </option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Настройки (JSON)</label>
              <textarea
                className="form-input"
                rows={16}
                value={jsonText}
                onChange={(e) => setJsonText(e.target.value)}
                spellCheck={false}
              />
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary">
                Сохранить
              </button>
              <button type="button" className="btn btn-secondary" onClick={() => load()}>
                Обновить
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
