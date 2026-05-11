import React, { useState } from 'react';
import { Ban, CheckCircle, Pencil, Trash2 } from 'lucide-react';
import { userRoleRu } from '../../utils/ruLabels';
import './UserTable.css';

export interface AdminUserRow {
  id: number;
  name: string;
  email: string;
  role: 'user' | 'vip' | 'admin';
  company: string;
  company_id: number;
  status: 'active' | 'blocked';
  is_active: boolean;
  created_at: string;
  first_name?: string;
  last_name?: string;
  phone?: string;
  telegram_id?: number | null;
}

interface UserTableProps {
  users: AdminUserRow[];
  onEdit: (user: AdminUserRow) => void;
  onDelete: (userId: number) => void;
  onBlock: (userId: number) => void;
}

export const UserTable: React.FC<UserTableProps> = ({ users, onEdit, onDelete, onBlock }) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [roleFilter, setRoleFilter] = useState<'all' | 'user' | 'vip' | 'admin'>('all');

  const filteredUsers = users.filter((user) => {
    const matchesSearch =
      searchTerm === '' ||
      user.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      user.email.toLowerCase().includes(searchTerm.toLowerCase()) ||
      user.company.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesRole = roleFilter === 'all' || user.role === roleFilter;
    return matchesSearch && matchesRole;
  });

  const getRoleBadgeClass = (role: string) => {
    switch (role) {
      case 'admin':
        return 'role-badge-admin';
      case 'vip':
        return 'role-badge-vip';
      default:
        return 'role-badge-user';
    }
  };

  return (
    <div className="user-table-container">
      <div className="user-table-filters">
        <input
          type="text"
          placeholder="Поиск пользователей…"
          className="search-input"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
        />
        <select
          className="filter-select"
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value as any)}
        >
          <option value="all">Все роли</option>
          <option value="user">Пользователь</option>
          <option value="vip">VIP</option>
          <option value="admin">Администратор</option>
        </select>
      </div>

      <div className="user-table-wrapper">
        <table className="user-table">
          <thead>
            <tr>
              <th>Имя</th>
              <th>Email</th>
              <th>Роль</th>
              <th>Компания</th>
              <th>Статус</th>
              <th>Регистрация</th>
              <th>Действия</th>
            </tr>
          </thead>
          <tbody>
            {filteredUsers.map((user) => (
              <tr key={user.id}>
                <td className="user-name-cell">{user.name}</td>
                <td>{user.email}</td>
                <td>
                  <span className={`role-badge ${getRoleBadgeClass(user.role)}`}>
                    {userRoleRu(user.role)}
                  </span>
                </td>
                <td>{user.company}</td>
                <td>
                  <span
                    className={`status-badge ${
                      user.status === 'active' ? 'status-active' : 'status-blocked'
                    }`}
                  >
                    {user.status === 'active' ? 'Активен' : 'Заблокирован'}
                  </span>
                </td>
                <td>{new Date(user.created_at).toLocaleDateString('ru-RU')}</td>
                <td>
                  <div className="action-buttons">
                    <button
                      type="button"
                      className="action-btn action-btn-edit"
                      onClick={() => onEdit(user)}
                      title="Редактировать"
                      aria-label="Редактировать"
                    >
                      <Pencil size={18} strokeWidth={1.75} />
                    </button>
                    <button
                      type="button"
                      className="action-btn action-btn-block"
                      onClick={() => onBlock(user.id)}
                      title={user.status === 'active' ? 'Заблокировать' : 'Разблокировать'}
                      aria-label={
                        user.status === 'active' ? 'Заблокировать' : 'Разблокировать'
                      }
                    >
                      {user.status === 'active' ? (
                        <Ban size={18} strokeWidth={1.75} />
                      ) : (
                        <CheckCircle size={18} strokeWidth={1.75} />
                      )}
                    </button>
                    <button
                      type="button"
                      className="action-btn action-btn-delete"
                      onClick={() => onDelete(user.id)}
                      title="Удалить"
                      aria-label="Удалить"
                    >
                      <Trash2 size={18} strokeWidth={1.75} />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {filteredUsers.length === 0 && (
          <div className="table-empty">Пользователи не найдены</div>
        )}
      </div>
    </div>
  );
};

