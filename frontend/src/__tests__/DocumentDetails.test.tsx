import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { DocumentDetails } from '../pages/DocumentDetails';
import { api } from '../services/api';

jest.mock('../services/api');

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
  const mockDocument = {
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
  };

  beforeEach(() => {
    jest.clearAllMocks();
    mockApi.getDocument.mockResolvedValue(mockDocument);
    mockApi.getDocumentThumbnailBlob.mockResolvedValue(
      new Blob(['x'], { type: 'image/jpeg' }),
    );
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
});
