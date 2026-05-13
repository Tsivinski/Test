import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import './DocumentViewer.css';

const ZOOM_MIN = 10;
const ZOOM_MAX = 500;
const ZOOM_STEP_BTN = 10;

interface DocumentViewerProps {
  imageUrl: string;
  documentName: string;
}

export const DocumentViewer: React.FC<DocumentViewerProps> = ({ imageUrl, documentName }) => {
  const [zoom, setZoom] = useState(100);
  const [position, setPosition] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [canPan, setCanPan] = useState(false);
  const viewportRef = useRef<HTMLDivElement | null>(null);
  const imageRef = useRef<HTMLImageElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const clampPosition = useCallback((candidate: { x: number; y: number }) => {
    const viewport = viewportRef.current;
    const container = containerRef.current;
    if (!viewport || !container) {
      return candidate;
    }
    const vr = viewport.getBoundingClientRect();
    const cr = container.getBoundingClientRect();
    const excessX = Math.max(0, (cr.width - vr.width) / 2);
    const excessY = Math.max(0, (cr.height - vr.height) / 2);
    return {
      x: Math.min(excessX, Math.max(-excessX, candidate.x)),
      y: Math.min(excessY, Math.max(-excessY, candidate.y)),
    };
  }, []);

  const refreshPanCapability = useCallback(() => {
    const viewport = viewportRef.current;
    const container = containerRef.current;
    if (!viewport || !container) {
      setCanPan(false);
      return;
    }
    const vr = viewport.getBoundingClientRect();
    const cr = container.getBoundingClientRect();
    const overflows = cr.width > vr.width + 2 || cr.height > vr.height + 2;
    setCanPan(overflows || zoom > 100);
  }, [zoom]);

  useLayoutEffect(() => {
    setZoom(100);
    setPosition({ x: 0, y: 0 });
  }, [imageUrl]);

  useLayoutEffect(() => {
    refreshPanCapability();
  }, [zoom, imageUrl, refreshPanCapability]);

  useEffect(() => {
    const vp = viewportRef.current;
    if (!vp || typeof ResizeObserver === 'undefined') {
      return;
    }
    const ro = new ResizeObserver(() => {
      refreshPanCapability();
    });
    ro.observe(vp);
    return () => ro.disconnect();
  }, [refreshPanCapability]);

  useLayoutEffect(() => {
    setPosition((prev) => clampPosition(prev));
  }, [zoom, clampPosition]);

  useEffect(() => {
    const el = viewportRef.current;
    if (!el) {
      return;
    }
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const intensity = e.deltaMode === 1 ? 32 : e.deltaMode === 2 ? 320 : 1;
      const delta = e.deltaY * intensity;
      const factor = delta > 0 ? 0.94 : 1.06;
      setZoom((z) => {
        const nz = z * factor;
        return Math.round(Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, nz)) * 10) / 10;
      });
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  }, []);

  const handleZoomIn = () => {
    setZoom((prev) => Math.min(prev + ZOOM_STEP_BTN, ZOOM_MAX));
  };

  const handleZoomOut = () => {
    setZoom((prev) => Math.max(prev - ZOOM_STEP_BTN, ZOOM_MIN));
  };

  const handleResetZoom = () => {
    setZoom(100);
    setPosition({ x: 0, y: 0 });
  };

  const handleFitToView = useCallback(() => {
    const vp = viewportRef.current;
    const img = imageRef.current;
    if (!vp || !img?.naturalWidth) {
      return;
    }
    const vw = vp.clientWidth * 0.98;
    const vh = vp.clientHeight * 0.98;
    const nw = img.naturalWidth;
    const nh = img.naturalHeight;
    const fitPct = Math.min(vw / nw, vh / nh) * 100;
    const z = Math.round(Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, fitPct)) * 10) / 10;
    setZoom(z);
    setPosition({ x: 0, y: 0 });
  }, []);

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!canPan) {
      return;
    }
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    setIsDragging(true);
    setDragStart({ x: e.clientX - position.x, y: e.clientY - position.y });
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!isDragging) {
      return;
    }
    e.preventDefault();
    setPosition(
      clampPosition({
        x: e.clientX - dragStart.x,
        y: e.clientY - dragStart.y,
      }),
    );
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
    setIsDragging(false);
  };

  const onImageLoad = () => {
    requestAnimationFrame(() => refreshPanCapability());
  };

  return (
    <div className="document-viewer-container">
      <div className="document-viewer-toolbar">
        <div className="document-viewer-info">
          <span className="document-viewer-name">{documentName}</span>
          <span className="document-viewer-zoom">{zoom}%</span>
          <span className="document-viewer-hint">
            Колёсико мыши — масштаб; перетаскивание — если чек не помещается в окно или масштаб больше 100%.
          </span>
        </div>
        <div className="document-viewer-controls">
          <button
            type="button"
            className="viewer-btn"
            onClick={handleZoomOut}
            disabled={zoom <= ZOOM_MIN}
            title="Уменьшить"
          >
            −
          </button>
          <input
            type="range"
            className="document-viewer-zoom-slider"
            min={ZOOM_MIN}
            max={ZOOM_MAX}
            step={1}
            value={Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, zoom))}
            onChange={(ev) => setZoom(Number(ev.target.value))}
            aria-label="Масштаб"
            title="Масштаб"
          />
          <button
            type="button"
            className="viewer-btn"
            onClick={handleZoomIn}
            disabled={zoom >= ZOOM_MAX}
            title="Увеличить"
          >
            +
          </button>
          <button type="button" className="viewer-btn viewer-btn-wide" onClick={handleFitToView} title="Вписать целиком">
            Вписать
          </button>
          <button type="button" className="viewer-btn" onClick={handleResetZoom} title="100% и по центру">
            100%
          </button>
        </div>
      </div>
      <div
        ref={viewportRef}
        className="document-viewer-viewport"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
        style={{ cursor: canPan ? (isDragging ? 'grabbing' : 'grab') : 'default' }}
      >
        <div
          ref={containerRef}
          className={`document-viewer-image-container${isDragging ? ' dragging' : ''}`}
          style={{
            transform: `translate(${position.x}px, ${position.y}px) scale(${zoom / 100})`,
          }}
        >
          <img
            ref={imageRef}
            src={imageUrl}
            alt={documentName}
            className="document-viewer-image"
            draggable={false}
            onLoad={onImageLoad}
          />
        </div>
      </div>
    </div>
  );
};
