/**
 * API client for backend communication.
 */
import axios, { AxiosInstance, AxiosError } from 'axios';
import { AuthTokens } from '../types';
import {
  getAccessToken,
  getRefreshToken,
  setTokensFromRefresh,
  clearTokens,
} from '../utils/tokenStorage';

/** В dev удобно `/api/v1` + setupProxy; иначе полный URL до бэкенда */
export const API_BASE_URL =
  process.env.REACT_APP_API_URL?.trim() || 'http://127.0.0.1:8000/api/v1';

class ApiClient {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    this.client.interceptors.request.use(
      (config) => {
        const token = getAccessToken();
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    this.client.interceptors.response.use(
      (response) => response,
      async (error: AxiosError) => {
        const originalRequest = error.config as any;

        if (error.response?.status === 401 && !originalRequest._retry) {
          originalRequest._retry = true;

          try {
            const refreshToken = getRefreshToken();
            if (!refreshToken) {
              throw new Error('No refresh token');
            }

            const response = await axios.post<AuthTokens>(
              `${API_BASE_URL}/auth/refresh`,
              { refresh_token: refreshToken }
            );

            const { access_token, refresh_token } = response.data;
            setTokensFromRefresh(access_token, refresh_token);

            originalRequest.headers.Authorization = `Bearer ${access_token}`;
            return this.client(originalRequest);
          } catch (refreshError) {
            clearTokens();
            window.location.href = '/login';
            return Promise.reject(refreshError);
          }
        }

        return Promise.reject(error);
      }
    );
  }

  async login(email: string, password: string): Promise<AuthTokens> {
    const response = await this.client.post<AuthTokens>('/auth/login', {
      email,
      password,
    });
    return response.data;
  }

  async register(data: any): Promise<AuthTokens> {
    const response = await this.client.post<AuthTokens>('/auth/register', data);
    return response.data;
  }

  async logout(): Promise<void> {
    await this.client.post('/auth/logout');
  }

  async getCurrentUser(): Promise<any> {
    const response = await this.client.get('/auth/me');
    return response.data;
  }

  async requestPasswordReset(email: string): Promise<void> {
    await this.client.post('/auth/reset-password', { email });
  }

  async changePassword(oldPassword: string, newPassword: string): Promise<void> {
    await this.client.post('/auth/change-password', {
      old_password: oldPassword,
      new_password: newPassword,
    });
  }

  async updateCurrentUser(data: {
    first_name?: string;
    last_name?: string;
    phone?: string;
    notification_settings?: Record<string, unknown>;
  }): Promise<any> {
    const response = await this.client.put('/users/me', data);
    return response.data;
  }

  async getDocuments(params?: any): Promise<any> {
    const query = params ? { ...params } : {};
    if (query.limit != null && query.page_size == null) {
      query.page_size = query.limit;
      delete query.limit;
    }
    const response = await this.client.get('/documents', { params: query });
    return response.data;
  }

  async getDocument(id: string): Promise<any> {
    const response = await this.client.get(`/documents/${id}`);
    return response.data;
  }

  async getDocumentThumbnailBlob(documentId: string): Promise<Blob> {
    const response = await this.client.get(`/documents/${documentId}/thumbnail`, {
      responseType: 'blob',
    });
    return response.data;
  }

  async uploadDocument(file: File): Promise<any> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await this.client.post('/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }

  async deleteDocument(id: string): Promise<void> {
    await this.client.delete(`/documents/${id}`);
  }

  async downloadDocument(id: string): Promise<Blob> {
    const response = await this.client.get(`/documents/${id}/download`, {
      responseType: 'blob',
    });
    return response.data;
  }

  async exportDocuments(format: 'csv' | 'excel' | 'json', params?: any): Promise<Blob> {
    const response = await this.client.get(`/export/documents/${format}`, {
      params,
      responseType: 'blob',
    });
    return response.data;
  }

  async processDocument(documentId: string): Promise<any> {
    const response = await this.client.post(`/ml/process/${documentId}`);
    return response.data;
  }

  async getAnalyticsOverview(params?: {
    date_from?: string;
    date_to?: string;
    company_id?: number;
  }): Promise<any> {
    const response = await this.client.get('/analytics/overview', { params });
    return response.data;
  }

  async getAnalyticsTrends(
    periodOrRange: string | { date_from: string; date_to: string },
  ): Promise<any> {
    const params =
      typeof periodOrRange === 'string'
        ? { period: periodOrRange }
        : { date_from: periodOrRange.date_from, date_to: periodOrRange.date_to };
    const response = await this.client.get('/analytics/trends', { params });
    return response.data;
  }

  async getBankStatistics(
    limit = 10,
    range?: { date_from?: string; date_to?: string },
  ): Promise<any> {
    const response = await this.client.get('/analytics/banks', {
      params: { limit, ...range },
    });
    return response.data;
  }

  /**
   * Сводный отчёт аналитики (только admin). Blob + имя файла из Content-Disposition.
   */
  async exportAnalyticsReport(params: {
    date_from: string;
    date_to: string;
    company_id?: number;
    report_format?: 'pdf' | 'xlsx' | 'json';
  }): Promise<{ blob: Blob; filename: string }> {
    const report_format = params.report_format ?? 'pdf';
    const response = await this.client.get('/analytics/export/report', {
      params: {
        date_from: params.date_from,
        date_to: params.date_to,
        company_id: params.company_id,
        report_format,
      },
      responseType: 'blob',
    });
    const cd = response.headers['content-disposition'] as string | undefined;
    let filename =
      report_format === 'json'
        ? 'analytics_report.json'
        : report_format === 'xlsx'
          ? 'analytics_report.xlsx'
          : 'analytics_report.pdf';
    if (cd) {
      const star = /filename\*=(?:UTF-8'')?([^;]+)/i.exec(cd);
      const plain = /filename="([^"]+)"/i.exec(cd) || /filename=([^;\s]+)/i.exec(cd);
      const raw = star?.[1]?.trim() || plain?.[1]?.trim();
      if (raw) {
        filename = decodeURIComponent(raw.replace(/^["']|["']$/g, ''));
      }
    }
    return { blob: response.data as Blob, filename };
  }

  async getUsers(params?: any): Promise<any> {
    const response = await this.client.get('/users', { params });
    return response.data;
  }

  async updateUser(userId: number, data: any): Promise<any> {
    const response = await this.client.put(`/users/${userId}`, data);
    return response.data;
  }

  async createUser(data: {
    email: string;
    password: string;
    first_name?: string;
    last_name?: string;
    phone?: string;
    company_id: number;
    role: string;
    telegram_id?: number | null;
  }): Promise<any> {
    const response = await this.client.post('/users', data);
    return response.data;
  }

  async getUser(userId: number): Promise<any> {
    const response = await this.client.get(`/users/${userId}`);
    return response.data;
  }

  async deleteUser(userId: number): Promise<void> {
    await this.client.delete(`/users/${userId}`);
  }

  async getCompanies(params?: any): Promise<any> {
    const response = await this.client.get('/companies', { params });
    return response.data;
  }

  async getCurrentCompany(): Promise<any> {
    const response = await this.client.get('/companies/me');
    return response.data;
  }

  async updateCurrentCompany(data: { name?: string; settings?: Record<string, unknown> }): Promise<any> {
    const response = await this.client.put('/companies/me', data);
    return response.data;
  }

  async createCompany(data: { name: string; settings?: Record<string, unknown> }): Promise<any> {
    const response = await this.client.post('/companies', data);
    return response.data;
  }

  async getSystemSettingsList(): Promise<any> {
    const response = await this.client.get('/settings/system');
    return response.data;
  }

  async getRateLimitingSettings(): Promise<any> {
    const response = await this.client.get('/settings/rate-limiting');
    return response.data;
  }

  async getAiSettingsList(): Promise<any> {
    const response = await this.client.get('/settings/ai');
    return response.data;
  }

  async updateAiSettingsCategory(category: string, settings: Record<string, unknown>): Promise<any> {
    const response = await this.client.put(`/settings/ai/${category}`, { settings });
    return response.data;
  }

  async updateRateLimiting(
    role: string,
    operation: string,
    data: { limit_value: number; window_seconds: number }
  ): Promise<any> {
    const response = await this.client.put(`/settings/rate-limiting/${role}/${operation}`, data);
    return response.data;
  }

  async getAdminMonitoringSystem(): Promise<any> {
    const response = await this.client.get('/admin/monitoring/system');
    return response.data;
  }

  async getAdminMonitoringQueues(): Promise<any> {
    const response = await this.client.get('/admin/monitoring/queues');
    return response.data;
  }

  async getAdminMonitoringErrors(limit = 50): Promise<any> {
    const response = await this.client.get('/admin/monitoring/errors', { params: { limit } });
    return response.data;
  }
}

export const api = new ApiClient();
