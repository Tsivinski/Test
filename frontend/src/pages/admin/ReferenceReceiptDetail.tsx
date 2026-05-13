import React, { useCallback, useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { api } from '../../services/api';
import './AdminPages.css';

export const AdminReferenceReceiptDetail: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const templateId = Number(id);
  const [tpl, setTpl] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [roi, setRoi] = useState({
    x0: 0.1,
    y0: 0.1,
    x1: 0.4,
    y1: 0.3,
    roi_type: 'model_attention',
    label: '',
  });

  const load = useCallback(async () => {
    if (!templateId) return;
    try {
      setLoading(true);
      const data = await api.getAdminReferenceReceiptTemplate(templateId);
      setTpl(data);
    } catch {
      toast.error('Не удалось загрузить шаблон');
    } finally {
      setLoading(false);
    }
  }, [templateId]);

  useEffect(() => {
    void load();
  }, [load]);

  const addRoi = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.addAdminReferenceRoi(templateId, {
        page_index: 0,
        x0: roi.x0,
        y0: roi.y0,
        x1: roi.x1,
        y1: roi.y1,
        roi_type: roi.roi_type,
        label: roi.label || null,
      });
      toast.success('ROI добавлен');
      await load();
    } catch {
      toast.error('Ошибка ROI');
    }
  };

  if (!templateId) {
    return <p>Некорректный id</p>;
  }

  return (
    <div className="admin-page">
      <Link to="/admin/reference-receipts" className="btn btn-link mb-2">
        ← К списку
      </Link>
      {loading || !tpl ? (
        <p>Загрузка…</p>
      ) : (
        <>
          <h1 className="admin-page-title">{tpl.display_name}</h1>
          <p className="admin-page-subtitle">
            {tpl.bank_key} · {tpl.storage_key}
          </p>

          <div className="card p-3 mb-4">
            <h5>Добавить ROI (нормализованные 0–1, страница 0)</h5>
            <form onSubmit={addRoi} className="row g-2 flex-wrap align-items-end">
              {(['x0', 'y0', 'x1', 'y1'] as const).map((k) => (
                <div className="col-2" key={k}>
                  <label className="form-label">{k}</label>
                  <input
                    type="number"
                    step={0.01}
                    min={0}
                    max={1}
                    className="form-control"
                    value={roi[k]}
                    onChange={(e) => setRoi({ ...roi, [k]: parseFloat(e.target.value) || 0 })}
                  />
                </div>
              ))}
              <div className="col-md-2">
                <label className="form-label">type</label>
                <select
                  className="form-select"
                  value={roi.roi_type}
                  onChange={(e) => setRoi({ ...roi, roi_type: e.target.value })}
                >
                  <option value="model_attention">model_attention</option>
                  <option value="stamp_required">stamp_required</option>
                  <option value="custom">custom</option>
                </select>
              </div>
              <div className="col-md-2">
                <label className="form-label">label</label>
                <input
                  className="form-control"
                  value={roi.label}
                  onChange={(e) => setRoi({ ...roi, label: e.target.value })}
                />
              </div>
              <div className="col-md-2">
                <button type="submit" className="btn btn-primary">
                  Добавить ROI
                </button>
              </div>
            </form>
          </div>

          <h5>Список ROI</h5>
          <ul className="list-group">
            {(tpl.rois || []).map((r: any) => (
              <li key={r.id} className="list-group-item d-flex justify-content-between align-items-center">
                <span>
                  #{r.id} [{r.roi_type}] ({r.x0},{r.y0})–({r.x1},{r.y1}) {r.label || ''}
                </span>
                <button
                  type="button"
                  className="btn btn-sm btn-outline-danger"
                  onClick={async () => {
                    try {
                      await api.deleteAdminReferenceRoi(r.id);
                      toast.success('Удалено');
                      await load();
                    } catch {
                      toast.error('Ошибка');
                    }
                  }}
                >
                  Удалить
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
};
