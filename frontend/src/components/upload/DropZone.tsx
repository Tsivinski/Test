import React, { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import './DropZone.css';

interface DropZoneProps {
  onFilesSelected: (files: File[]) => void;
  maxFiles?: number;
  maxSize?: number; // in MB
}

export const DropZone: React.FC<DropZoneProps> = ({
  onFilesSelected,
  maxFiles = 10,
  maxSize = 10,
}) => {
  const [error, setError] = useState<string | null>(null);

  const onDrop = useCallback(
    (acceptedFiles: File[], rejectedFiles: any[]) => {
      setError(null);

      if (rejectedFiles.length > 0) {
        const rejection = rejectedFiles[0];
        if (rejection.errors[0]?.code === 'file-too-large') {
          setError(`Размер файла не более ${maxSize} МБ`);
        } else if (rejection.errors[0]?.code === 'file-invalid-type') {
          setError('Допустимы только файлы PDF');
        } else if (rejection.errors[0]?.code === 'too-many-files') {
          setError(`Не более ${maxFiles} файлов`);
        } else {
          setError('Файл не прошёл проверку');
        }
        return;
      }

      if (acceptedFiles.length > maxFiles) {
        setError(`Не более ${maxFiles} файлов`);
        return;
      }

      onFilesSelected(acceptedFiles);
    },
    [onFilesSelected, maxFiles, maxSize]
  );

  const { getRootProps, getInputProps, isDragActive, isDragReject } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
    },
    maxSize: maxSize * 1024 * 1024,
    maxFiles,
    multiple: true,
  });

  return (
    <div className="dropzone-wrapper">
      <div
        {...getRootProps()}
        className={`dropzone ${isDragActive ? 'dropzone-active' : ''} ${
          isDragReject ? 'dropzone-reject' : ''
        }`}
      >
        <input {...getInputProps()} />
        <div className="dropzone-content">
          {isDragActive ? (
            <div className="dropzone-message">
              <span className="dropzone-icon">📂</span>
              <p>Отпустите файлы здесь…</p>
            </div>
          ) : (
            <div className="dropzone-message">
              <span className="dropzone-icon">📄</span>
              <p className="dropzone-text-primary">
                Перетащите файлы сюда или нажмите для выбора
              </p>
              <p className="dropzone-text-secondary">
                Только PDF — до {maxSize} МБ, не более {maxFiles} файлов
              </p>
            </div>
          )}
        </div>
      </div>
      {error && <div className="dropzone-error">{error}</div>}
    </div>
  );
};

