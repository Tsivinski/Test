import React, { useState } from 'react';
import { useAuthStore } from '../store/authStore';
import { UserSettings } from '../components/settings/UserSettings';
import { CompanySettings } from '../components/settings/CompanySettings';
import { SystemSettings } from '../components/settings/SystemSettings';
import { AISettings } from '../components/settings/AISettings';
import './Settings.css';

type SettingsTab = 'user' | 'company' | 'system' | 'ai';

export const Settings: React.FC = () => {
  const { user } = useAuthStore();
  const [activeTab, setActiveTab] = useState<SettingsTab>('user');

  const isAdmin = user?.role === 'admin';

  return (
    <div className="settings-page">
      <div className="settings-header">
        <h1 className="settings-title">Настройки</h1>
        <p className="settings-subtitle">
          Управление аккаунтом, компанией и параметрами системы
        </p>
      </div>

      <div className="settings-tabs">
        <button
          className={`tab-btn ${activeTab === 'user' ? 'tab-btn-active' : ''}`}
          onClick={() => setActiveTab('user')}
        >
          👤 Пользователь
        </button>
        <button
          className={`tab-btn ${activeTab === 'company' ? 'tab-btn-active' : ''}`}
          onClick={() => setActiveTab('company')}
        >
          🏢 Компания
        </button>
        {isAdmin && (
          <>
            <button
              className={`tab-btn ${activeTab === 'system' ? 'tab-btn-active' : ''}`}
              onClick={() => setActiveTab('system')}
            >
              ⚙️ Система
            </button>
            <button
              className={`tab-btn ${activeTab === 'ai' ? 'tab-btn-active' : ''}`}
              onClick={() => setActiveTab('ai')}
            >
              🤖 ИИ
            </button>
          </>
        )}
      </div>

      <div className="settings-content">
        {activeTab === 'user' && <UserSettings />}
        {activeTab === 'company' && <CompanySettings />}
        {activeTab === 'system' && isAdmin && <SystemSettings />}
        {activeTab === 'ai' && isAdmin && <AISettings />}
      </div>
    </div>
  );
};
