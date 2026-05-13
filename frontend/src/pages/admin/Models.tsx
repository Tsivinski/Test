import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { AdminModelListItem, api } from '../../services/api';
import { ModelCard } from '../../components/admin/ModelCard';
import { TrainModelWizard } from '../../components/admin/TrainModelWizard';
import './AdminPages.css';

type UiModelStatus = 'active' | 'inactive' | 'training' | 'testing' | 'deprecated' | 'archived';

interface UiModel {
  id: number;
  name: string;
  version: string;
  type: string;
  status: UiModelStatus;
  accuracy: number;
  latency: number;
  inferencesCount: number;
  lastUpdated: string;
  isPlaceholder: boolean;
}

function toUiModel(raw: AdminModelListItem): UiModel {
  const status = String(raw?.status || '').toLowerCase();
  const isActive = Boolean(raw?.is_active);
  const uiStatus: UiModelStatus = isActive
    ? 'active'
    : status === 'training' || status === 'testing' || status === 'deprecated' || status === 'archived'
      ? (status as UiModelStatus)
      : 'inactive';
  return {
    id: Number(raw?.id),
    name: String(raw?.name || 'Model'),
    version: String(raw?.version || ''),
    type: String(raw?.model_type || 'unknown'),
    status: uiStatus,
    accuracy: Number(raw?.accuracy || 0) * 100,
    latency: Number(raw?.inference_time_ms || 0),
    inferencesCount: Number(raw?.total_predictions || 0),
    lastUpdated: String(raw?.activated_at || raw?.created_at || new Date().toISOString()),
    isPlaceholder: Boolean(raw?.is_placeholder),
  };
}

export const AdminModels: React.FC = () => {
  const [models, setModels] = useState<UiModel[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isTrainWizardOpen, setIsTrainWizardOpen] = useState(false);

  const loadModels = useCallback(async () => {
    try {
      setIsLoading(true);
      const payload = await api.getAdminModels();
      const items = Array.isArray(payload?.models) ? payload.models.map(toUiModel) : [];
      setModels(items);
    } catch {
      toast.error('Не удалось загрузить модели');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadModels();
  }, [loadModels]);

  const handleActivate = async (id: number) => {
    const model = models.find((item) => item.id === id);
    if (model?.isPlaceholder) {
      toast('Нельзя активировать системную заглушку');
      return;
    }
    try {
      await api.activateAdminModel(id);
      await loadModels();
      toast.success('Модель активирована');
    } catch {
      toast.error('Не удалось активировать модель');
    }
  };

  const handleDeactivate = async (id: number) => {
    const model = models.find((item) => item.id === id);
    if (model?.isPlaceholder) {
      toast('Системная заглушка не отключается');
      return;
    }
    try {
      await api.deactivateAdminModel(id);
      await loadModels();
      toast.success('Модель отключена');
    } catch {
      toast.error('Не удалось отключить модель');
    }
  };

  const handleViewDetails = (id: number) => {
    const model = models.find((item) => item.id === id);
    if (model?.isPlaceholder) {
      toast('Для базовой заглушки нет детальной карточки');
      return;
    }
    toast.success(`Детали модели: ${id}`);
  };

  const handleTrainNewModel = () => {
    setIsTrainWizardOpen(true);
  };

  const handleConfirmTrainWizard = async (payload: {
    modelType: string;
    name: string;
    version: string;
  }) => {
    toast.success(`Запуск обучения: ${payload.name} (${payload.modelType}, v${payload.version})`);
  };

  const activeModel = models.find((m) => m.status === 'active');
  const bestAccuracy = models.length ? Math.max(...models.map((m) => m.accuracy)) : 0;
  const totalInferences = models.reduce((sum, m) => sum + m.inferencesCount, 0);

  if (isLoading) {
    return (
      <div className="admin-page">
        <div className="admin-page-header">
          <div>
            <h1 className="admin-page-title">ML-модели</h1>
            <p className="admin-page-subtitle">Загрузка данных...</p>
          </div>
        </div>
      </div>
    );
  }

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
            {bestAccuracy.toFixed(1)}%
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Всего инференсов</span>
          <span className="stat-value">
            {totalInferences.toLocaleString('ru-RU')}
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

      <TrainModelWizard
        isOpen={isTrainWizardOpen}
        onClose={() => setIsTrainWizardOpen(false)}
        onConfirm={handleConfirmTrainWizard}
      />
    </div>
  );
};

