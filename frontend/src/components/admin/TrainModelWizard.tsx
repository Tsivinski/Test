import React, { useMemo, useState } from 'react';

import './TrainModelWizard.css';

type WizardStep = 1 | 2 | 3;

interface TrainModelWizardProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: (payload: { modelType: string; name: string; version: string }) => Promise<void>;
}

const MODEL_TYPES = [
  { value: 'baseline', label: 'Baseline (правила + эвристики)' },
  { value: 'pytorch', label: 'PyTorch (нейросеть)' },
  { value: 'ensemble', label: 'Ensemble (комбинированная)' },
];

export const TrainModelWizard: React.FC<TrainModelWizardProps> = ({ isOpen, onClose, onConfirm }) => {
  const [step, setStep] = useState<WizardStep>(1);
  const [modelType, setModelType] = useState<string>('baseline');
  const [name, setName] = useState<string>('New Model');
  const [version, setVersion] = useState<string>('1.0.0');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const canContinue = useMemo(() => {
    if (step === 2) {
      return Boolean(name.trim()) && Boolean(version.trim());
    }
    return true;
  }, [name, step, version]);

  if (!isOpen) {
    return null;
  }

  const closeAndReset = () => {
    setStep(1);
    setModelType('baseline');
    setName('New Model');
    setVersion('1.0.0');
    onClose();
  };

  const submit = async () => {
    try {
      setIsSubmitting(true);
      await onConfirm({ modelType, name: name.trim(), version: version.trim() });
      closeAndReset();
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="wizard-backdrop" role="dialog" aria-modal="true" aria-label="Мастер обучения модели">
      <div className="wizard-modal">
        <div className="wizard-header">
          <h3 className="wizard-title">Обучение новой модели</h3>
          <button type="button" className="btn btn-secondary btn-sm" onClick={closeAndReset}>
            Закрыть
          </button>
        </div>

        {step === 1 && (
          <div className="wizard-body">
            <p className="wizard-subtitle">Шаг 1/3. Выберите тип модели.</p>
            <select
              className="form-input"
              value={modelType}
              onChange={(e) => setModelType(e.target.value)}
            >
              {MODEL_TYPES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>
        )}

        {step === 2 && (
          <div className="wizard-body">
            <p className="wizard-subtitle">Шаг 2/3. Укажите название и версию.</p>
            <input
              className="form-input"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Название модели"
            />
            <input
              className="form-input"
              type="text"
              value={version}
              onChange={(e) => setVersion(e.target.value)}
              placeholder="Версия, например 1.0.0"
            />
          </div>
        )}

        {step === 3 && (
          <div className="wizard-body">
            <p className="wizard-subtitle">Шаг 3/3. Подтвердите запуск обучения.</p>
            <div className="wizard-confirmation">
              <div><strong>Тип:</strong> {modelType}</div>
              <div><strong>Название:</strong> {name}</div>
              <div><strong>Версия:</strong> {version}</div>
            </div>
          </div>
        )}

        <div className="wizard-actions">
          {step > 1 ? (
            <button type="button" className="btn btn-secondary" onClick={() => setStep((step - 1) as WizardStep)}>
              Назад
            </button>
          ) : (
            <span />
          )}

          {step < 3 ? (
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setStep((step + 1) as WizardStep)}
              disabled={!canContinue}
            >
              Далее
            </button>
          ) : (
            <button type="button" className="btn btn-primary" onClick={submit} disabled={isSubmitting}>
              {isSubmitting ? 'Запуск...' : 'Запустить обучение'}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
