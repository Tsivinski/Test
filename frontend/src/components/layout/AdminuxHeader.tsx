import React from 'react';
import { Dropdown } from 'react-bootstrap';
import { Link, useNavigate } from 'react-router-dom';
import { useAuthStore } from '../../store/authStore';
import { useThemeStore } from '../../store/themeStore';
import './AdminuxHeader.css';

interface AdminuxHeaderProps {
  onToggleSidebar: () => void;
}

export const AdminuxHeader: React.FC<AdminuxHeaderProps> = ({ onToggleSidebar }) => {
  const navigate = useNavigate();
  const { user, logout } = useAuthStore();
  const { theme, toggleTheme } = useThemeStore();
  const email = user?.email || '';

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className="adminux-header">
      <nav className="navbar navbar-expand">
        <button
          className="menu-btn btn btn-link btn-sm"
          type="button"
          onClick={onToggleSidebar}
          aria-label="Открыть меню"
        >
          <i className="material-icons">menu</i>
        </button>

        <div className="collapse navbar-collapse" id="navbarSupportedContent">
          <div className="navbar-nav ml-auto align-items-center">
            <button
              type="button"
              className="theme-toggle-btn btn btn-link nav-link"
              onClick={() => toggleTheme()}
              aria-label={theme === 'dark' ? 'Светлая тема' : 'Тёмная тема'}
              title={theme === 'dark' ? 'Светлая тема' : 'Тёмная тема'}
            >
              <i className="material-icons">{theme === 'dark' ? 'light_mode' : 'dark_mode'}</i>
            </button>

            <div className="header-profile-cluster nav-item d-flex align-items-center">
              <Link
                to="/settings"
                className="profile-email-link d-none d-lg-inline"
                title={email || 'Профиль'}
              >
                {email || 'Профиль'}
              </Link>
              <Dropdown className="nav-item">
                <Dropdown.Toggle
                  variant="link"
                  className="nav-link profile-menu-toggle p-1 border-0"
                  id="profile-dropdown"
                  aria-label="Меню профиля"
                >
                  <div className="profile-avatar">
                    {email.charAt(0).toUpperCase() || 'U'}
                  </div>
                </Dropdown.Toggle>
                <Dropdown.Menu alignRight>
                  <Dropdown.Header>{email || '—'}</Dropdown.Header>
                  <Dropdown.Divider />
                  <Dropdown.Item as={Link} to="/settings">
                    <i className="material-icons">person</i>
                    Профиль
                  </Dropdown.Item>
                  <Dropdown.Item as={Link} to="/settings">
                    <i className="material-icons">settings</i>
                    Настройки
                  </Dropdown.Item>
                  <Dropdown.Divider />
                  <Dropdown.Item onClick={handleLogout}>
                    <i className="material-icons">logout</i>
                    Выйти
                  </Dropdown.Item>
                </Dropdown.Menu>
              </Dropdown>
            </div>
          </div>
        </div>
      </nav>
    </div>
  );
};
