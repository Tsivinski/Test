import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { api } from '../../services/api';
import './AdminPages.css';

export const AdminPdfMetadata: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [bankFilter, setBankFilter] = useState('');
  const [form, setForm] = useState({
    bank_key: '',
    channel: 'any',
    field: 'producer',
    match_kind: 'substring',
    pattern: '',
    priority: 0,
  });

  const load = useCallback(async () => {
    try {
      setLoading(true);
      const res = await api.getAdminBankPdfMetadataRules({
        bank_key: bankFilter.trim() || undefined,
        page: 1,
        page_size: 100,
      });
      setItems(res.items || []);
      setTotal(res.total ?? 0);
    } catch {
      toast.error('Не удалось загрузить правила');
    } finally {
      setLoading(false);
    }
  }, [bankFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const onCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.bank_key.trim() || !form.pattern.trim()) {
      toast.error('Заполните bank_key и pattern');
      return;
    }
    try {
      await api.createAdminBankPdfMetadataRule({
        bank_key: form.bank_key.trim(),
        channel: form.channel,
        field: form.field,
        match_kind: form.match_kind,
        pattern: form.pattern.trim(),
        priority: Number(form.priority) || 0,
        enabled: true,
      });
      toast.success('Правило создано');
      setForm((f) => ({ ...f, pattern: '' }));
      await load();
    } catch {
      toast.error('Ошибка создания (проверьте regex и поля)');
    }
  };

  const onDelete = async (id: number) => {
    if (!window.confirm('Удалить правило?')) return;
    try {
      await api.deleteAdminBankPdfMetadataRule(id);
      toast.success('Удалено');
      await load();
    } catch {
      toast.error('Не удалось удалить');
    }
  };

  return (
    <div className="admin-page">
      <div className="admin-page-header">
        <div>
          <h1 className="admin-page-title">PDF-метаданные (allowlist)</h1>
          <p className="admin-page-subtitle">
            Глобальные правила Creator/Producer по банку. Всего: {total}
          </p>
        </div>
      </div>

      <div className="card mb-4 p-3">
        <form onSubmit={onCreate} className="row g-2 align-items-end flex-wrap">
          <div className="col-md-2">
            <label className="form-label">bank_key</label>
            <input
              className="form-control"
              value={form.bank_key}
              onChange={(e) => setForm({ ...form, bank_key: e.target.value })}
            />
          </div>
          <div className="col-md-1">
            <label className="form-label">channel</label>
            <select
              className="form-select"
              value={form.channel}
              onChange={(e) => setForm({ ...form, channel: e.target.value })}
            >
              <option value="any">any</option>
              <option value="desktop">desktop</option>
              <option value="ios">ios</option>
            </select>
          </div>
          <div className="col-md-2">
            <label className="form-label">field</label>
            <select
              className="form-select"
              value={form.field}
              onChange={(e) => setForm({ ...form, field: e.target.value })}
            >
              <option value="producer">producer</option>
              <option value="creator">creator</option>
              <option value="both">both</option>
              <option value="producer_or_creator">producer_or_creator</option>
            </select>
          </div>
          <div className="col-md-1">
            <label className="form-label">match</label>
            <select
              className="form-select"
              value={form.match_kind}
              onChange={(e) => setForm({ ...form, match_kind: e.target.value })}
            >
              <option value="substring">substring</option>
              <option value="regex">regex</option>
            </select>
          </div>
          <div className="col-md-3">
            <label className="form-label">pattern</label>
            <input
              className="form-control"
              value={form.pattern}
              onChange={(e) => setForm({ ...form, pattern: e.target.value })}
            />
          </div>
          <div className="col-md-1">
            <label className="form-label">prio</label>
            <input
              type="number"
              className="form-control"
              value={form.priority}
              onChange={(e) => setForm({ ...form, priority: Number(e.target.value) })}
            />
          </div>
          <div className="col-md-1">
            <button type="submit" className="btn btn-primary w-100">
              Добавить
            </button>
          </div>
        </form>
      </div>

      <div className="mb-3">
        <label className="form-label">Фильтр bank_key</label>
        <input
          className="form-control"
          style={{ maxWidth: 320 }}
          value={bankFilter}
          onChange={(e) => setBankFilter(e.target.value)}
          onBlur={() => void load()}
        />
      </div>

      {loading ? (
        <p>Загрузка…</p>
      ) : (
        <div className="table-responsive">
          <table className="table table-striped">
            <thead>
              <tr>
                <th>id</th>
                <th>bank</th>
                <th>ch</th>
                <th>field</th>
                <th>kind</th>
                <th>pattern</th>
                <th>prio</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((r) => (
                <tr key={r.id}>
                  <td>{r.id}</td>
                  <td>{r.bank_key}</td>
                  <td>{r.channel}</td>
                  <td>{r.field}</td>
                  <td>{r.match_kind}</td>
                  <td style={{ maxWidth: 360, wordBreak: 'break-all' }}>{r.pattern}</td>
                  <td>{r.priority}</td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-danger"
                      onClick={() => void onDelete(r.id)}
                    >
                      Удалить
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
