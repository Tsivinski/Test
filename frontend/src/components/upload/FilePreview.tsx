import React, { useEffect, useState } from 'react';
import './FilePreview.css';

interface FilePreviewProps {
  file: File;
  onRemove?: () => void;
}

export const FilePreview: React.FC<FilePreviewProps> = ({ file, onRemove }) => {
  const [preview, setPreview] = useState<string | null>(null);
  const [fileType, setFileType] = useState<'pdf' | 'image' | 'unknown'>('unknown');

  useEffect(() => {
    let cancelled = false;
    setPreview(null);

    if (file.type.startsWith('image/')) {
      setFileType('image');
      const reader = new FileReader();
      reader.onloadend = () => {
        if (!cancelled) setPreview(reader.result as string);
      };
      reader.readAsDataURL(file);
      return () => {
        cancelled = true;
        reader.abort();
      };
    }

    if (file.type === 'application/pdf') {
      setFileType('pdf');
    } else {
      setFileType('unknown');
    }
    return () => {
      cancelled = true;
    };
  }, [file]);

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Б';
    const k = 1024;
    const sizes = ['Б', 'КБ', 'МБ', 'ГБ'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + ' ' + sizes[i];
  };

  return (
    <div className="file-preview">
      <div className="file-preview-content">
        {fileType === 'image' && preview ? (
          <img src={preview} alt={file.name} className="file-preview-image" />
        ) : fileType === 'pdf' ? (
          <div className="file-preview-pdf">
            <span className="file-preview-pdf-icon">📄</span>
            <span className="file-preview-pdf-text">PDF</span>
          </div>
        ) : (
          <div className="file-preview-unknown">
            <span className="file-preview-unknown-icon">📎</span>
          </div>
        )}
        {onRemove && (
          <button
            className="file-preview-remove"
            onClick={onRemove}
            aria-label="Удалить файл"
          >
            ×
          </button>
        )}
      </div>
      <div className="file-preview-info">
        <span className="file-preview-name" title={file.name}>
          {file.name}
        </span>
        <span className="file-preview-size">{formatFileSize(file.size)}</span>
      </div>
    </div>
  );
};

