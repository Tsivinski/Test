import React from 'react';
import './TrendIndicator.css';

interface TrendIndicatorProps {
  value: number;
  isPositive?: boolean;
  showPercentage?: boolean;
  label?: string;
}

export const TrendIndicator: React.FC<TrendIndicatorProps> = ({
  value,
  isPositive,
  showPercentage = true,
  label,
}) => {
  const determined = isPositive !== undefined ? isPositive : value >= 0;
  const displayValue = Math.abs(value);

  return (
    <div className={`trend-indicator-container ${determined ? 'trend-up' : 'trend-down'}`}>
      <span className="trend-arrow">{determined ? '↑' : '↓'}</span>
      <span className="trend-value">
        {displayValue.toFixed(1)}
        {showPercentage && '%'}
      </span>
      {label && <span className="trend-label">{label}</span>}
    </div>
  );
};

