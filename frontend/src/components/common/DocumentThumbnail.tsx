import React, { useEffect, useState } from 'react';
import { api } from '../../services/api';

interface DocumentThumbnailProps {
  documentId: string;
  alt: string;
  className?: string;
}

/**
 * Миниатюра через API (нужен Bearer — обычный img src не подходит).
 */
export const DocumentThumbnail: React.FC<DocumentThumbnailProps> = ({
  documentId,
  alt,
  className,
}) => {
  const [src, setSrc] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;
    setFailed(false);
    setSrc(null);

    (async () => {
      try {
        const blob = await api.getDocumentThumbnailBlob(documentId);
        if (cancelled) {
          return;
        }
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      } catch {
        if (!cancelled) {
          setFailed(true);
        }
      }
    })();

    return () => {
      cancelled = true;
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [documentId]);

  if (failed || !src) {
    return (
      <div className={className} title={failed ? 'Нет превью' : undefined}>
        {failed ? '📄' : '…'}
      </div>
    );
  }

  return <img src={src} alt={alt} className={className} />;
};
