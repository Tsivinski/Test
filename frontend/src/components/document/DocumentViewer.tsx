import React, { useState } from 'react';
import './DocumentViewer.css';

interface DocumentViewerProps {
  imageUrl: string;
  documentName: string;
}

export const DocumentViewer: React.FC<DocumentViewerProps> = ({ imageUrl, documentName }) => {
  const [zoom, setZoom] = useState(100);
  const [position, setPosition] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });

  const handleZoomIn = () => {
    setZoom((prev) => Math.min(prev + 25, 200));
  };

  const handleZoomOut = () => {
    setZoom((prev) => Math.max(prev - 25, 50));
  };

  const handleResetZoom = () => {
    setZoom(100);
    setPosition({ x: 0, y: 0 });
  };

  const handleMouseDown = (e: React.MouseEvent) => {
    if (zoom > 100) {
      setIsDragging(true);
      setDragStart({ x: e.clientX - position.x, y: e.clientY - position.y });
    }
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (isDragging) {
      setPosition({
        x: e.clientX - dragStart.x,
        y: e.clientY - dragStart.y,
      });
    }
  };

  const handleMouseUp = () => {
    setIsDragging(false);
  };

  return (
    <div className="document-viewer-container">
      <div className="document-viewer-toolbar">
        <div className="document-viewer-info">
          <span className="document-viewer-name">{documentName}</span>
          <span className="document-viewer-zoom">{zoom}%</span>
        </div>
        <div className="document-viewer-controls">
          <button
            className="viewer-btn"
            onClick={handleZoomOut}
            disabled={zoom <= 50}
            title="Уменьшить"
          >
            🔍-
          </button>
          <button
            className="viewer-btn"
            onClick={handleResetZoom}
            title="Сбросить масштаб"
          >
            ↺
          </button>
          <button
            className="viewer-btn"
            onClick={handleZoomIn}
            disabled={zoom >= 200}
            title="Увеличить"
          >
            🔍+
          </button>
        </div>
      </div>
      <div
        className="document-viewer-viewport"
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        style={{ cursor: zoom > 100 ? (isDragging ? 'grabbing' : 'grab') : 'default' }}
      >
        <div
          className="document-viewer-image-container"
          style={{
            transform: `scale(${zoom / 100}) translate(${position.x}px, ${position.y}px)`,
          }}
        >
          <img
            src={imageUrl}
            alt={documentName}
            className="document-viewer-image"
            draggable={false}
          />
        </div>
      </div>
    </div>
  );
};

