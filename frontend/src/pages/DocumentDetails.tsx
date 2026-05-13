import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { AxiosError } from 'axios';
import { useRealtimeStore } from '../store/realtimeStore';
import { DocumentViewer } from '../components/document/DocumentViewer';
import { VerdictPanel, Verdict } from '../components/document/VerdictPanel';
import { FeatureImportance } from '../components/xai/FeatureImportance';
import { ConfidenceGauge } from '../components/xai/ConfidenceGauge';
import { HeatmapOverlay } from '../components/xai/HeatmapOverlay';
import { api } from '../services/api';
import { documentStatusRu } from '../utils/ruLabels';
import {
  dedupeVerdictsByCategoryAndMessage,
  evidenceBulletsForVerdict,
  filterRedundantParentFakeProof,
  severityForVerdictCode,
  verdictLongExplainRu,
} from '../utils/verdictXaiExplain';
import './DocumentDetails.css';

/** JSON/API иногда отдаёт версию строкой — без этого актуальная версия overlay не распознаётся. */
function parseHeatmapOverlayVersion(raw: unknown): number | null {
  if (typeof raw === 'number' && Number.isFinite(raw)) {
    return raw;
  }
  if (typeof raw === 'string') {
    const t = raw.trim();
    if (/^\d+$/.test(t)) {
      const n = parseInt(t, 10);
      return Number.isFinite(n) ? n : null;
    }
  }
  return null;
}

function pickHeatmapOverlaySrc(d: Record<string, any>): string | null {
  const fromEx = (ex: Record<string, any> | null | undefined): string | null => {
    if (!ex || typeof ex !== 'object') {
      return null;
    }
    const raw = ex.attention_overlay_base64;
    if (typeof raw !== 'string' || !raw.trim()) {
      return null;
    }
    const s = raw.trim();
    if (s.startsWith('data:image')) {
      return s;
    }
    return `data:image/png;base64,${s}`;
  };
  return fromEx(d?.xai_data) ?? fromEx(d?.explainability_data);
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

function formatDurationSec(totalSec: number): string {
  const s = Math.max(0, Math.floor(totalSec));
  const m = Math.floor(s / 60);
  const r = s % 60;
  if (m <= 0) {
    return `${r} с`;
  }
  return `${m} мин ${String(r).padStart(2, '0')} с`;
}

/** Даты из API: явный Z/offset; иначе naive ISO трактуем как UTC (хранение в БД). */
function parseApiUtcMs(raw: unknown): number | null {
  if (raw == null || raw === '') {
    return null;
  }
  const s = String(raw).trim();
  if (!s) {
    return null;
  }
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) {
    const t = Date.parse(`${s}T00:00:00Z`);
    return Number.isFinite(t) ? t : null;
  }
  const hasTz = /[zZ]$|[+-]\d{2}:?\d{2}$/.test(s);
  const normalized = hasTz ? s : `${s.includes('T') ? s : s.replace(' ', 'T')}Z`;
  const t = Date.parse(normalized);
  return Number.isFinite(t) ? t : null;
}

function buildVerdictsFromDocument(d: Record<string, any>): Verdict[] {
  const list: Verdict[] = [];
  let nid = 1;
  const codesFromDetail = new Set<string>();
  let hadVerdictsDetail = false;

  const pushCodeVerdict = (code: string, message?: string) => {
    const normalizedCode = String(code || '').trim();
    if (!normalizedCode) return;
    list.push({
      id: nid++,
      category: 'Вердикт',
      code: normalizedCode,
      message: message || normalizedCode,
      severity: severityForVerdictCode(normalizedCode),
    });
  };

  const summary = d?.extraction_summary;
  if (summary && typeof summary === 'object') {
    const details = summary.verdicts_detail;
    if (Array.isArray(details)) {
      for (const v of details) {
        if (v && typeof v === 'object' && v.code) {
          const code = String(v.code);
          codesFromDetail.add(code);
          pushCodeVerdict(code, String(v.message_ru || v.code));
        }
      }
      hadVerdictsDetail = details.length > 0;
    }
    if (Array.isArray(summary.verdicts) && !hadVerdictsDetail) {
      for (const code of summary.verdicts) {
        if (typeof code === 'string') {
          pushCodeVerdict(code);
        }
      }
    }
  }

  const auth = d?.authenticity_details;
  if (auth && typeof auth === 'object') {
    const items = auth.items ?? auth.verdicts;
    if (Array.isArray(items)) {
      for (const item of items) {
        if (item && typeof item === 'object' && typeof item.message === 'string') {
          const sev = item.severity;
          const severity: Verdict['severity'] =
            sev === 'critical' || sev === 'high' || sev === 'medium' || sev === 'low'
              ? sev
              : 'medium';
          const itemCode =
            item.code != null && String(item.code).trim() ? String(item.code).trim() : undefined;
          list.push({
            id: nid++,
            category: String(item.category || 'Анализ'),
            message: item.message,
            code: itemCode,
            severity,
            confidence:
              typeof item.confidence === 'number'
                ? item.confidence
                : item.confidence != null
                  ? parseFloat(String(item.confidence))
                  : undefined,
          });
        } else if (typeof item === 'string') {
          const code = item.trim();
          if (!code) continue;
          if (hadVerdictsDetail && codesFromDetail.has(code)) {
            continue;
          }
          pushCodeVerdict(code);
        }
      }
    } else if (typeof auth.summary === 'string') {
      list.push({
        id: nid++,
        category: 'Сводка',
        message: auth.summary,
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
  return dedupeVerdictsByCategoryAndMessage(list);
}

function pickFeatures(d: Record<string, any>): { name: string; importance: number }[] {
  const ex = d?.xai_data ?? d?.explainability_data;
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

function xaiSourceDescriptionRu(source: string): string {
  switch (source) {
    case 'ocr-structure-fallback':
      return (
        'Тепловая карта построена по распознанному тексту (OCR), ключевым полям и эвристикам печати по цвету растра. ' +
        'Это не «карта риска» нейросети по пикселям: если vision-модель не вернула attention или его качество низкое, ' +
        'используется такой fallback — это ожидаемо.'
      );
    case 'vision+rules':
      return (
        'Маска внимания основана на выходе vision-модели (attention по изображению) вместе с правилами проверки. ' +
        'Яркие зоны ближе к тому, куда смотрела модель при классификации.'
      );
    case 'hybrid-vision-ocr':
      return (
        'Гибрид: частично attention vision-модели, частично семантическая подсветка по OCR и реквизитам. ' +
        'Так сглаживаются случаи, когда чистый attention даёт шум.'
      );
    case 'raster-fallback+rules':
      return 'Тепловая карта упрощённая (градиент по растру), когда нет ни vision-attention, ни устойчивой OCR-маски.';
    case 'rules-only-fallback':
      return 'Для этого документа нет сохранённой маски тепловой карты; отображаются только правила и вердикты.';
    default:
      return 'Источник XAI не определён или данные устарели. При необходимости запустите повторную обработку документа.';
  }
}

function confidenceComponentLabelRu(key: string): string {
  const m: Record<string, string> = {
    verdict_signal_strength: 'Влияние числа вердиктов',
    visual_signal_present: 'Наличие визуального сигнала',
    metadata_signal_present: 'Наличие сигнала метаданных',
  };
  return m[key] || key;
}

function summarizeEvidenceKeys(ev: unknown, maxKeys = 24): string {
  if (!ev || typeof ev !== 'object') {
    return '';
  }
  const keys = Object.keys(ev as object).slice(0, maxKeys);
  return keys.length ? keys.join(', ') : '';
}

function pickOverlayReferenceSize(
  xai: Record<string, any> | null,
  explain: unknown,
): { width: number; height: number } | null {
  const dimsFrom = (o: unknown) => {
    if (!o || typeof o !== 'object') {
      return null;
    }
    const r = o as Record<string, any>;
    const w = Number(r.overlay_reference_width);
    const h = Number(r.overlay_reference_height);
    if (!Number.isFinite(w) || !Number.isFinite(h) || w < 1 || h < 1) {
      return null;
    }
    return { width: Math.round(w), height: Math.round(h) };
  };
  return dimsFrom(xai) ?? dimsFrom(explain);
}

function heatmapUnavailableMessage(opts: {
  hasPreview: boolean;
  docStatus: string;
  xaiSource: string;
}): string {
  if (!opts.hasPreview) {
    return 'Превью документа недоступно — маску тепловой карты нельзя показать поверх файла. Дождитесь завершения обработки или нажмите «Обработать снова».';
  }
  if (opts.docStatus && opts.docStatus !== 'completed') {
    return 'Документ ещё не обработан до конца — маска может появиться после статуса «Завершено».';
  }
  if (opts.xaiSource === 'rules-only-fallback') {
    return 'Для этого документа не сохранена PNG-маска: остались только правила и текстовые объяснения. Подробности — во вкладке «Объяснимый ИИ».';
  }
  if (opts.xaiSource === 'ocr-structure-fallback' || opts.xaiSource === 'raster-fallback+rules') {
    return 'Маска тепловой карты не сохранена (например, нет подходящего растра для семантики). Другие поля XAI на соседней вкладке могут быть заполнены. Попробуйте «Обработать снова».';
  }
  return 'Нет сохранённой маски тепловой карты. Она записывается при обработке PDF; для старых записей выполните повторную обработку или backfill explainability.';
}

export const DocumentDetails: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [document, setDocument] = useState<Record<string, any> | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'viewer' | 'heatmap' | 'analysis' | 'parsedText'>('viewer');
  const [imageObjectUrl, setImageObjectUrl] = useState<string | null>(null);
  const [imageLoading, setImageLoading] = useState(false);
  const [xaiData, setXaiData] = useState<Record<string, any> | null>(null);
  const [tick, setTick] = useState(0);
  const [avgProcessingSec, setAvgProcessingSec] = useState<number | null>(null);
  const [wsProgress, setWsProgress] = useState<number | null>(null);
  const [clientProcessingAnchorMs, setClientProcessingAnchorMs] = useState<number | null>(null);
  const processingFallbackStartRef = useRef<number | null>(null);
  const events = useRealtimeStore((s) => s.events);

  const loadDocument = useCallback(
    async (opts?: { silent?: boolean }) => {
      if (!id) {
        return;
      }
      const silent = Boolean(opts?.silent);
      try {
        if (!silent) {
          setIsLoading(true);
        }
        const data = await api.getDocument(id);
        setDocument(data);
        if (data.status === 'completed' || data.status === 'failed') {
          setClientProcessingAnchorMs(null);
        }
        if (silent && data.status === 'completed') {
          try {
            const xai = await api.getDocumentXai(id);
            setXaiData(xai && typeof xai === 'object' ? xai : null);
          } catch {
            setXaiData(null);
          }
        } else if (!silent) {
          try {
            const xai = await api.getDocumentXai(id);
            setXaiData(xai && typeof xai === 'object' ? xai : null);
          } catch {
            setXaiData(null);
          }
        }
      } catch (error: unknown) {
        if (!silent) {
          const ax = error as AxiosError<{ message?: string; detail?: string }>;
          const msg =
            typeof ax.response?.data?.detail === 'string'
              ? ax.response.data.detail
              : ax.response?.data?.message || 'Не удалось загрузить документ';
          toast.error(msg, { id: 'document-details-load' });
          navigate('/documents');
        }
      } finally {
        if (!silent) {
          setIsLoading(false);
        }
      }
    },
    [id, navigate],
  );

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
        const blob = await api.getDocumentPreviewBlob(docId);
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

  useEffect(() => {
    if (document?.status === 'processing' && !document?.processing_started_at) {
      if (processingFallbackStartRef.current == null) {
        processingFallbackStartRef.current = Date.now();
      }
    } else if (document?.status !== 'processing') {
      processingFallbackStartRef.current = null;
    }
  }, [document?.status, document?.processing_started_at]);

  useEffect(() => {
    setClientProcessingAnchorMs(null);
  }, [id]);

  useEffect(() => {
    if (document?.status !== 'processing') {
      return;
    }
    const h = setInterval(() => setTick((x) => x + 1), 1000);
    return () => clearInterval(h);
  }, [document?.status]);

  useEffect(() => {
    if (!id || document?.status !== 'processing') {
      return;
    }
    const h = setInterval(() => {
      void loadDocument({ silent: true });
    }, 2000);
    return () => clearInterval(h);
  }, [id, document?.status, loadDocument]);

  useEffect(() => {
    if (document?.status !== 'processing') {
      setAvgProcessingSec(null);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const ov = await api.getAnalyticsOverview();
        if (
          !cancelled &&
          ov &&
          typeof ov.average_processing_time === 'number' &&
          ov.average_processing_time > 0
        ) {
          setAvgProcessingSec(ov.average_processing_time);
        } else if (!cancelled) {
          setAvgProcessingSec(null);
        }
      } catch {
        if (!cancelled) {
          setAvgProcessingSec(null);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [document?.status]);

  useEffect(() => {
    if (!id || document?.status !== 'processing') {
      setWsProgress(null);
      return;
    }
    const latest = events.find(
      (e) => e.type === 'document_processing' && String(e.data?.document_id) === id,
    );
    if (latest?.data?.progress != null && Number.isFinite(Number(latest.data.progress))) {
      setWsProgress(Number(latest.data.progress));
    }
  }, [events, id, document?.status]);

  useEffect(() => {
    if (!id || !events.length) {
      return;
    }
    const top = events[0];
    if (
      (top.type === 'document_processed' || top.type === 'document_error') &&
      String(top.data?.document_id) === id
    ) {
      void loadDocument({ silent: true });
    }
  }, [events, id, loadDocument]);

  const elapsedProcessingSec = useMemo(() => {
    void tick;
    if (document?.status !== 'processing') {
      return 0;
    }
    const started = parseApiUtcMs(document.processing_started_at);
    const updated = parseApiUtcMs(document.updated_at);
    let anchorMs: number | null = null;
    if (started != null) {
      anchorMs = started;
    }
    if (anchorMs != null && updated != null) {
      anchorMs = Math.max(anchorMs, updated);
    } else if (anchorMs == null && updated != null) {
      anchorMs = updated;
    }
    if (clientProcessingAnchorMs != null) {
      anchorMs =
        anchorMs != null ? Math.max(anchorMs, clientProcessingAnchorMs) : clientProcessingAnchorMs;
    }
    if (anchorMs != null) {
      return Math.max(0, Math.floor((Date.now() - anchorMs) / 1000));
    }
    if (processingFallbackStartRef.current != null) {
      return Math.max(0, Math.floor((Date.now() - processingFallbackStartRef.current) / 1000));
    }
    return 0;
  }, [
    document?.status,
    document?.processing_started_at,
    document?.updated_at,
    clientProcessingAnchorMs,
    tick,
  ]);

  const processingElapsedUnreliable = useMemo(() => {
    if (document?.status !== 'processing' || avgProcessingSec == null || avgProcessingSec <= 0) {
      return false;
    }
    return elapsedProcessingSec > Math.max(avgProcessingSec * 3, 90);
  }, [document?.status, avgProcessingSec, elapsedProcessingSec]);

  const processingEtaSec = useMemo(() => {
    if (document?.status !== 'processing' || avgProcessingSec == null || avgProcessingSec <= 0) {
      return null;
    }
    if (elapsedProcessingSec > Math.max(avgProcessingSec * 3, 90)) {
      return null;
    }
    return Math.max(0, Math.round(avgProcessingSec - elapsedProcessingSec));
  }, [document?.status, avgProcessingSec, elapsedProcessingSec]);

  const latestProcessingEvent = useMemo(
    () =>
      !id
        ? null
        : events.find(
            (e) => e.type === 'document_processing' && String(e.data?.document_id) === id,
          ),
    [events, id],
  );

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
      setClientProcessingAnchorMs(Date.now());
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

  const handleCopyParsedText = useCallback(async () => {
    const t = typeof document?.ocr_text === 'string' ? document.ocr_text : '';
    if (!t.trim()) {
      toast.error('Нет текста для копирования');
      return;
    }
    try {
      await navigator.clipboard.writeText(t);
      toast.success('Текст скопирован в буфер обмена');
    } catch {
      toast.error('Не удалось скопировать');
    }
  }, [document?.ocr_text]);

  const handleCopyFileName = useCallback(async () => {
    if (!document) {
      return;
    }
    const name = pickFileName(document);
    try {
      await navigator.clipboard.writeText(name);
      toast.success('Имя файла скопировано');
    } catch {
      toast.error('Не удалось скопировать имя файла');
    }
  }, [document]);

  const verdicts = useMemo(() => {
    if (!document) {
      return [];
    }
    return buildVerdictsFromDocument(document);
  }, [document]);

  const verdictsForPanel = useMemo(() => filterRedundantParentFakeProof(verdicts), [verdicts]);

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
  const mergedData = { ...document, xai_data: xaiData };
  const heatmapOverlaySrc = pickHeatmapOverlaySrc(mergedData);
  const features = pickFeatures(mergedData);
  const xaiSource = String(
    xaiData?.source ?? document?.explainability_data?.source ?? 'unavailable',
  );
  const xaiFallbackReason = String(
    xaiData?.fallback_reason ?? document?.explainability_data?.fallback_reason ?? '',
  );
  const xaiQualityLevel = String(
    xaiData?.quality_metrics?.level ?? document?.explainability_data?.quality_metrics?.level ?? 'unknown',
  );
  const heatmapLegendNote = String(
    xaiData?.heatmap_legend_note ??
      document?.explainability_data?.heatmap_legend_note ??
      '',
  ).trim();
  const saliencyStats = xaiData?.saliency_stats ?? document?.explainability_data?.saliency_stats;
  const heatmapOverlayVersionRaw =
    xaiData?.heatmap_overlay_version ?? document?.explainability_data?.heatmap_overlay_version;
  const heatmapOverlayVersion = parseHeatmapOverlayVersion(heatmapOverlayVersionRaw);
  const heatmapNeedsDataRefresh = Boolean(heatmapOverlaySrc && heatmapOverlayVersion !== 5);
  const extractionSummary =
    document?.extraction_summary && typeof document.extraction_summary === 'object'
      ? (document.extraction_summary as Record<string, any>)
      : null;
  const verdictsDetail = Array.isArray(extractionSummary?.verdicts_detail)
    ? (extractionSummary!.verdicts_detail as { code?: string; message_ru?: string }[])
    : [];
  const fallbackVerdictCodes = Array.isArray(extractionSummary?.verdicts)
    ? (extractionSummary!.verdicts as string[])
    : [];
  const confidenceExplain = (xaiData?.confidence_explanation ??
    document?.explainability_data?.confidence_explanation) as Record<string, any> | undefined;
  const evidenceForDetails = extractionSummary?.evidence;
  const evidenceKeySummary = summarizeEvidenceKeys(evidenceForDetails);
  const heatmapOverlayRemountKey = `${id ?? ''}-${heatmapOverlayVersion ?? 'na'}-${String(document?.updated_at ?? '')}`;
  const conf =
    pickConfidence(document) ??
    (document.authenticity_score != null ? Number(document.authenticity_score) : null);
  const imageUrl = imageObjectUrl || '';
  const overlayIntrinsic = pickOverlayReferenceSize(xaiData, document?.explainability_data);
  const hasRichXaiContext =
    Boolean(heatmapOverlaySrc) ||
    features.length > 0 ||
    (confidenceExplain && typeof confidenceExplain.overall === 'number');
  const verdictEmptyInsight =
    verdicts.length === 0 && hasRichXaiContext
      ? 'Формальных кодов вердикта нет — правила проверки не выявили проблем. Процент в шапке отражает оценку именно по вердиктам (без кодов типично 95%). Тепловая карта и блок XAI используют отдельные сигналы (OCR, семантика, метаданные); это не список вердиктов.'
      : undefined;
  const heatmapEmptyExplanation = heatmapUnavailableMessage({
    hasPreview: Boolean(imageUrl),
    docStatus: String(document.status ?? ''),
    xaiSource,
  });
  const authScoreNum = document.authenticity_score != null ? Number(document.authenticity_score) : null;
  const xaiOverallNum =
    confidenceExplain && typeof confidenceExplain.overall === 'number'
      ? Number(confidenceExplain.overall)
      : null;
  const authenticityVsXaiDiffers =
    authScoreNum != null &&
    xaiOverallNum != null &&
    Number.isFinite(authScoreNum) &&
    Number.isFinite(xaiOverallNum) &&
    Math.abs(authScoreNum - xaiOverallNum) > 0.005;
  const authenticityHint =
    'Оценка по итогам кодов вердикта и правил (authenticity_score). На вкладке «Объяснимый ИИ» может отображаться отдельный итог explainability (confidence_explanation.overall), если компоненты XAI расходятся с этой оценкой.';

  return (
    <div className="document-details-page">
      <div className="document-details-header">
        <div className="document-details-breadcrumb">
          <button type="button" className="breadcrumb-btn" onClick={() => navigate('/documents')}>
            ← Документы
          </button>
          <span className="breadcrumb-separator">/</span>
          <div className="document-details-title-block">
            <span className="breadcrumb-current document-details-filename" title={displayName}>
              {displayName}
            </span>
            <button
              type="button"
              className="btn btn-secondary btn-sm document-details-copy-name"
              onClick={handleCopyFileName}
            >
              Копировать имя
            </button>
          </div>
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
          <span className="info-value info-value-with-hint" title={authenticityHint}>
            {document.authenticity_score != null
              ? `${Math.round(Number(document.authenticity_score) * 100)}%`
              : '—'}
            {authenticityVsXaiDiffers ? (
              <span
                className="info-xai-divergence"
                title="Отличается от итога explainability на вкладке XAI"
              >
                {' '}
                (≠ XAI)
              </span>
            ) : null}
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

      {document.status === 'processing' && (
        <div className="document-processing-banner" role="status" aria-live="polite">
          <div className="document-processing-spinner" aria-hidden />
          <div className="document-processing-body">
            <div className="document-processing-title">Идёт обработка документа</div>
            <div className="document-processing-meta">
              <span>Прошло: {formatDurationSec(elapsedProcessingSec)}</span>
              {wsProgress != null && wsProgress > 0 ? (
                <span className="document-processing-progress">
                  Прогресс: ~{wsProgress}%
                  {latestProcessingEvent?.data?.stage
                    ? ` (${String(latestProcessingEvent.data.stage)})`
                    : ''}
                </span>
              ) : null}
              {processingEtaSec != null ? (
                <span className="document-processing-eta">
                  Оценка осталось: ~{formatDurationSec(processingEtaSec)} (по среднему времени обработки в
                  компании)
                </span>
              ) : null}
              {processingElapsedUnreliable ? (
                <span className="document-processing-eta document-processing-eta-stale">
                  Сейчас дольше типичного среднего — оценка «осталось» скрыта. Если таймер «Прошло» явно
                  неверен, обновите страницу после завершения обработки.
                </span>
              ) : null}
            </div>
          </div>
        </div>
      )}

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
          className={`tab-btn ${activeTab === 'parsedText' ? 'tab-btn-active' : ''}`}
          onClick={() => setActiveTab('parsedText')}
        >
          📋 Текст документа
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
                  <p>Загрузка preview высокого качества…</p>
                </div>
              )}
              {!imageLoading && imageUrl && (
                <DocumentViewer imageUrl={imageUrl} documentName={displayName} />
              )}
              {!imageLoading && !imageUrl && (
                <div className="document-details-error">
                  <p>Preview недоступен (документ ещё обрабатывается или изображение не создано).</p>
                </div>
              )}
            </>
          )}
          {activeTab === 'heatmap' && (
            <div className="heatmap-tab-content">
              {xaiFallbackReason === 'no_risk_and_no_visual_attention' ? (
                <p className="text-muted">
                  Зон внимания нет: документ без риск-сигналов.
                </p>
              ) : imageUrl && heatmapOverlaySrc ? (
                <>
                  {heatmapNeedsDataRefresh && (
                    <div className="heatmap-upgrade-banner" role="status">
                      <p className="heatmap-upgrade-banner-title">
                        Маска тепловой карты в базе — не последней версии (сейчас:{' '}
                        {heatmapOverlayVersion != null ? `v${heatmapOverlayVersion}` : 'версия не указана'}).
                      </p>
                      <p className="heatmap-upgrade-banner-body">
                        Картинка overlay сохраняется при обработке документа. Чтобы применить маску последней
                        версии (в т.ч. синюю печать по растру), нажмите <strong>«Обработать снова»</strong> выше
                        или выполните полный backfill:{' '}
                        <code>python scripts/backfill_explainability.py</code>. После пересчёта обновите страницу.
                      </p>
                      <p className="heatmap-upgrade-banner-hint text-muted">
                        Пока не пересчитано, внешний вид карты не меняется — это ожидаемо.
                      </p>
                    </div>
                  )}
                  <HeatmapOverlay
                    key={heatmapOverlayRemountKey}
                    imageUrl={imageUrl}
                    overlaySrc={heatmapOverlaySrc}
                    overlayIntrinsicWidth={overlayIntrinsic?.width}
                    overlayIntrinsicHeight={overlayIntrinsic?.height}
                  />
                </>
              ) : xaiFallbackReason === 'visual_attention_unavailable' ? (
                <p className="text-muted">
                  Визуальная тепловая карта для этого документа недоступна (модель не вернула
                  attention overlay). Семантическая маска по OCR/правилам может отсутствовать —
                  подробности во вкладке «Объяснимый ИИ».
                </p>
              ) : (
                <p className="text-muted">{heatmapEmptyExplanation}</p>
              )}
              <div className="heatmap-description">
                <h4>Как читать тепловую карту</h4>
                <p className="xai-source">Источник XAI: {xaiSource}</p>
                <p className="xai-source">
                  Формат overlay:{' '}
                  {heatmapOverlayVersion === 5
                    ? 'актуальный (v5: OCR-семантика, красная и синяя печать по растру, визуальные строки)'
                    : heatmapOverlayVersion === 4
                      ? 'v4 (рекомендуется пересчёт до v5 — синяя печать)'
                      : heatmapOverlayVersion === 3
                        ? 'v3 (рекомендуется пересчёт)'
                        : heatmapOverlayVersion != null
                          ? `v${heatmapOverlayVersion}`
                          : heatmapOverlaySrc
                            ? 'старый (нет v5 в данных)'
                            : '—'}
                </p>
                {heatmapLegendNote ? (
                  <p className="heatmap-legend-note">{heatmapLegendNote}</p>
                ) : (
                  <p className="heatmap-legend-note text-muted">
                    Цвет и яркость — относительная сила сигнала внутри этого чека после нормализации, а не
                    оценка юридического риска.
                  </p>
                )}
                {saliencyStats != null && typeof saliencyStats === 'object' && (
                  <details className="heatmap-saliency-details">
                    <summary>Параметры нормализации маски (для отладки)</summary>
                    <p className="xai-source heatmap-saliency-stats" role="note">
                      {Object.entries(saliencyStats)
                        .map(([k, v]) => `${k}=${String(v)}`)
                        .join(', ')}
                    </p>
                  </details>
                )}
                <p>
                  Полупрозрачная маска (красное — сильнее сигнал, синее — слабее) совмещается с превью
                  чека; текст документа не дублируется.
                </p>
              </div>
            </div>
          )}
          {activeTab === 'parsedText' && (
            <div className="parsed-text-tab-content">
              <p className="text-muted parsed-text-intro">
                Текст, извлечённый парсером при обработке (PDF text layer и связанный пайплайн). Поле{' '}
                <code>ocr_text</code> в API документа.
              </p>
              {typeof document.ocr_text === 'string' && document.ocr_text.trim() ? (
                <>
                  <div className="parsed-text-toolbar">
                    <button type="button" className="btn btn-secondary btn-sm" onClick={handleCopyParsedText}>
                      Копировать весь текст
                    </button>
                  </div>
                  <pre className="document-parsed-text-pre">{document.ocr_text}</pre>
                </>
              ) : (
                <p className="text-muted">
                  Текст ещё не извлечён или документ не прошёл полную обработку. Запустите «Обработать снова».
                </p>
              )}
            </div>
          )}
          {activeTab === 'analysis' && (
            <div className="analysis-tab-content">
              <section className="analysis-section">
                <h4>Объяснение по источнику</h4>
                <p className="xai-source">Источник: {xaiSource}</p>
                <p className="analysis-narrative">{xaiSourceDescriptionRu(xaiSource)}</p>
                <p className="xai-source text-muted">
                  Уровень визуального сигнала (quality_metrics): {xaiQualityLevel}
                </p>
              </section>

              {(verdictsDetail.length > 0 || fallbackVerdictCodes.length > 0) && (
                <section className="analysis-section">
                  <h4>Вердикты проверки</h4>
                  <p className="text-muted analysis-verdict-intro">
                    Ниже для каждого кода: краткая подпись из API, общая логика проверки, короткое резюме по
                    этому чеку (<code>explain_summary_ru</code>) и бытовые факты (<code>explain_bullets</code>).
                    Блок «Технические детали» — поля <code>explain_debug</code> для поддержки; для старых
                    документов возможен только fallback из <code>evidence</code>.
                  </p>
                  <ul className="analysis-verdict-explained-list">
                    {verdictsDetail.map((v, i) => {
                      const code = String(v.code ?? '');
                      const longText = verdictLongExplainRu(code);
                      const apiSummary = (v as { explain_summary_ru?: unknown }).explain_summary_ru;
                      const summaryText =
                        typeof apiSummary === 'string' && apiSummary.trim() ? apiSummary.trim() : '';
                      const apiBullets = Array.isArray((v as { explain_bullets?: unknown }).explain_bullets)
                        ? ((v as { explain_bullets: string[] }).explain_bullets as string[])
                        : [];
                      const apiDebug = Array.isArray((v as { explain_debug?: unknown }).explain_debug)
                        ? ((v as { explain_debug: string[] }).explain_debug as string[])
                        : [];
                      const clientBullets = evidenceBulletsForVerdict(code, evidenceForDetails);
                      const bullets = apiBullets.length > 0 ? apiBullets : clientBullets;
                      const apiSources = Array.isArray((v as { explain_sources?: unknown }).explain_sources)
                        ? ((v as { explain_sources: string[] }).explain_sources as string[])
                        : [];
                      return (
                        <li key={`${code}-${i}`} className="analysis-verdict-detail-card">
                          <div className="analysis-verdict-detail-head">
                            <code className="analysis-verdict-code">{code}</code>
                            <span className="analysis-verdict-short">
                              {String(v.message_ru || v.code || '')}
                            </span>
                          </div>
                          {summaryText ? (
                            <p className="analysis-verdict-summary">{summaryText}</p>
                          ) : null}
                          {longText ? <p className="analysis-verdict-long">{longText}</p> : null}
                          {apiSources.length > 0 ? (
                            <p className="analysis-verdict-sources text-muted">
                              Источники данных: {apiSources.join(', ')}
                            </p>
                          ) : null}
                          {bullets.length > 0 ? (
                            <ul className="analysis-verdict-evidence-bullets">
                              {bullets.map((b, j) => (
                                <li key={j}>{b}</li>
                              ))}
                            </ul>
                          ) : (
                            <p className="text-muted analysis-verdict-no-evidence">
                              Для этого кода в сохранённом <code>extraction_summary</code> нет отдельных
                              explain_bullets и полей в <code>evidence</code> — сработало обобщённое правило;
                              смотрите вкладку «Тепловая карта» и сводку evidence ниже.
                            </p>
                          )}
                          {apiDebug.length > 0 ? (
                            <details className="analysis-verdict-debug">
                              <summary>Технические детали (explain_debug)</summary>
                              <ul className="analysis-verdict-evidence-bullets">
                                {apiDebug.map((b, j) => (
                                  <li key={j}>
                                    <code>{b}</code>
                                  </li>
                                ))}
                              </ul>
                            </details>
                          ) : null}
                        </li>
                      );
                    })}
                    {verdictsDetail.length === 0 &&
                      fallbackVerdictCodes.map((code) => {
                        const longText = verdictLongExplainRu(code);
                        const bullets = evidenceBulletsForVerdict(code, evidenceForDetails);
                        return (
                          <li key={code} className="analysis-verdict-detail-card">
                            <div className="analysis-verdict-detail-head">
                              <code className="analysis-verdict-code">{code}</code>
                            </div>
                            {longText ? <p className="analysis-verdict-long">{longText}</p> : null}
                            {bullets.length > 0 ? (
                              <ul className="analysis-verdict-evidence-bullets">
                                {bullets.map((b, j) => (
                                  <li key={j}>{b}</li>
                                ))}
                              </ul>
                            ) : null}
                          </li>
                        );
                      })}
                  </ul>
                </section>
              )}

              {confidenceExplain && typeof confidenceExplain.overall === 'number' && (
                <section className="analysis-section">
                  <h4>Разбор уверенности</h4>
                  <p className="analysis-confidence-narrative">
                    Итог <strong>{confidenceExplain.overall}</strong> в explainability — это не «вероятность
                    подлинности банка», а сводный числовой показатель по упрощённой модели: чем больше
                    сработавших вердиктов и чем сильнее визуальный/метаданные сигналы, тем ниже итог. Компоненты
                    ниже показывают вклад факторов в эту оценку (0…1).
                  </p>
                  <p>
                    Итоговый показатель в explainability: <strong>{confidenceExplain.overall}</strong>
                  </p>
                  {confidenceExplain.components &&
                    typeof confidenceExplain.components === 'object' && (
                      <ul className="analysis-confidence-components">
                        {Object.entries(confidenceExplain.components as Record<string, number>).map(
                          ([k, val]) => (
                            <li key={k}>
                              <strong>{confidenceComponentLabelRu(k)}:</strong> {String(val)}
                              {k === 'verdict_signal_strength' ? (
                                <span className="text-muted">
                                  {' '}
                                  — растёт с числом кодов вердикта (корень от длины списка, нормировано).
                                </span>
                              ) : null}
                              {k === 'visual_signal_present' ? (
                                <span className="text-muted">
                                  {' '}
                                  — выше, если маска/vision-сигнал сильнее (не fallback-only).
                                </span>
                              ) : null}
                              {k === 'metadata_signal_present' ? (
                                <span className="text-muted">
                                  {' '}
                                  — неноль, если этап метаданных что-то записал в evidence.
                                </span>
                              ) : null}
                            </li>
                          ),
                        )}
                      </ul>
                    )}
                </section>
              )}

              {features.length > 0 && (
                <div className="analysis-grid">
                  <FeatureImportance features={features} title="Важность признаков (по вердиктам)" />
                  {conf != null && (
                    <ConfidenceGauge
                      confidence={conf}
                      label="Оценка подлинности (overall)"
                      size={250}
                    />
                  )}
                </div>
              )}

              {features.length === 0 && conf != null && (
                <div className="analysis-gauge-only">
                  <ConfidenceGauge confidence={conf} label="Оценка подлинности" size={220} />
                </div>
              )}

              {evidenceKeySummary ? (
                <details className="analysis-evidence-details">
                  <summary>Сводка evidence (ключи верхнего уровня)</summary>
                  <p className="text-muted">{evidenceKeySummary}</p>
                </details>
              ) : null}

              {saliencyStats != null && typeof saliencyStats === 'object' ? (
                <details className="analysis-evidence-details">
                  <summary>Параметры тепловой маски (отладка)</summary>
                  <pre className="analysis-debug-pre">{JSON.stringify(saliencyStats, null, 2)}</pre>
                </details>
              ) : null}

              {features.length === 0 &&
                verdictsDetail.length === 0 &&
                fallbackVerdictCodes.length === 0 &&
                !(confidenceExplain && typeof confidenceExplain.overall === 'number') && (
                  <p className="text-muted">
                    Нет сохранённых данных XAI для расширенного объяснения. Запустите полную обработку
                    документа.
                  </p>
                )}
            </div>
          )}
        </div>

        <div className="document-details-sidebar">
          <VerdictPanel verdicts={verdictsForPanel} insightWhenEmpty={verdictEmptyInsight} />
        </div>
      </div>
    </div>
  );
};
