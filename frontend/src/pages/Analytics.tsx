import React, { useCallback, useEffect, useRef, useState } from 'react';
import toast from 'react-hot-toast';
import { LineChart } from '../components/charts/LineChart';
import { PieChart } from '../components/charts/PieChart';
import { BarChart } from '../components/charts/BarChart';
import { MetricsCard } from '../components/analytics/MetricsCard';
import { TrendIndicator } from '../components/analytics/TrendIndicator';
import { api } from '../services/api';
import { useAuthStore } from '../store/authStore';
import { axiosApiErrorMessage, collectAxiosIncidentIds } from '../utils/apiErrors';
import { documentStatusRu, authenticityStatusRu } from '../utils/ruLabels';
import './Analytics.css';

/** Локальная календарная дата YYYY-MM-DD (без сдвига UTC). */
function toIsoDateLocal(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

/** Секунды для карточки «Среднее время обработки» (русская запятая в дробной части). */
function formatAvgProcessingSeconds(value: number | null | undefined): string {
  if (value == null || Number.isNaN(Number(value))) return '—';
  return `${Number(value).toLocaleString('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  })} с`;
}

type DateRangePreset = '7d' | '30d' | '90d' | 'custom';

type ResolvedAnalyticsRange =
  | { ok: false }
  | {
      ok: true;
      overviewParams: { date_from: string; date_to?: string };
      trendsArg: string | { date_from: string; date_to: string };
      bankRange: { date_from?: string; date_to?: string };
      exportRange: { date_from: string; date_to: string };
    };

function resolveAnalyticsRange(
  dateRange: DateRangePreset,
  customDateFrom: string,
  customDateTo: string,
): ResolvedAnalyticsRange {
  if (dateRange === 'custom') {
    if (customDateFrom > customDateTo) {
      return { ok: false };
    }
    return {
      ok: true,
      overviewParams: { date_from: customDateFrom, date_to: customDateTo },
      trendsArg: { date_from: customDateFrom, date_to: customDateTo },
      bankRange: { date_from: customDateFrom, date_to: customDateTo },
      exportRange: { date_from: customDateFrom, date_to: customDateTo },
    };
  }
  const days = dateRange === '7d' ? 7 : dateRange === '90d' ? 90 : 30;
  const to = new Date();
  const from = new Date(to);
  from.setDate(from.getDate() - days);
  const date_from = toIsoDateLocal(from);
  const date_to = toIsoDateLocal(to);
  return {
    ok: true,
    overviewParams: { date_from, date_to },
    trendsArg: dateRange,
    bankRange: { date_from, date_to },
    exportRange: { date_from, date_to },
  };
}

function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function trendFromSeries(series: { count: number }[] | undefined): {
  value: number;
  isPositive: boolean;
} | undefined {
  if (!series?.length) {
    return undefined;
  }
  const mid = Math.floor(series.length / 2) || 1;
  const a = series.slice(0, mid).reduce((s, x) => s + x.count, 0);
  const b = series.slice(mid).reduce((s, x) => s + x.count, 0);
  if (a === 0) {
    return { value: b > 0 ? 100 : 0, isPositive: b >= 0 };
  }
  const pct = ((b - a) / a) * 100;
  return { value: Math.round(Math.abs(pct) * 10) / 10, isPositive: pct >= 0 };
}

const VERDICT_LABELS: Record<string, string> = {
  PROOF_EXISTS: 'Дубликат чека',
  INCORRECT: 'Не похож на чек',
  WRONG_STATUS: 'Неверный статус',
  DATE_NOT_MATCH: 'Проблема даты',
  UNKNOWN_FILE: 'Неизвестный файл',
  UNKNOWN_PRODUCER: 'Нетипичный producer',
  WRONG_BYTES: 'Аномалии структуры',
  FAKE_PROOF: 'Подделка',
  FAKE_PROOF_WRONG_METADATA: 'Подделка: метаданные',
  FAKE_PROOF_MODIFIED: 'Подделка: модификация',
  FAKE_PROOF_FONTS_NOT_MATCH: 'Подделка: шрифты',
  FAKE_PROOF_WRONG_LOGO_POSITION: 'Подделка: логотип',
  ML_HIGH_FAKE_RISK: 'Высокий риск ML',
};

function verdictLabel(code: string): string {
  return VERDICT_LABELS[code] || code;
}

export const Analytics: React.FC = () => {
  const { user } = useAuthStore();
  const [dateRange, setDateRange] = useState<DateRangePreset>('30d');
  const [customDateFrom, setCustomDateFrom] = useState<string>(() => {
    const to = new Date();
    const from = new Date(to);
    from.setDate(from.getDate() - 29);
    return toIsoDateLocal(from);
  });
  const [customDateTo, setCustomDateTo] = useState<string>(() => toIsoDateLocal(new Date()));
  const [isLoading, setIsLoading] = useState(false);
  const [overview, setOverview] = useState<any>(null);
  const [trends, setTrends] = useState<any>(null);
  const [banksPayload, setBanksPayload] = useState<any>(null);
  const [isExporting, setIsExporting] = useState(false);
  const loadEpochRef = useRef(0);

  const load = useCallback(async () => {
    const epoch = ++loadEpochRef.current;
    setIsLoading(true);
    try {
      const resolved = resolveAnalyticsRange(dateRange, customDateFrom, customDateTo);
      if (!resolved.ok) {
        toast.error('Дата «с» не может быть позже даты «по»');
        setIsLoading(false);
        return;
      }
      const { overviewParams, trendsArg, bankRange } = resolved;

      const settled = await Promise.allSettled([
        api.getAnalyticsOverview(overviewParams),
        api.getAnalyticsTrends(trendsArg),
        api.getBankStatistics(10, bankRange),
      ]);

      if (epoch !== loadEpochRef.current) {
        return;
      }

      const [rOv, rTr, rBk] = settled;
      let failures = 0;
      if (rOv.status === 'fulfilled') {
        setOverview(rOv.value);
      } else {
        failures++;
        console.error('analytics overview', rOv.reason);
      }
      if (rTr.status === 'fulfilled') {
        setTrends(rTr.value);
      } else {
        failures++;
        console.error('analytics trends', rTr.reason);
      }
      if (rBk.status === 'fulfilled') {
        setBanksPayload(rBk.value);
      } else {
        failures++;
        console.error('analytics banks', rBk.reason);
      }

      const rejected = settled.filter(
        (s): s is PromiseRejectedResult => s.status === 'rejected',
      );
      const incidents = collectAxiosIncidentIds(rejected.map((r) => r.reason));

      if (failures === 0) {
        toast.dismiss('analytics-load-error');
      } else if (failures === 3) {
        const msg =
          incidents.length > 0
            ? `Не удалось загрузить аналитику (инциденты: ${incidents.join(', ')})`
            : axiosApiErrorMessage(rejected[0]?.reason, 'Не удалось загрузить аналитику');
        toast.error(msg, { id: 'analytics-load-error' });
      } else {
        const msg =
          incidents.length > 0
            ? `Часть данных аналитики не загрузилась. Инц.: ${incidents.join(', ')}`
            : 'Часть данных аналитики не загрузилась. Графики могут быть неполными.';
        toast(msg, { id: 'analytics-load-error', icon: '⚠️' });
      }
    } catch (error) {
      if (epoch !== loadEpochRef.current) {
        return;
      }
      toast.error(axiosApiErrorMessage(error, 'Не удалось загрузить аналитику'), {
        id: 'analytics-load-error',
      });
    } finally {
      if (epoch === loadEpochRef.current) {
        setIsLoading(false);
      }
    }
  }, [dateRange, customDateFrom, customDateTo]);

  useEffect(() => {
    load();
  }, [load]);

  const timeSeries = trends?.time_series as { date: string; count: number }[] | undefined;
  const documentsOverTimeData = {
    labels: (timeSeries || []).map((p) =>
      new Date(p.date).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' }),
    ),
    datasets: [
      {
        label: 'Документов по дням',
        data: (timeSeries || []).map((p) => p.count),
        borderColor: 'rgba(59, 130, 246, 1)',
        backgroundColor: 'rgba(59, 130, 246, 0.1)',
      },
    ],
  };

  const statusDist = overview?.status_distribution as Record<string, number> | undefined;
  const statusLabels = statusDist
    ? Object.keys(statusDist).map((k) => documentStatusRu(k))
    : ['Нет данных'];
  const statusValues = statusDist ? Object.values(statusDist) : [1];
  const statusDistributionData = {
    labels: statusLabels,
    datasets: [
      {
        data: statusValues,
        backgroundColor: [
          'rgba(16, 185, 129, 0.8)',
          'rgba(245, 158, 11, 0.8)',
          'rgba(239, 68, 68, 0.8)',
          'rgba(100, 116, 139, 0.8)',
          'rgba(139, 92, 246, 0.8)',
        ],
        borderColor: [
          'rgba(16, 185, 129, 1)',
          'rgba(245, 158, 11, 1)',
          'rgba(239, 68, 68, 1)',
          'rgba(100, 116, 139, 1)',
          'rgba(139, 92, 246, 1)',
        ],
      },
    ],
  };

  const authDist = overview?.authenticity_distribution as Record<string, number> | undefined;
  const authLabels = authDist
    ? Object.keys(authDist).map((k) => authenticityStatusRu(k))
    : ['Нет данных'];
  const authValues = authDist ? Object.values(authDist) : [1];
  const authenticityPieData = {
    labels: authLabels,
    datasets: [
      {
        data: authValues,
        backgroundColor: [
          'rgba(16, 185, 129, 0.8)',
          'rgba(245, 158, 11, 0.8)',
          'rgba(239, 68, 68, 0.8)',
          'rgba(100, 116, 139, 0.8)',
        ],
        borderColor: [
          'rgba(16, 185, 129, 1)',
          'rgba(245, 158, 11, 1)',
          'rgba(239, 68, 68, 1)',
          'rgba(100, 116, 139, 1)',
        ],
      },
    ],
  };

  const banks = (banksPayload?.banks || overview?.top_banks || []) as {
    bank_name?: string;
    document_count?: number;
    count?: number;
  }[];
  const bankDetectionData = {
    labels: banks.length
      ? banks.map((b) => b.bank_name || '—')
      : ['Нет данных'],
    datasets: [
      {
        label: 'Документы',
        data: banks.length ? banks.map((b) => b.document_count ?? b.count ?? 0) : [0],
        backgroundColor: 'rgba(59, 130, 246, 0.8)',
        borderColor: 'rgba(59, 130, 246, 1)',
      },
    ],
  };

  const verdictDist = overview?.verdict_distribution as Record<string, number> | undefined;
  const verdictEntries = verdictDist ? Object.entries(verdictDist).sort((a, b) => b[1] - a[1]) : [];
  const verdictDistributionData = {
    labels: verdictEntries.length ? verdictEntries.map(([k]) => verdictLabel(k)) : ['Нет данных'],
    datasets: [
      {
        label: 'Документы',
        data: verdictEntries.length ? verdictEntries.map(([, v]) => v) : [0],
        backgroundColor: 'rgba(99, 102, 241, 0.8)',
        borderColor: 'rgba(99, 102, 241, 1)',
      },
    ],
  };

  const lineTrend = trendFromSeries(timeSeries);
  const successRate = overview?.success_rate ?? 0;
  const totalDocs = overview?.total_documents ?? 0;

  const handleExport = async () => {
    const resolved = resolveAnalyticsRange(dateRange, customDateFrom, customDateTo);
    if (!resolved.ok) {
      toast.error('Дата «с» не может быть позже даты «по»');
      return;
    }
    setIsExporting(true);
    try {
      const { blob, filename } = await api.exportAnalyticsReport({
        ...resolved.exportRange,
        report_format: 'pdf',
      });
      triggerBlobDownload(blob, filename);
      toast.success('Отчёт сохранён');
    } catch (error) {
      toast.error(axiosApiErrorMessage(error, 'Не удалось выгрузить отчёт'));
    } finally {
      setIsExporting(false);
    }
  };

  const volumeTrend = lineTrend;

  return (
    <div className="analytics-page">
      <div className="analytics-header">
        <div>
          <h1 className="analytics-title">Аналитика и статистика</h1>
          <p className="analytics-subtitle">Данные из API за выбранный период</p>
        </div>
        <div className="analytics-actions">
          <button className="btn btn-secondary" onClick={() => load()} disabled={isLoading}>
            {isLoading ? '🔄 Обновление…' : '🔄 Обновить'}
          </button>
          {user?.role === 'admin' && (
            <button
              className="btn btn-primary"
              onClick={() => void handleExport()}
              disabled={isExporting || isLoading}
            >
              {isExporting ? '📥 Подготовка…' : '📊 Экспорт отчёта'}
            </button>
          )}
        </div>
      </div>

      <div className="analytics-filters">
        <div className="filter-group">
          <label className="filter-label">Период:</label>
          <div className="filter-buttons">
            <button
              type="button"
              className={`filter-btn ${dateRange === '7d' ? 'filter-btn-active' : ''}`}
              onClick={() => setDateRange('7d')}
            >
              7 дней
            </button>
            <button
              type="button"
              className={`filter-btn ${dateRange === '30d' ? 'filter-btn-active' : ''}`}
              onClick={() => setDateRange('30d')}
            >
              30 дней
            </button>
            <button
              type="button"
              className={`filter-btn ${dateRange === '90d' ? 'filter-btn-active' : ''}`}
              onClick={() => setDateRange('90d')}
            >
              90 дней
            </button>
            <button
              type="button"
              className={`filter-btn ${dateRange === 'custom' ? 'filter-btn-active' : ''}`}
              onClick={() => {
                if (dateRange !== 'custom') {
                  const to = new Date();
                  const from = new Date(to);
                  from.setDate(from.getDate() - 29);
                  setCustomDateFrom(toIsoDateLocal(from));
                  setCustomDateTo(toIsoDateLocal(to));
                }
                setDateRange('custom');
              }}
            >
              Свой период
            </button>
          </div>
          {dateRange === 'custom' && (
            <div className="analytics-custom-dates">
              <label className="analytics-date-field">
                <span className="analytics-date-label">С</span>
                <input
                  type="date"
                  className="analytics-date-input"
                  value={customDateFrom}
                  max={customDateTo}
                  onChange={(e) => setCustomDateFrom(e.target.value)}
                />
              </label>
              <label className="analytics-date-field">
                <span className="analytics-date-label">По</span>
                <input
                  type="date"
                  className="analytics-date-input"
                  value={customDateTo}
                  min={customDateFrom}
                  onChange={(e) => setCustomDateTo(e.target.value)}
                />
              </label>
            </div>
          )}
        </div>
      </div>

      <div className="analytics-metrics-grid">
        <MetricsCard
          title="Всего документов"
          value={(totalDocs as number).toLocaleString('ru-RU')}
          icon="📄"
          trend={volumeTrend}
        />
        <MetricsCard
          title="Документов сегодня"
          value={overview?.documents_today ?? 0}
          icon="🕒"
          subtitle="По данным сервера (UTC)"
        />
        <MetricsCard title="Доля успешных" value={`${successRate}%`} icon="✅" />
        <MetricsCard
          title="Среднее время обработки"
          value={formatAvgProcessingSeconds(overview?.average_processing_time)}
          icon="⚡"
          subtitle="Значение с бэкенда (может быть усреднённым)"
        />
      </div>

      <div className="analytics-charts-section">
        <div className="chart-container chart-full-width">
          <div className="chart-header">
            <h3 className="chart-title">Динамика загрузки документов</h3>
            {lineTrend && <TrendIndicator value={lineTrend.value} label="к прошлой половине периода" />}
          </div>
          <LineChart data={documentsOverTimeData} height={350} />
        </div>

        <div className="analytics-charts-row">
          <div className="chart-container">
            <h3 className="chart-title">Распределение статусов</h3>
            <PieChart data={statusDistributionData} height={300} />
          </div>
          <div className="chart-container">
            <h3 className="chart-title">Подлинность</h3>
            <PieChart data={authenticityPieData} height={300} />
          </div>
        </div>

        <div className="chart-container chart-full-width">
          <h3 className="chart-title">Топ банков</h3>
          <BarChart data={bankDetectionData} height={350} horizontal={true} />
        </div>

        <div className="chart-container chart-full-width">
          <h3 className="chart-title">Распределение первичных вердиктов</h3>
          <BarChart data={verdictDistributionData} height={350} horizontal={true} />
        </div>
      </div>

      <div className="analytics-insights">
        <h3 className="insights-title">📊 Ключевые выводы</h3>
        <div className="insights-grid">
          <div className="insight-card">
            <span className="insight-icon">🎯</span>
            <div className="insight-content">
              <h4>Успешность</h4>
              <p>
                Доля завершённых среди всех документов в выбранном окне: около {successRate}%.
                {successRate >= 85
                  ? ' Показатель стабильный.'
                  : ' Имеет смысл проверить ошибки обработки.'}
              </p>
            </div>
          </div>
          <div className="insight-card">
            <span className="insight-icon">📈</span>
            <div className="insight-content">
              <h4>Объём</h4>
              <p>
                Всего документов за фильтр: {totalDocs}.
                {volumeTrend
                  ? ` Изменение активности ко второй половине периода: ${volumeTrend.isPositive ? '+' : '−'}${volumeTrend.value}%.`
                  : ''}
              </p>
            </div>
          </div>
          <div className="insight-card">
            <span className="insight-icon">🏦</span>
            <div className="insight-content">
              <h4>Банки</h4>
              <p>
                В топе по числу документов:{' '}
                {banks.length
                  ? banks
                      .slice(0, 3)
                      .map((b) => b.bank_name)
                      .join(', ')
                  : 'пока нет данных'}
                .
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
