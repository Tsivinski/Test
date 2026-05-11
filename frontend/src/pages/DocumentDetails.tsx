import React, { useCallback, useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { AxiosError } from 'axios';
import { DocumentViewer } from '../components/document/DocumentViewer';
import { VerdictPanel, Verdict } from '../components/document/VerdictPanel';
import { FeatureImportance } from '../components/xai/FeatureImportance';
import { ConfidenceGauge } from '../components/xai/ConfidenceGauge';
import { HeatmapOverlay } from '../components/xai/HeatmapOverlay';
import { api } from '../services/api';
import { documentStatusRu } from '../utils/ruLabels';
import './DocumentDetails.css';

interface HeatmapRegion {
  x: number;
  y: number;
  width: number;
  height: number;
  intensity: number;
  label?: string;
}

function pickFileName(d: Record<string, any>): string {
  return d?.file_name || d?.filename || d?.original_filename || 'Документ';
}

function pickBank(d: Record<string, any>): string | null {
  return d?.bank_name || d?.extracted_bank || d?.bank_detected || null;
}

function pickConfidence(d: Record<string, any>): number | null {
  const v = d?.ai_confidence ?? d?.authenticity_confidence ?? d?.confidence;
  if (v == null || v === '') {
    return null;
  }
  const n = typeof v === 'number' ? v : parseFloat(String(v));
  return Number.isFinite(n) ? n : null;
}

function buildVerdictsFromDocument(d: Record<string, any>): Verdict[] {
  const list: Verdict[] = [];
  let nid = 1;
  const details = d?.authenticity_details;
  if (details && typeof details === 'object') {
    const items = details.items ?? details.verdicts;
    if (Array.isArray(items)) {
      for (const item of items) {
        if (item && typeof item === 'object' && typeof item.message === 'string') {
          const sev = item.severity;
          const severity: Verdict['severity'] =
            sev === 'critical' || sev === 'high' || sev === 'medium' || sev === 'low'
              ? sev
              : 'medium';
          list.push({
            id: nid++,
            category: String(item.category || 'Анализ'),
            message: item.message,
            severity,
            confidence:
              typeof item.confidence === 'number'
                ? item.confidence
                : item.confidence != null
                  ? parseFloat(String(item.confidence))
                  : undefined,
          });
        }
      }
    } else if (typeof details.summary === 'string') {
      list.push({
        id: nid++,
        category: 'Сводка',
        message: details.summary,
        severity: 'medium',
      });
    }
  }
  if (d?.ai_verdict) {
    list.push({
      id: nid++,
      category: 'Модель',
      message: String(d.ai_verdict),
      severity: 'low',
      confidence: pickConfidence(d) ?? undefined,
    });
  }
  if (d?.error_message) {
    list.push({
      id: nid++,
      category: 'Ошибка',
      message: String(d.error_message),
      severity: 'critical',
    });
  }
  return list;
}

function pickHeatmapRegions(d: Record<string, any>): HeatmapRegion[] {
  const ex = d?.explainability_data;
  if (ex && Array.isArray(ex.regions)) {
    return ex.regions.filter(
      (r: any) =>
        r &&
        typeof r.x === 'number' &&
        typeof r.y === 'number' &&
        typeof r.width === 'number' &&
        typeof r.height === 'number',
    );
  }
  const vis = d?.visual_analysis;
  if (vis && Array.isArray(vis.regions)) {
    return vis.regions.filter(
      (r: any) =>
        r &&
        typeof r.x === 'number' &&
        typeof r.y === 'number' &&
        typeof r.width === 'number' &&
        typeof r.height === 'number',
    );
  }
  return [];
}

function pickFeatures(d: Record<string, any>): { name: string; importance: number }[] {
  const ex = d?.explainability_data;
  const raw = ex?.feature_importance ?? ex?.features;
  if (!Array.isArray(raw)) {
    return [];
  }
  return raw
    .map((f: any) => ({
      name: String(f?.name ?? f?.feature ?? '—'),
      importance: typeof f?.importance === 'number' ? f.importance : parseFloat(String(f?.score ?? 0)) || 0,
    }))
    .filter((f) => f.importance > 0);
}

export const DocumentDetails: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [document, setDocument] = useState<Record<string, any> | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'viewer' | 'heatmap' | 'analysis'>('viewer');
  const [imageObjectUrl, setImageObjectUrl] = useState<string | null>(null);
  const [imageLoading, setImageLoading] = useState(false);

  const loadDocument = useCallback(async () => {
    if (!id) {
      return;
    }
    try {
      setIsLoading(true);
      const data = await api.getDocument(id);
      setDocument(data);
    } catch (error: unknown) {
      const ax = error as AxiosError<{ message?: string; detail?: string }>;
      const msg =
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : ax.response?.data?.message || 'Не удалось загрузить документ';
      toast.error(msg, { id: 'document-details-load' });
      navigate('/documents');
    } finally {
      setIsLoading(false);
    }
  }, [id, navigate]);

  useEffect(() => {
    if (id) {
      loadDocument();
    }
  }, [id, loadDocument]);

  useEffect(() => {
    const docId = document?.document_id as string | undefined;
    if (!docId) {
      setImageObjectUrl(null);
      return;
    }
    let url: string | null = null;
    let cancelled = false;
    setImageLoading(true);
    (async () => {
      try {
        const blob = await api.getDocumentThumbnailBlob(docId);
        if (cancelled) {
          return;
        }
        url = URL.createObjectURL(blob);
        setImageObjectUrl(url);
      } catch {
        if (!cancelled) {
          setImageObjectUrl(null);
        }
      } finally {
        if (!cancelled) {
          setImageLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
      if (url) {
        URL.revokeObjectURL(url);
      }
    };
  }, [document?.document_id]);

  const handleExport = async () => {
    if (!document?.document_id) {
      return;
    }
    try {
      const blob = await api.downloadDocument(document.document_id);
      const name = pickFileName(document);
      const ext = document.file_type || '.pdf';
      const suffix = typeof ext === 'string' && ext.startsWith('.') ? ext : `.${ext}`;
      const url = window.URL.createObjectURL(blob);
      const a = window.document.createElement('a');
      a.href = url;
      a.download = name.endsWith(suffix) ? name : `${name}${suffix}`;
      window.document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      window.document.body.removeChild(a);
      toast.success('Файл скачан');
    } catch {
      toast.error('Не удалось скачать файл');
    }
  };

  const handleReprocess = async () => {
    if (!document?.document_id) {
      return;
    }
    try {
      await api.processDocument(document.document_id);
      toast.success('Повторная обработка запущена');
      await loadDocument();
    } catch (error: unknown) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось запустить обработку',
      );
    }
  };

  if (isLoading) {
    return (
      <div className="document-details-loading">
        <div className="spinner"></div>
        <p>Загрузка документа…</p>
      </div>
    );
  }

  if (!document) {
    return (
      <div className="document-details-error">
        <h2>Документ не найден</h2>
        <button type="button" className="btn btn-primary" onClick={() => navigate('/documents')}>
          К списку документов
        </button>
      </div>
    );
  }

  const displayName = pickFileName(document);
  const verdicts = buildVerdictsFromDocument(document);
  const heatmapRegions = pickHeatmapRegions(document);
  const features = pickFeatures(document);
  const conf =
    pickConfidence(document) ??
    (document.authenticity_score != null ? Number(document.authenticity_score) : null);
  const imageUrl = imageObjectUrl || '';

  return (
    <div className="document-details-page">
      <div className="document-details-header">
        <div className="document-details-breadcrumb">
          <button type="button" className="breadcrumb-btn" onClick={() => navigate('/documents')}>
            ← Документы
          </button>
          <span className="breadcrumb-separator">/</span>
          <span className="breadcrumb-current">{displayName}</span>
        </div>
        <div className="document-details-actions">
          <button type="button" className="btn btn-secondary" onClick={handleReprocess}>
            🔄 Обработать снова
          </button>
          <button type="button" className="btn btn-primary" onClick={handleExport}>
            📄 Скачать файл
          </button>
        </div>
      </div>

      <div className="document-details-info-bar">
        <div className="info-item">
          <span className="info-label">Статус:</span>
          <span className={`info-value status-${document.status}`}>
            {documentStatusRu(document.status)}
          </span>
        </div>
        <div className="info-item">
          <span className="info-label">Банк:</span>
          <span className="info-value">{pickBank(document) || 'Не определён'}</span>
        </div>
        <div className="info-item">
          <span className="info-label">Подлинность:</span>
          <span className="info-value">
            {document.authenticity_score != null
              ? `${Math.round(Number(document.authenticity_score) * 100)}%`
              : '—'}
          </span>
        </div>
        <div className="info-item">
          <span className="info-label">Обновлено:</span>
          <span className="info-value">
            {document.updated_at
              ? new Date(document.updated_at).toLocaleString('ru-RU')
              : '—'}
          </span>
        </div>
      </div>

      <div className="document-details-tabs">
        <button
          type="button"
          className={`tab-btn ${activeTab === 'viewer' ? 'tab-btn-active' : ''}`}
          onClick={() => setActiveTab('viewer')}
        >
          📄 Просмотр
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === 'heatmap' ? 'tab-btn-active' : ''}`}
          onClick={() => setActiveTab('heatmap')}
        >
          🔥 Тепловая карта внимания
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === 'analysis' ? 'tab-btn-active' : ''}`}
          onClick={() => setActiveTab('analysis')}
        >
          📊 Объяснимый ИИ (XAI)
        </button>
      </div>

      <div className="document-details-content">
        <div className="document-details-main">
          {activeTab === 'viewer' && (
            <>
              {imageLoading && (
                <div className="document-details-loading">
                  <div className="spinner"></div>
                  <p>Загрузка превью…</p>
                </div>
              )}
              {!imageLoading && imageUrl && (
                <DocumentViewer imageUrl={imageUrl} documentName={displayName} />
              )}
              {!imageLoading && !imageUrl && (
                <div className="document-details-error">
                  <p>Превью недоступно (документ ещё обрабатывается или миниатюра не создана).</p>
                </div>
              )}
            </>
          )}
          {activeTab === 'heatmap' && (
            <div className="heatmap-tab-content">
              {imageUrl && heatmapRegions.length > 0 ? (
                <HeatmapOverlay imageUrl={imageUrl} regions={heatmapRegions} showLabels={true} />
              ) : (
                <p className="text-muted">
                  Нет данных тепловой карты для этого документа. Они появятся после анализа моделью.
                </p>
              )}
              <div className="heatmap-description">
                <h4>Как читать тепловую карту</h4>
                <p>
                  Карта показывает области документа, на которых модель сосредоточилась. Красные и
                  оранжевые зоны — более высокое внимание.
                </p>
              </div>
            </div>
          )}
          {activeTab === 'analysis' && (
            <div className="analysis-tab-content">
              {features.length > 0 ? (
                <div className="analysis-grid">
                  <FeatureImportance features={features} title="Важность признаков" />
                  <ConfidenceGauge
                    confidence={conf != null ? conf : 0}
                    label="Общая уверенность модели"
                    size={250}
                  />
                </div>
              ) : (
                <p className="text-muted">
                  Нет данных объяснимого ИИ для этого документа. Они появятся после полного анализа.
                </p>
              )}
              {features.length > 0 && (
                <div className="analysis-explanation">
                  <h4>Как интерпретировать XAI:</h4>
                  <ul>
                    <li>
                      <strong>Важность признаков:</strong> какие характеристики документа сильнее
                      всего повлияли на решение модели
                    </li>
                    <li>
                      <strong>Уверенность:</strong> насколько модель уверена в прогнозе
                    </li>
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="document-details-sidebar">
          <VerdictPanel verdicts={verdicts} />
        </div>
      </div>
    </div>
  );
};
