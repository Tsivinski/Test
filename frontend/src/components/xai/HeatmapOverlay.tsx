import React from 'react';
import './HeatmapOverlay.css';

interface HeatmapRegion {
  x: number; // percentage 0-100
  y: number; // percentage 0-100
  width: number; // percentage
  height: number; // percentage
  intensity: number; // 0-1
  label?: string;
}

interface HeatmapOverlayProps {
  imageUrl: string;
  regions: HeatmapRegion[];
  showLabels?: boolean;
}

export const HeatmapOverlay: React.FC<HeatmapOverlayProps> = ({
  imageUrl,
  regions,
  showLabels = true,
}) => {
  const getColorFromIntensity = (intensity: number): string => {
    // Red to yellow gradient based on intensity
    const red = 255;
    const green = Math.round(255 * (1 - intensity));
    const blue = 0;
    return `rgba(${red}, ${green}, ${blue}, ${0.3 + intensity * 0.4})`;
  };

  return (
    <div className="heatmap-overlay-container">
      <img src={imageUrl} alt="Документ" className="heatmap-overlay-image" />
      <svg className="heatmap-overlay-svg" viewBox="0 0 100 100" preserveAspectRatio="none">
        {regions.map((region, index) => (
          <g key={index}>
            <rect
              x={region.x}
              y={region.y}
              width={region.width}
              height={region.height}
              fill={getColorFromIntensity(region.intensity)}
              stroke="rgba(239, 68, 68, 0.8)"
              strokeWidth="0.2"
              className="heatmap-region"
            />
            {showLabels && region.label && (
              <text
                x={region.x + region.width / 2}
                y={region.y + region.height / 2}
                className="heatmap-label"
                textAnchor="middle"
                dominantBaseline="middle"
              >
                {region.label}
              </text>
            )}
          </g>
        ))}
      </svg>
      <div className="heatmap-legend">
        <span className="heatmap-legend-label">Attention Heatmap:</span>
        <div className="heatmap-legend-gradient"></div>
        <div className="heatmap-legend-labels">
          <span>Low</span>
          <span>High</span>
        </div>
      </div>
    </div>
  );
};

