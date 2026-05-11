import React from 'react';
import {
  AlertTriangle,
  BarChart3,
  Brain,
  Cpu,
  HardDrive,
  Link2,
} from 'lucide-react';
import './MetricsPanel.css';

interface SystemMetrics {
  cpu: number; // percentage
  memory: number; // percentage
  disk: number; // percentage
  activeConnections: number;
  requestsPerMinute: number;
  errorRate: number;
}

interface MetricsPanelProps {
  metrics: SystemMetrics;
}

export const MetricsPanel: React.FC<MetricsPanelProps> = ({ metrics }) => {
  const getHealthStatus = (value: number, thresholds: { warning: number; critical: number }) => {
    if (value >= thresholds.critical) return 'critical';
    if (value >= thresholds.warning) return 'warning';
    return 'healthy';
  };

  const cpuStatus = getHealthStatus(metrics.cpu, { warning: 70, critical: 90 });
  const memoryStatus = getHealthStatus(metrics.memory, { warning: 75, critical: 90 });
  const diskStatus = getHealthStatus(metrics.disk, { warning: 80, critical: 95 });

  return (
    <div className="metrics-panel-container">
      <div className="metrics-grid">
        <div className={`metric-box metric-${cpuStatus}`}>
          <div className="metric-header">
            <span className="metric-icon" aria-hidden>
              <Cpu size={22} strokeWidth={1.75} />
            </span>
            <span className="metric-title">Загрузка CPU</span>
          </div>
          <div className="metric-value-large">{metrics.cpu.toFixed(1)}%</div>
          <div className="metric-progress-bar">
            <div
              className="metric-progress-fill"
              style={{ width: `${metrics.cpu}%` }}
            />
          </div>
        </div>

        <div className={`metric-box metric-${memoryStatus}`}>
          <div className="metric-header">
            <span className="metric-icon" aria-hidden>
              <Brain size={22} strokeWidth={1.75} />
            </span>
            <span className="metric-title">Память</span>
          </div>
          <div className="metric-value-large">{metrics.memory.toFixed(1)}%</div>
          <div className="metric-progress-bar">
            <div
              className="metric-progress-fill"
              style={{ width: `${metrics.memory}%` }}
            />
          </div>
        </div>

        <div className={`metric-box metric-${diskStatus}`}>
          <div className="metric-header">
            <span className="metric-icon" aria-hidden>
              <HardDrive size={22} strokeWidth={1.75} />
            </span>
            <span className="metric-title">Диск</span>
          </div>
          <div className="metric-value-large">{metrics.disk.toFixed(1)}%</div>
          <div className="metric-progress-bar">
            <div
              className="metric-progress-fill"
              style={{ width: `${metrics.disk}%` }}
            />
          </div>
        </div>

        <div className="metric-box">
          <div className="metric-header">
            <span className="metric-icon" aria-hidden>
              <Link2 size={22} strokeWidth={1.75} />
            </span>
            <span className="metric-title">Активные соединения</span>
          </div>
          <div className="metric-value-large">{metrics.activeConnections}</div>
        </div>

        <div className="metric-box">
          <div className="metric-header">
            <span className="metric-icon" aria-hidden>
              <BarChart3 size={22} strokeWidth={1.75} />
            </span>
            <span className="metric-title">Запросов/мин</span>
          </div>
          <div className="metric-value-large">{metrics.requestsPerMinute}</div>
        </div>

        <div className={`metric-box ${metrics.errorRate > 5 ? 'metric-warning' : ''}`}>
          <div className="metric-header">
            <span className="metric-icon" aria-hidden>
              <AlertTriangle size={22} strokeWidth={1.75} />
            </span>
            <span className="metric-title">Доля ошибок</span>
          </div>
          <div className="metric-value-large">{metrics.errorRate.toFixed(2)}%</div>
        </div>
      </div>
    </div>
  );
};

