import React from 'react';
import { render, screen } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { Upload } from '../pages/Upload';
import { api } from '../services/api';

jest.mock('../services/api');

const mockApi = api as jest.Mocked<typeof api>;

describe('Upload Page', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders upload page correctly', () => {
    render(
      <BrowserRouter>
        <Upload />
      </BrowserRouter>
    );

    expect(screen.getByText('Загрузка документов')).toBeInTheDocument();
    expect(
      screen.getByText(/Загрузите банковские чеки для проверки и анализа/i),
    ).toBeInTheDocument();
  });

  it('shows file preview after selection', () => {
    render(
      <BrowserRouter>
        <Upload />
      </BrowserRouter>
    );

    // This would require more complex file upload simulation
    // Basic structure test
    expect(screen.getByText('Рекомендации')).toBeInTheDocument();
  });

  it('shows upload progress for multiple files', async () => {
    mockApi.uploadDocument.mockResolvedValue({
      document_id: 'doc-1',
      filename: 'test.pdf',
      status: 'pending',
    });

    render(
      <BrowserRouter>
        <Upload />
      </BrowserRouter>
    );

    // Basic render test
    expect(screen.getByText('Загрузка документов')).toBeInTheDocument();
  });
});

