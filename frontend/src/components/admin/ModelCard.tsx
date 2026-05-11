import React from 'react';
import './ModelCard.css';

interface ModelInfo {
  id: number;
  name: string;
  version: string;
  type: string;
  status: 'active' | 'inactive' | 'training';
  accuracy: number;
  latency: number; // ms
  inferencesCount: number;
  lastUpdated: string;
}

interface ModelCardProps {
  model: ModelInfo;
  onActivate: (id: number) => void;
  onDeactivate: (id: number) => void;
  onViewDetails: (id: number) => void;
}

export const ModelCard: React.FC<ModelCardProps> = ({
  model,
  onActivate,
  onDeactivate,
  onViewDetails,
}) => {
  const getStatusBadgeClass = () => {
    switch (model.status) {
      case 'active':
        return 'model-status-active';
      case 'training':
        return 'model-status-training';
      default:
        return 'model-status-inactive';
    }
  };

  return (
    <div className={`model-card ${model.status === 'active' ? 'model-card-active' : ''}`}>
      <div className="model-card-header">
        <div className="model-card-title-section">
          <h4 className="model-card-title">{model.name}</h4>
          <span className="model-card-version">v{model.version}</span>
        </div>
        <span className={`model-status-badge ${getStatusBadgeClass()}`}>
          {model.status === 'active'
            ? 'Активна'
            : model.status === 'training'
              ? 'Обучение'
              : 'Неактивна'}
        </span>
      </div>

      <div className="model-card-type">
        <span className="model-card-label">Type:</span>
        <span className="model-card-value">{model.type}</span>
      </div>

      <div className="model-card-metrics">
        <div className="model-metric">
          <span className="metric-label">Точность</span>
          <span className="metric-value metric-success">{model.accuracy.toFixed(1)}%</span>
        </div>
        <div className="model-metric">
          <span className="metric-label">Задержка</span>
          <span className="metric-value">{model.latency} мс</span>
        </div>
        <div className="model-metric">
          <span className="metric-label">Инференсы</span>
          <span className="metric-value">{model.inferencesCount.toLocaleString('ru-RU')}</span>
        </div>
      </div>

      <div className="model-card-footer">
        <span className="model-card-updated">
          Обновлено: {new Date(model.lastUpdated).toLocaleDateString('ru-RU')}
        </span>
        <div className="model-card-actions">
          {model.status === 'inactive' ? (
            <button
              className="btn btn-sm btn-primary"
              onClick={() => onActivate(model.id)}
            >
              Включить
            </button>
          ) : (
            <button
              className="btn btn-sm btn-secondary"
              onClick={() => onDeactivate(model.id)}
            >
              Отключить
            </button>
          )}
          <button
            className="btn btn-sm btn-secondary"
            onClick={() => onViewDetails(model.id)}
          >
            Детали
          </button>
        </div>
      </div>
    </div>
  );
};

