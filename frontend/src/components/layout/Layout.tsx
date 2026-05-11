/**
 * Main layout component with sidebar and header.
 */
import React from 'react';
import { Outlet, Link, useNavigate } from 'react-router-dom';
import { useAuthStore } from '../../store/authStore';
import { useThemeStore } from '../../store/themeStore';
import './Layout.css';

export const Layout: React.FC = () => {
  const { user, logout } = useAuthStore();
  const { theme, toggleTheme } = useThemeStore();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="sidebar-header">
          <h2>PDF Check</h2>
        </div>
        <nav className="sidebar-nav">
          <Link to="/" className="nav-item">
            <span>📊</span> Панель
          </Link>
          <Link to="/documents" className="nav-item">
            <span>📄</span> Документы
          </Link>
          <Link to="/documents?view=upload" className="nav-item">
            <span>⬆️</span> Загрузить
          </Link>
          <Link to="/statistics" className="nav-item">
            <span>📈</span> Аналитика
          </Link>
          <Link to="/settings" className="nav-item">
            <span>⚙️</span> Настройки
          </Link>
          {user?.role === 'admin' && (
            <>
              <hr className="nav-divider" />
              <div className="nav-section-title">Администрирование</div>
              <Link to="/admin/users" className="nav-item">
                <span>👥</span> Пользователи
              </Link>
              <Link to="/admin/companies" className="nav-item">
                <span>🏢</span> Компании
              </Link>
              <Link to="/admin/monitoring" className="nav-item">
                <span>📡</span> Мониторинг
              </Link>
            </>
          )}
        </nav>
      </aside>

      <div className="main-content">
        <header className="header">
          <div className="header-left">
            <h1>PDF Check</h1>
          </div>
          <div className="header-right">
            <button onClick={toggleTheme} className="btn-icon">
              {theme === 'light' ? '🌙' : '☀️'}
            </button>
            <div className="user-menu">
              <span className="user-name">{user?.first_name || user?.email}</span>
              <span className="user-role badge badge-info">{user?.role}</span>
              <button onClick={handleLogout} className="btn-secondary btn-sm">
                Выйти
              </button>
            </div>
          </div>
        </header>

        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

