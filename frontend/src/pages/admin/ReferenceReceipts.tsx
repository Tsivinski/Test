import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { api } from '../../services/api';
import './AdminPages.css';

export const AdminReferenceReceipts: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState('');
  const [bankKey, setBankKey] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [displayName, setDisplayName] = useState('');

  const load = useCallback(async () => {
    try {
      setLoading(true);
      const res = await api.getAdminReferenceReceiptTemplates({
        bank_key: bankKey.trim() || undefined,
        q: q.trim() || undefined,
        page: 1,
        page_size: 50,
      });
      setItems(res.items || []);
      setTotal(res.total ?? 0);
    } catch {
      toast.error('Не удалось загрузить эталоны');
    } finally {
      setLoading(false);
    }
  }, [bankKey, q]);

  useEffect(() => {
    void load();
  }, [load]);

  const onUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !bankKey.trim() || !displayName.trim()) {
      toast.error('Файл PDF, bank_key и название обязательны');
      return;
    }
    try {
      await api.uploadAdminReferenceReceiptTemplate({
        file,
        bank_key: bankKey.trim(),
        display_name: displayName.trim(),
      });
      toast.success('Эталон загружен');
      setFile(null);
      setDisplayName('');
      await load();
    } catch {
      toast.error('Ошибка загрузки');
    }
  };

  return (
    <div className="admin-page">
      <div className="admin-page-header">
        <div>
          <h1 className="admin-page-title">Эталонные квитанции</h1>
          <p className="admin-page-subtitle">PDF по банку для визуального сравнения. Всего: {total}</p>
        </div>
      </div>

      <div className="card mb-4 p-3">
        <h5 className="mb-3">Загрузить эталон</h5>
        <form onSubmit={onUpload} className="row g-2 flex-wrap align-items-end">
          <div className="col-md-3">
            <label className="form-label">bank_key</label>
            <input className="form-control" value={bankKey} onChange={(e) => setBankKey(e.target.value)} />
          </div>
          <div className="col-md-3">
            <label className="form-label">display_name</label>
            <input className="form-control" value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
          </div>
          <div className="col-md-3">
            <label className="form-label">PDF</label>
            <input
              type="file"
              accept="application/pdf"
              className="form-control"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
          </div>
          <div className="col-md-2">
            <button type="submit" className="btn btn-primary w-100">
              Загрузить
            </button>
          </div>
        </form>
      </div>

      <div className="row g-2 mb-3">
        <div className="col-md-4">
          <label className="form-label">Поиск по названию</label>
          <input className="form-control" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="col-md-2 d-flex align-items-end">
          <button type="button" className="btn btn-secondary" onClick={() => void load()}>
            Найти
          </button>
        </div>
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
                <th>name</th>
                <th>sha</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((t) => (
                <tr key={t.id}>
                  <td>{t.id}</td>
                  <td>{t.bank_key}</td>
                  <td>{t.display_name}</td>
                  <td style={{ fontSize: 11 }}>{(t.file_sha256 || '').slice(0, 12)}…</td>
                  <td>
                    <Link className="btn btn-sm btn-outline-primary me-1" to={`/admin/reference-receipts/${t.id}`}>
                      ROI
                    </Link>
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-danger"
                      onClick={async () => {
                        if (!window.confirm('Удалить эталон и файлы?')) return;
                        try {
                          await api.deleteAdminReferenceReceiptTemplate(t.id);
                          toast.success('Удалено');
                          await load();
                        } catch {
                          toast.error('Ошибка удаления');
                        }
                      }}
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
