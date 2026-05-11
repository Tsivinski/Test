import React from 'react';
import './UploadProgress.css';

export interface UploadFile {
  file: File;
  progress: number;
  status: 'pending' | 'uploading' | 'success' | 'error';
  error?: string;
  id?: number;
}

interface UploadProgressProps {
  files: UploadFile[];
  onRemove?: (index: number) => void;
}

export const UploadProgress: React.FC<UploadProgressProps> = ({ files, onRemove }) => {
  const getStatusIcon = (status: UploadFile['status']) => {
    switch (status) {
      case 'pending':
        return '⏳';
      case 'uploading':
        return '📤';
      case 'success':
        return '✅';
      case 'error':
        return '❌';
      default:
        return '📄';
    }
  };

  const getStatusClass = (status: UploadFile['status']) => {
    switch (status) {
      case 'success':
        return 'upload-item-success';
      case 'error':
        return 'upload-item-error';
      case 'uploading':
        return 'upload-item-uploading';
      default:
        return '';
    }
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Б';
    const k = 1024;
    const sizes = ['Б', 'КБ', 'МБ', 'ГБ'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
  };

  if (files.length === 0) {
    return null;
  }

  return (
    <div className="upload-progress-container">
      <h3 className="upload-progress-title">
        Загрузка файлов: {files.length}
      </h3>
      <div className="upload-progress-list">
        {files.map((uploadFile, index) => (
          <div key={index} className={`upload-item ${getStatusClass(uploadFile.status)}`}>
            <div className="upload-item-header">
              <div className="upload-item-info">
                <span className="upload-item-icon">{getStatusIcon(uploadFile.status)}</span>
                <div className="upload-item-details">
                  <span className="upload-item-name">{uploadFile.file.name}</span>
                  <span className="upload-item-size">{formatFileSize(uploadFile.file.size)}</span>
                </div>
              </div>
              {onRemove && uploadFile.status !== 'uploading' && (
                <button
                  className="upload-item-remove"
                  onClick={() => onRemove(index)}
                  aria-label="Удалить из списка"
                >
                  ×
                </button>
              )}
            </div>
            
            {uploadFile.status === 'uploading' && (
              <div className="upload-progress-bar-container">
                <div
                  className="upload-progress-bar"
                  style={{ width: `${uploadFile.progress}%` }}
                />
              </div>
            )}
            
            {uploadFile.status === 'error' && uploadFile.error && (
              <div className="upload-item-error-message">{uploadFile.error}</div>
            )}
            
            {uploadFile.status === 'success' && uploadFile.id && (
              <div className="upload-item-success-message">
                ID документа: {uploadFile.id}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

