import React from 'react';
import './HeatmapOverlay.css';

interface HeatmapOverlayProps {
  /** Превью документа (тот же кадр, что под overlay). */
  imageUrl: string;
  /** data:image/png;base64,... — RGBA-маска внимания (без «запечённого» текста чека). */
  overlaySrc: string;
  /** Размеры PNG overlay из explainability (для выравнивания с превью по aspect-ratio). */
  overlayIntrinsicWidth?: number | null;
  overlayIntrinsicHeight?: number | null;
}

export const HeatmapOverlay: React.FC<HeatmapOverlayProps> = ({
  imageUrl,
  overlaySrc,
  overlayIntrinsicWidth,
  overlayIntrinsicHeight,
}) => {
  const useAlignedStack =
    overlayIntrinsicWidth != null &&
    overlayIntrinsicHeight != null &&
    overlayIntrinsicWidth > 0 &&
    overlayIntrinsicHeight > 0;

  return (
    <div className="heatmap-overlay-container">
      <div
        className={`heatmap-overlay-stack${useAlignedStack ? ' heatmap-overlay-stack--aligned' : ''}`}
        style={
          useAlignedStack
            ? { aspectRatio: `${overlayIntrinsicWidth} / ${overlayIntrinsicHeight}` }
            : undefined
        }
      >
        <img src={imageUrl} alt="Документ" className="heatmap-overlay-image" />
        <img
          src={overlaySrc}
          alt=""
          className="heatmap-overlay-heat"
          aria-hidden
        />
      </div>
      <div className="heatmap-legend" role="img" aria-label="Шкала относительной салентности">
        <div className="heatmap-legend-column">
          <span className="heatmap-legend-title">Сила сигнала (в этом чеке)</span>
          <div className="heatmap-legend-row">
            <div className="heatmap-legend-gradient-v" />
            <div className="heatmap-legend-v-labels">
              <span>Выше относительно остальных зон</span>
              <span>Ниже</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
