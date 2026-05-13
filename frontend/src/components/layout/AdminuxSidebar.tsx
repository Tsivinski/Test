import React, { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { useAuthStore } from '../../store/authStore';
import './AdminuxSidebar.css';

interface SidebarProps {
  isOpen: boolean;
}

export const AdminuxSidebar: React.FC<SidebarProps> = ({ isOpen }) => {
  const { user } = useAuthStore();
  const isAdmin = user?.role === 'admin';
  const [activeMenu, setActiveMenu] = useState<string>('');

  const toggleMenu = (menuId: string) => {
    setActiveMenu(activeMenu === menuId ? '' : menuId);
  };

  return (
    <div className={`adminux-sidebar ${isOpen ? 'open' : 'closed'}`}>
      {/* Logo */}
      <div className="logo">
        <div className="logo-icon">
          <i className="material-icons">check_circle</i>
        </div>
        <div className="logo-text">
          <h5 className="fs22 mb-0">
            PDF Check
          </h5>
          <p className="text-uppercase fs11">Проверка банковских чеков</p>
        </div>
      </div>

      {/* Main Navigation */}
      <h6 className="subtitle fs11">Основное меню</h6>
      <ul className="nav flex-column">
        <li className="nav-item">
          <NavLink className="nav-link" to="/dashboard">
            <i className="material-icons icon">dashboard</i>
            <span>Панель</span>
          </NavLink>
        </li>
        
        <li className="nav-item">
          <NavLink className="nav-link" to="/documents">
            <i className="material-icons icon">description</i>
            <span>Документы</span>
          </NavLink>
        </li>

        <li className="nav-item">
          <NavLink className="nav-link" to="/analytics">
            <i className="material-icons icon">bar_chart</i>
            <span>Аналитика</span>
          </NavLink>
        </li>
      </ul>

      {/* Administration */}
      {isAdmin && (
        <>
      <h6 className="subtitle fs11">Администрирование</h6>
      <ul className="nav flex-column">
        <li className={`nav-item dropdown ${activeMenu === 'admin' ? 'show' : ''}`}>
          <div
            className={`nav-link sidebar-submenu-toggle${activeMenu === 'admin' ? ' sidebar-dd-expanded' : ''}`}
            role="button"
            tabIndex={0}
            onClick={(e) => {
              toggleMenu('admin');
              if (e.detail > 0) {
                (e.currentTarget as HTMLElement).blur();
              }
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                toggleMenu('admin');
              }
            }}
          >
            <i className="material-icons icon">admin_panel_settings</i>
            <span>Админ</span>
            <i className="material-icons arrow">expand_more</i>
          </div>
          <div className={`nav flex-column ${activeMenu === 'admin' ? 'd-block' : ''}`}>
            <div className="nav-item">
              <NavLink className="nav-link" to="/admin/users">
                <span>Пользователи</span>
              </NavLink>
            </div>
            <div className="nav-item">
              <NavLink className="nav-link" to="/admin/companies">
                <span>Компании</span>
              </NavLink>
            </div>
            <div className="nav-item">
              <NavLink className="nav-link" to="/admin/models">
                <span>ML-модели</span>
              </NavLink>
            </div>
            <div className="nav-item">
              <NavLink className="nav-link" to="/admin/monitoring">
                <span>Мониторинг</span>
              </NavLink>
            </div>
            <div className="nav-item">
              <NavLink className="nav-link" to="/admin/pdf-metadata">
                <span>PDF-метаданные</span>
              </NavLink>
            </div>
            <div className="nav-item">
              <NavLink className="nav-link" to="/admin/reference-receipts">
                <span>Эталонные квитанции</span>
              </NavLink>
            </div>
          </div>
        </li>
      </ul>
        </>
      )}

      {/* Settings */}
      <ul className="nav flex-column mt-auto">
        <li className={`nav-item dropdown ${activeMenu === 'settings' ? 'show' : ''}`}>
          <div
            className={`nav-link sidebar-submenu-toggle${activeMenu === 'settings' ? ' sidebar-dd-expanded' : ''}`}
            role="button"
            tabIndex={0}
            onClick={(e) => {
              toggleMenu('settings');
              if (e.detail > 0) {
                (e.currentTarget as HTMLElement).blur();
              }
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                toggleMenu('settings');
              }
            }}
          >
            <i className="material-icons icon">settings_applications</i>
            <span>Настройки</span>
            <i className="material-icons arrow">expand_more</i>
          </div>
          <div className={`nav flex-column ${activeMenu === 'settings' ? 'd-block' : ''}`}>
            <div className="nav-item">
              <NavLink className="nav-link" to="/settings">
                <span>Настройки пользователя</span>
              </NavLink>
            </div>
          </div>
        </li>
      </ul>
    </div>
  );
};
