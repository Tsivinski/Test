import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { ModelCard } from '../../components/admin/ModelCard';
import './AdminPages.css';

export const AdminModels: React.FC = () => {
  const [models, setModels] = useState([
    {
      id: 1,
      name: 'Ensemble Model v1',
      version: '1.2.0',
      type: 'Ensemble',
      status: 'active' as const,
      accuracy: 94.2,
      latency: 42,
      inferencesCount: 12543,
      lastUpdated: '2024-03-15',
    },
    {
      id: 2,
      name: 'Vision Model v2',
      version: '2.1.0',
      type: 'Vision',
      status: 'inactive' as const,
      accuracy: 91.8,
      latency: 38,
      inferencesCount: 8932,
      lastUpdated: '2024-02-20',
    },
    {
      id: 3,
      name: 'Multitask Model v3',
      version: '3.0.1',
      type: 'Multitask',
      status: 'training' as const,
      accuracy: 92.5,
      latency: 45,
      inferencesCount: 0,
      lastUpdated: '2024-03-25',
    },
  ]);

  const handleActivate = (id: number) => {
    setModels(
      models.map((m) =>
        m.id === id
          ? { ...m, status: 'active' as const }
          : { ...m, status: m.status === 'active' ? ('inactive' as const) : m.status }
      )
    );
    toast.success('Модель активирована');
  };

  const handleDeactivate = (id: number) => {
    setModels(models.map((m) => (m.id === id ? { ...m, status: 'inactive' as const } : m)));
    toast.success('Модель отключена');
  };

  const handleViewDetails = (id: number) => {
    toast.success(`Детали модели: ${id}`);
  };

  const handleTrainNewModel = () => {
    toast.success('Обучение новой модели скоро будет доступно');
  };

  const activeModel = models.find((m) => m.status === 'active');

  return (
    <div className="admin-page">
      <div className="admin-page-header">
        <div>
          <h1 className="admin-page-title">ML-модели</h1>
          <p className="admin-page-subtitle">Управление и мониторинг моделей</p>
        </div>
        <button className="btn btn-primary" onClick={handleTrainNewModel}>
          🤖 Обучить модель
        </button>
      </div>

      <div className="admin-page-stats">
        <div className="stat-card">
          <span className="stat-label">Всего моделей</span>
          <span className="stat-value">{models.length}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Активная модель</span>
          <span className="stat-value">{activeModel?.name || '—'}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Лучшая точность</span>
          <span className="stat-value stat-success">
            {Math.max(...models.map((m) => m.accuracy)).toFixed(1)}%
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Всего инференсов</span>
          <span className="stat-value">
            {models.reduce((sum, m) => sum + m.inferencesCount, 0).toLocaleString('ru-RU')}
          </span>
        </div>
      </div>

      <div className="admin-page-content">
        <div className="models-grid">
          {models.map((model) => (
            <ModelCard
              key={model.id}
              model={model}
              onActivate={handleActivate}
              onDeactivate={handleDeactivate}
              onViewDetails={handleViewDetails}
            />
          ))}
        </div>
      </div>
    </div>
  );
};

