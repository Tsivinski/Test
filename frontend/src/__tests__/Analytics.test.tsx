import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { Analytics } from '../pages/Analytics';
import { api } from '../services/api';

jest.mock('../components/charts/LineChart', () => ({
  LineChart: () => <div data-testid="line-chart" />,
}));
jest.mock('../components/charts/PieChart', () => ({
  PieChart: () => <div data-testid="pie-chart" />,
}));
jest.mock('../components/charts/BarChart', () => ({
  BarChart: () => <div data-testid="bar-chart" />,
}));

jest.mock('../services/api');

const mockApi = api as jest.Mocked<typeof api>;

async function waitForAnalyticsLoaded() {
  await waitFor(() => {
    expect(mockApi.getAnalyticsOverview).toHaveBeenCalledTimes(1);
    expect(mockApi.getAnalyticsTrends).toHaveBeenCalledTimes(1);
    expect(mockApi.getBankStatistics).toHaveBeenCalledTimes(1);
  });
  await waitFor(() => {
    expect(screen.getByRole('button', { name: '🔄 Обновить' })).toBeEnabled();
  });
}

describe('Analytics Page', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockApi.getAnalyticsOverview.mockResolvedValue({
      total_documents: 0,
      documents_today: 0,
      success_rate: 0,
      average_processing_time: 0,
      status_distribution: {},
      authenticity_distribution: {},
      top_banks: [],
    });
    mockApi.getAnalyticsTrends.mockResolvedValue({ period: '30d', time_series: [] });
    mockApi.getBankStatistics.mockResolvedValue({ banks: [], total_banks: 0 });
  });

  it('renders analytics page correctly', async () => {
    render(
      <BrowserRouter>
        <Analytics />
      </BrowserRouter>,
    );

    expect(screen.getByText('Аналитика и статистика')).toBeInTheDocument();
    await waitForAnalyticsLoaded();
  });

  it('renders all metrics cards', async () => {
    render(
      <BrowserRouter>
        <Analytics />
      </BrowserRouter>,
    );

    expect(screen.getByText('Всего документов')).toBeInTheDocument();
    expect(screen.getByText('Документов сегодня')).toBeInTheDocument();
    expect(screen.getByText('Доля успешных')).toBeInTheDocument();
    expect(screen.getByText('Среднее время обработки')).toBeInTheDocument();
    await waitForAnalyticsLoaded();
  });

  it('renders charts section', async () => {
    render(
      <BrowserRouter>
        <Analytics />
      </BrowserRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('Динамика загрузки документов')).toBeInTheDocument();
    });
    await waitForAnalyticsLoaded();
    expect(screen.getByText('Распределение статусов')).toBeInTheDocument();
    expect(screen.getByText('Подлинность')).toBeInTheDocument();
    expect(screen.getByText('Топ банков')).toBeInTheDocument();
  });

  it('renders insights section', async () => {
    render(
      <BrowserRouter>
        <Analytics />
      </BrowserRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText('📊 Ключевые выводы')).toBeInTheDocument();
    });
    await waitForAnalyticsLoaded();
    expect(screen.getByText('Успешность')).toBeInTheDocument();
  });
});
