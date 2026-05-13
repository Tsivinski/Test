import React from 'react';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { DocumentDetails } from '../pages/DocumentDetails';
import { api } from '../services/api';

jest.mock('../services/api', () => ({
  api: {
    getDocument: jest.fn(),
    getDocumentPreviewBlob: jest.fn(),
    getDocumentXai: jest.fn(),
    downloadDocument: jest.fn(),
    processDocument: jest.fn(),
  },
}));

const mockApi = api as jest.Mocked<typeof api>;

function renderDetails(path = '/documents/doc-1') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/documents/:id" element={<DocumentDetails />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('DocumentDetails Page', () => {
  const baseDocument = {
    id: 1,
    document_id: 'doc-1',
    file_name: 'test-check.pdf',
    filename: 'test-check.pdf',
    status: 'completed',
    bank_name: 'Bank A',
    authenticity_score: 0.95,
    ai_confidence: 0.88,
    created_at: '2024-03-20T10:00:00Z',
    updated_at: '2024-03-20T10:05:00Z',
    extraction_summary: {
      verdicts: [] as string[],
      verdicts_detail: [] as { code: string; message_ru: string }[],
      evidence: {},
    },
    authenticity_details: { verdicts: [] as string[], high_impact: [] as string[] },
  };

  beforeEach(() => {
    jest.clearAllMocks();
    global.URL.createObjectURL = jest.fn(() => 'blob:http://localhost/test-preview');
    global.URL.revokeObjectURL = jest.fn();
    mockApi.getDocument.mockResolvedValue({ ...baseDocument });
    mockApi.getDocumentPreviewBlob.mockResolvedValue(new Blob(['x'], { type: 'image/jpeg' }));
    mockApi.getDocumentXai.mockResolvedValue(null);
  });

  it('renders document details correctly', async () => {
    renderDetails();

    await waitFor(() => {
      expect(mockApi.getDocument).toHaveBeenCalled();
    });
  });

  it('shows XAI visualizations tab', async () => {
    renderDetails();

    await waitFor(() => {
      expect(screen.getByText('📊 Объяснимый ИИ (XAI)')).toBeInTheDocument();
    });
  });

  it('switches between tabs correctly', async () => {
    renderDetails();

    await waitFor(() => {
      expect(screen.getByText('📄 Просмотр')).toBeInTheDocument();
      expect(screen.getByText('🔥 Тепловая карта внимания')).toBeInTheDocument();
    });
  });

  it('shows sidebar insight when there are no verdicts but explainability data exists', async () => {
    mockApi.getDocument.mockResolvedValue({
      ...baseDocument,
      explainability_data: {
        source: 'ocr-structure-fallback',
        confidence_explanation: { overall: 0.95, components: {} },
        feature_importance: [{ name: 'NO_RISK_VERDICTS', importance: 1.0 }],
        regions: [],
      },
    });

    renderDetails();

    await waitFor(() => {
      expect(
        screen.getByText(/Формальных кодов вердикта нет/u, { exact: false }),
      ).toBeInTheDocument();
    });
  });

  it('shows heatmap-specific empty copy for rules-only source without overlay', async () => {
    mockApi.getDocument.mockResolvedValue({
      ...baseDocument,
      explainability_data: {
        source: 'rules-only-fallback',
        regions: [],
        confidence_explanation: { overall: 0.95, components: {} },
      },
    });

    renderDetails();

    await waitFor(() => {
      expect(mockApi.getDocumentPreviewBlob).toHaveBeenCalledWith('doc-1');
    });
    await waitFor(() => {
      expect(screen.getByTitle('Уменьшить')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Тепловая карта/u }));

    await waitFor(() => {
      expect(
        screen.getByText(/не сохранена PNG-маска/u, { exact: false }),
      ).toBeInTheDocument();
    });
  });

  it('shows authenticity divergence hint when XAI overall differs from authenticity_score', async () => {
    mockApi.getDocument.mockResolvedValue({
      ...baseDocument,
      authenticity_score: 0.5,
      explainability_data: {
        source: 'vision+rules',
        confidence_explanation: { overall: 0.95, components: {} },
        feature_importance: [{ name: 'X', importance: 0.5 }],
        regions: [],
      },
    });

    renderDetails();

    await waitFor(() => {
      expect(screen.getByText(/\(≠ XAI\)/u)).toBeInTheDocument();
    });
  });
});
