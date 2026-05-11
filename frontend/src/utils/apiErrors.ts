import { AxiosError } from 'axios';

/** Соединение не установлено (бэкенд выключен, неверный URL, нет dev-proxy и т.п.). */
export function isAxiosNetworkError(error: unknown): boolean {
  return error instanceof AxiosError && error.code === 'ERR_NETWORK';
}

type ApiErrBody = {
  detail?: string | Array<{ msg?: string }>;
  message?: string;
  details?: unknown;
  /** Серверный id для поиска в логах / system_logs (см. src/api/main.py). */
  incident_id?: string;
};

function appendIncidentId(text: string, incidentId: string | undefined): string {
  if (!incidentId || text.includes(incidentId)) {
    return text;
  }
  return `${text} (инцидент: ${incidentId})`;
}

/** Уникальные incident_id из нескольких ответов 500 (например, параллельные запросы аналитики). */
export function collectAxiosIncidentIds(errors: unknown[]): string[] {
  const ids: string[] = [];
  for (const e of errors) {
    if (e instanceof AxiosError) {
      const incidentId = (e.response?.data as ApiErrBody | undefined)?.incident_id;
      if (typeof incidentId === 'string' && incidentId.length > 0) {
        ids.push(incidentId);
      }
    }
  }
  return [...new Set(ids)];
}

/** Текст ошибки из ответа FastAPI / обёртки API (detail, message, details, incident_id). */
export function axiosApiErrorMessage(error: unknown, fallback: string): string {
  if (!(error instanceof AxiosError)) {
    return fallback;
  }
  const data = error.response?.data as ApiErrBody | undefined;
  const incidentId = typeof data?.incident_id === 'string' ? data.incident_id : undefined;

  if (typeof data?.detail === 'string') {
    return appendIncidentId(data.detail, incidentId);
  }
  const detailItems = data?.detail;
  if (Array.isArray(detailItems)) {
    return appendIncidentId(
      detailItems.map((x) => x?.msg ?? JSON.stringify(x)).join(', '),
      incidentId,
    );
  }
  if (typeof data?.message === 'string') {
    return appendIncidentId(data.message, incidentId);
  }
  if (data?.details != null) {
    if (typeof data.details === 'string') {
      const d =
        data.details.length > 280 ? `${data.details.slice(0, 280)}…` : data.details;
      return appendIncidentId(d, incidentId);
    }
    try {
      const s = JSON.stringify(data.details);
      const d = s.length > 280 ? `${s.slice(0, 280)}…` : s;
      return appendIncidentId(d, incidentId);
    } catch {
      return appendIncidentId(fallback, incidentId);
    }
  }
  return appendIncidentId(fallback, incidentId);
}

/**
 * Единый текст для тостов: что проверить в первую очередь.
 * В dev запросы к API идут через CRA (npm start) → setupProxy на :8000.
 */
export const API_UNAVAILABLE_MESSAGE =
  'Нет связи с API (порт 8000). Запустите бэкенд: из корня проекта ./scripts/dev.sh или «uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000»; фронт — «npm start» в папке frontend (после смены .env перезапустите).';
