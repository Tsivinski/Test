import React from 'react';
import './MetricsCard.css';

interface MetricsCardProps {
  title: string;
  value: string | number;
  icon?: string;
  trend?: {
    value: number;
    isPositive: boolean;
  };
  subtitle?: string;
}

export const MetricsCard: React.FC<MetricsCardProps> = ({
  title,
  value,
  icon,
  trend,
  subtitle,
}) => {
  return (
    <div className="metrics-card">
      <div className="metrics-card-header">
        <span className="metrics-card-title">{title}</span>
        {icon && <span className="metrics-card-icon">{icon}</span>}
      </div>
      <div className="metrics-card-value">{value}</div>
      {trend && (
        <div className="metrics-card-trend">
          <span className={`trend-indicator ${trend.isPositive ? 'trend-positive' : 'trend-negative'}`}>
            {trend.isPositive ? '↑' : '↓'} {Math.abs(trend.value)}%
          </span>
          <span className="trend-label">к прошлому периоду</span>
        </div>
      )}
      {subtitle && <div className="metrics-card-subtitle">{subtitle}</div>}
    </div>
  );
};

