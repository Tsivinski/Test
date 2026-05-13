/**
 * Documents list page component.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api } from '../services/api';
import { Document, DocumentFilter } from '../types';
import { useRealtimeStore } from '../store/realtimeStore';
import toast from 'react-hot-toast';
import { authenticityStatusRu, documentStatusRu } from '../utils/ruLabels';
import {
  API_UNAVAILABLE_MESSAGE,
  axiosApiErrorMessage,
  isAxiosNetworkError,
} from '../utils/apiErrors';
import { Upload } from './Upload';
import { DocumentThumbnail } from '../components/common/DocumentThumbnail';
import './Documents.css';

const PRIMARY_VERDICT_OPTIONS = [
  'PROOF_EXISTS',
  'INCORRECT',
  'WRONG_STATUS',
  'DATE_NOT_MATCH',
  'UNKNOWN_FILE',
  'UNKNOWN_PRODUCER',
  'WRONG_BYTES',
  'FAKE_PROOF',
  'FAKE_PROOF_WRONG_METADATA',
  'FAKE_PROOF_MODIFIED',
  'FAKE_PROOF_FONTS_NOT_MATCH',
  'FAKE_PROOF_WRONG_LOGO_POSITION',
  'ML_HIGH_FAKE_RISK',
];

const PRIMARY_VERDICT_LABELS: Record<string, string> = {
  PROOF_EXISTS: 'Дубликат чека',
  INCORRECT: 'Не похож на чек',
  WRONG_STATUS: 'Неверный статус операции',
  DATE_NOT_MATCH: 'Подозрительная дата/время',
  UNKNOWN_FILE: 'Неизвестный формат',
  UNKNOWN_PRODUCER: 'Нетипичный producer',
  WRONG_BYTES: 'Аномалии структуры файла',
  FAKE_PROOF: 'Признаки подделки',
  FAKE_PROOF_WRONG_METADATA: 'Подделка: метаданные',
  FAKE_PROOF_MODIFIED: 'Подделка: модификация',
  FAKE_PROOF_FONTS_NOT_MATCH: 'Подделка: шрифты',
  FAKE_PROOF_WRONG_LOGO_POSITION: 'Подделка: логотип',
  ML_HIGH_FAKE_RISK: 'Высокий риск по ML',
};

function verdictLabel(code?: string): string {
  if (!code) {
    return '—';
  }
  return PRIMARY_VERDICT_LABELS[code] || code;
}

export const Documents: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const q = searchParams.get('q')?.trim() ?? '';
  const docView = searchParams.get('view') === 'upload' ? 'upload' : 'list';

  const setDocView = (view: 'list' | 'upload') => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (view === 'upload') {
          next.set('view', 'upload');
        } else {
          next.delete('view');
        }
        return next;
      },
      { replace: true },
    );
  };

  const [documents, setDocuments] = useState<Document[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [filters, setFilters] = useState<DocumentFilter>({
    page: 1,
    limit: 20,
  });
  const [total, setTotal] = useState(0);
  const { events } = useRealtimeStore();

  /** Deeplink / браузерная навигация: `?q=` — то же поле, что и «Банк» в фильтрах */
  useEffect(() => {
    const urlBank = q || undefined;
    setFilters((prev) => {
      if (prev.bank_name === urlBank) {
        return prev;
      }
      return { ...prev, bank_name: urlBank, page: 1 };
    });
  }, [q]);

  const setBankNameFromInput = (raw: string) => {
    const trimmed = raw.trim();
    const nextBank = trimmed || undefined;
    setFilters((prev) => ({ ...prev, bank_name: nextBank, page: 1 }));
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (trimmed) {
          next.set('q', trimmed);
        } else {
          next.delete('q');
        }
        return next;
      },
      { replace: true },
    );
  };

  const loadDocuments = useCallback(async () => {
    setIsLoading(true);
    try {
      const bank =
        filters.bank_name?.trim() || q || undefined;
      const params: DocumentFilter = {
        ...filters,
        bank_name: bank,
      };
      const response = await api.getDocuments(params);
      setDocuments(response.items || []);
      setTotal(response.total || 0);
    } catch (error) {
      console.error('Failed to load documents:', error);
      const message = isAxiosNetworkError(error)
        ? API_UNAVAILABLE_MESSAGE
        : axiosApiErrorMessage(error, 'Ошибка загрузки документов');
      toast.error(message, { id: 'documents-load-error' });
    } finally {
      setIsLoading(false);
    }
  }, [filters, q]);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  // Listen to real-time events for auto-refresh
  useEffect(() => {
    const lastEvent = events[0];
    if (lastEvent && ['document_uploaded', 'document_processed'].includes(lastEvent.type)) {
      loadDocuments();
    }
  }, [events, loadDocuments]);

  const handleDelete = async (id: string) => {
    if (!window.confirm('Вы уверены, что хотите удалить этот документ?')) {
      return;
    }

    try {
      await api.deleteDocument(id);
      toast.success('Документ удален');
      loadDocuments();
    } catch (error) {
      console.error('Failed to delete document:', error);
      toast.error('Ошибка удаления документа');
    }
  };

  const handleExport = async (format: 'csv' | 'excel' | 'json') => {
    try {
      const exportParams: DocumentFilter = {
        ...filters,
        bank_name: filters.bank_name?.trim() || q || undefined,
      };
      const blob = await api.exportDocuments(format, exportParams);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `documents_export.${format}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      toast.success('Экспорт завершен');
    } catch (error) {
      console.error('Export failed:', error);
      toast.error('Ошибка экспорта');
    }
  };

  if (docView === 'list' && isLoading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
      </div>
    );
  }

  return (
    <div className="documents-page">
      <div className="documents-view-tabs" role="tablist" aria-label="Раздел документов">
        <button
          type="button"
          role="tab"
          aria-selected={docView === 'list'}
          className={`documents-tab ${docView === 'list' ? 'documents-tab-active' : ''}`}
          onClick={() => setDocView('list')}
        >
          Список
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={docView === 'upload'}
          className={`documents-tab ${docView === 'upload' ? 'documents-tab-active' : ''}`}
          onClick={() => setDocView('upload')}
        >
          Загрузка
        </button>
      </div>

      {docView === 'upload' ? (
        <Upload embedded />
      ) : (
        <>
      <div className="page-header">
        <h2>Документы</h2>
        <div className="header-actions">
          <div className="export-buttons">
            <button onClick={() => handleExport('csv')} className="btn btn-secondary btn-sm">
              CSV
            </button>
            <button onClick={() => handleExport('excel')} className="btn btn-secondary btn-sm">
              Excel
            </button>
            <button onClick={() => handleExport('json')} className="btn btn-secondary btn-sm">
              JSON
            </button>
          </div>
        </div>
      </div>

      <div className="filters-section card">
        <div className="filters-grid">
          <div className="filter-group">
            <label className="label" htmlFor="documents-bank-filter">
              Банк
            </label>
            <input
              id="documents-bank-filter"
              type="search"
              className="input"
              value={filters.bank_name ?? ''}
              onChange={(e) => setBankNameFromInput(e.target.value)}
              placeholder="Название банка"
              autoComplete="off"
            />
          </div>
          <div className="filter-group">
            <label className="label">Статус</label>
            <select
              className="input"
              value={filters.status || ''}
              onChange={(e) => setFilters({ ...filters, status: e.target.value || undefined })}
            >
              <option value="">Все</option>
              <option value="pending">Ожидает</option>
              <option value="processing">Обрабатывается</option>
              <option value="completed">Завершен</option>
              <option value="failed">Ошибка</option>
            </select>
          </div>

          <div className="filter-group">
            <label className="label">Подлинность</label>
            <select
              className="input"
              value={filters.authenticity_status || ''}
              onChange={(e) =>
                setFilters({ ...filters, authenticity_status: e.target.value || undefined })
              }
            >
              <option value="">Все</option>
              <option value="authentic">Подлинный</option>
              <option value="suspicious">Подозрительный</option>
              <option value="fake">Поддельный</option>
            </select>
          </div>

          <div className="filter-group">
            <label className="label">Вердикт</label>
            <select
              className="input"
              value={filters.primary_verdict || ''}
              onChange={(e) =>
                setFilters({ ...filters, primary_verdict: e.target.value || undefined, page: 1 })
              }
            >
              <option value="">Все</option>
              {PRIMARY_VERDICT_OPTIONS.map((code) => (
                <option key={code} value={code}>
                  {verdictLabel(code)}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {documents.length === 0 ? (
        <div className="empty-state card">
          <p>Документы не найдены</p>
          <p className="empty-state-hint">
            Чтобы загрузить чеки, перейдите на вкладку «Загрузка».
          </p>
        </div>
      ) : (
        <>
          <div className="documents-grid">
            {documents.map((doc) => (
              <div key={doc.document_id} className="document-card card">
                <div className="document-thumbnail">
                  <DocumentThumbnail
                    documentId={doc.document_id}
                    alt={doc.file_name || ''}
                    className="document-thumbnail-img"
                  />
                </div>
                
                <div className="document-info">
                  <h4 className="document-name">{doc.file_name}</h4>
                  
                  <div className="document-meta">
                    <span className={`badge badge-${doc.status === 'completed' ? 'success' : 'info'}`}>
                      {documentStatusRu(doc.status)}
                    </span>
                    {doc.authenticity_status && (
                      <span className={`badge badge-${
                        doc.authenticity_status === 'authentic' ? 'success' :
                        doc.authenticity_status === 'suspicious' ? 'warning' : 'danger'
                      }`}>
                        {authenticityStatusRu(doc.authenticity_status)}
                      </span>
                    )}
                  </div>

                  {doc.bank_name && (
                    <div className="document-detail">
                      <strong>Банк:</strong> {doc.bank_name}
                    </div>
                  )}
                  
                  {doc.extracted_amount && (
                    <div className="document-detail">
                      <strong>Сумма:</strong> {doc.extracted_amount} ₽
                    </div>
                  )}

                  {doc.authenticity_score !== undefined && (
                    <div className="document-detail">
                      <strong>Оценка:</strong> {(doc.authenticity_score * 100).toFixed(1)}%
                    </div>
                  )}
                  {doc.primary_verdict && (
                    <div className="document-detail">
                      <strong>Вердикт:</strong> {verdictLabel(doc.primary_verdict)}
                    </div>
                  )}

                  <div className="document-actions">
                    <Link to={`/documents/${doc.document_id}`} className="btn btn-primary btn-sm">
                      Подробнее
                    </Link>
                    <button
                      onClick={() => handleDelete(doc.document_id)}
                      className="btn btn-danger btn-sm"
                    >
                      Удалить
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="pagination">
            <button
              className="btn btn-secondary"
              disabled={filters.page === 1}
              onClick={() => setFilters({ ...filters, page: (filters.page || 1) - 1 })}
            >
              ← Назад
            </button>
            <span className="pagination-info">
              Страница {filters.page} из {Math.ceil(total / (filters.limit || 20))}
            </span>
            <button
              className="btn btn-secondary"
              disabled={(filters.page || 1) * (filters.limit || 20) >= total}
              onClick={() => setFilters({ ...filters, page: (filters.page || 1) + 1 })}
            >
              Вперед →
            </button>
          </div>
        </>
      )}
    </>
      )}
    </div>
  );
};

