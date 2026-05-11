import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { DropZone } from '../components/upload/DropZone';
import { UploadProgress, UploadFile } from '../components/upload/UploadProgress';
import { FilePreview } from '../components/upload/FilePreview';
import { api } from '../services/api';
import './Upload.css';

export interface UploadProps {
  /** Встроено в страницу «Документы» — чуть компактнее отступы */
  embedded?: boolean;
}

export const Upload: React.FC<UploadProps> = ({ embedded = false }) => {
  const navigate = useNavigate();
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [uploadFiles, setUploadFiles] = useState<UploadFile[]>([]);
  const [isUploading, setIsUploading] = useState(false);

  const handleFilesSelected = (files: File[]) => {
    const existingNames = new Set(selectedFiles.map((f) => f.name));
    const newFiles = files.filter((f) => !existingNames.has(f.name));

    if (newFiles.length < files.length) {
      toast.error('Часть файлов уже добавлена и пропущена');
    }

    setSelectedFiles((prev) => [...prev, ...newFiles]);
    toast.success(`Добавлено файлов: ${newFiles.length}`);
  };

  const handleRemoveFile = (index: number) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== index));
    toast.success('Файл удалён');
  };

  const handleRemoveUploadFile = (index: number) => {
    setUploadFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleUpload = async () => {
    if (selectedFiles.length === 0) {
      toast.error('Выберите файлы для загрузки');
      return;
    }

    setIsUploading(true);

    const uploads: UploadFile[] = selectedFiles.map((file) => ({
      file,
      progress: 0,
      status: 'pending' as const,
    }));
    setUploadFiles(uploads);

    let successCount = 0;
    const total = selectedFiles.length;

    for (let i = 0; i < selectedFiles.length; i++) {
      const file = selectedFiles[i];

      setUploadFiles((prev) =>
        prev.map((uf, index) => (index === i ? { ...uf, status: 'uploading' as const } : uf))
      );

      try {
        const progressInterval = setInterval(() => {
          setUploadFiles((prev) =>
            prev.map((uf, index) =>
              index === i && uf.progress < 90 ? { ...uf, progress: uf.progress + 10 } : uf
            )
          );
        }, 200);

        const response = await api.uploadDocument(file);

        clearInterval(progressInterval);

        setUploadFiles((prev) =>
          prev.map((uf, index) =>
            index === i
              ? {
                  ...uf,
                  progress: 100,
                  status: 'success' as const,
                  id: response.document_id ?? response.id,
                }
              : uf
          )
        );
        successCount += 1;
      } catch (error: any) {
        setUploadFiles((prev) =>
          prev.map((uf, index) =>
            index === i
              ? {
                  ...uf,
                  status: 'error' as const,
                  error: error.response?.data?.message || 'Ошибка загрузки',
                }
              : uf
          )
        );
      }
    }

    setIsUploading(false);
    setSelectedFiles([]);

    if (successCount === total) {
      toast.success('Все файлы успешно загружены');
    } else if (successCount > 0) {
      toast.success(`Загружено ${successCount} из ${total} файлов`);
    } else {
      toast.error('Не удалось загрузить файлы');
    }
  };

  const handleClear = () => {
    setSelectedFiles([]);
    setUploadFiles([]);
    toast.success('Список файлов очищен');
  };

  const handleViewDocuments = () => {
    navigate('/documents');
  };

  return (
    <div className={`upload-page${embedded ? ' upload-page--embedded' : ''}`}>
      <div className="upload-container">
        <div className="upload-header">
          <h1 className="upload-title">Загрузка документов</h1>
          <p className="upload-subtitle">
            Загрузите банковские чеки для проверки и анализа
          </p>
        </div>

        <DropZone onFilesSelected={handleFilesSelected} maxFiles={10} maxSize={10} />

        {selectedFiles.length > 0 && (
          <div className="upload-preview-section">
            <div className="upload-preview-header">
              <h3 className="upload-preview-title">
                Выбранные файлы ({selectedFiles.length})
              </h3>
              <div className="upload-preview-actions">
                <button
                  className="btn btn-secondary"
                  onClick={handleClear}
                  disabled={isUploading}
                >
                  Очистить всё
                </button>
                <button
                  className="btn btn-primary"
                  onClick={handleUpload}
                  disabled={isUploading}
                >
                  {isUploading ? 'Загрузка…' : `Загрузить (${selectedFiles.length})`}
                </button>
              </div>
            </div>

            <div className="upload-preview-grid">
              {selectedFiles.map((file, index) => (
                <FilePreview
                  key={index}
                  file={file}
                  onRemove={!isUploading ? () => handleRemoveFile(index) : undefined}
                />
              ))}
            </div>
          </div>
        )}

        <UploadProgress files={uploadFiles} onRemove={handleRemoveUploadFile} />

        {uploadFiles.length > 0 &&
          uploadFiles.every((uf) => uf.status === 'success' || uf.status === 'error') && (
            <div className="upload-completion">
              <button className="btn btn-primary btn-large" onClick={handleViewDocuments}>
                Перейти к документам
              </button>
            </div>
          )}

        <div className="upload-info-section">
          <h3 className="upload-info-title">Рекомендации</h3>
          <ul className="upload-info-list">
            <li>Только PDF</li>
            <li>Максимальный размер файла: 10 МБ</li>
            <li>Не более 10 файлов за раз</li>
          </ul>
        </div>
      </div>
    </div>
  );
};
