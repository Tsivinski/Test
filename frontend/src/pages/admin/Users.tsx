import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { AxiosError } from 'axios';
import { UserTable, AdminUserRow } from '../../components/admin/UserTable';
import { AdminUserModal, CompanyOption } from '../../components/admin/AdminUserModal';
import { api } from '../../services/api';
import './AdminPages.css';

export const AdminUsers: React.FC = () => {
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [companies, setCompanies] = useState<CompanyOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [modalMode, setModalMode] = useState<'create' | 'edit'>('create');
  const [editingUser, setEditingUser] = useState<AdminUserRow | null>(null);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    try {
      const [usersRes, companiesRes] = await Promise.all([
        api.getUsers({ page: 1, page_size: 100 }),
        api.getCompanies({ page: 1, page_size: 500 }),
      ]);
      const items = usersRes.items || [];
      const cmap: Record<number, string> = {};
      const coList: CompanyOption[] = (companiesRes.items || []).map((c: any) => ({
        id: c.id,
        name: c.name,
      }));
      for (const c of companiesRes.items || []) {
        cmap[c.id] = c.name;
      }
      setCompanies(coList);
      const mapped: AdminUserRow[] = items.map((u: any) => {
        const name =
          [u.first_name, u.last_name].filter(Boolean).join(' ') || u.email || '—';
        return {
          id: u.id,
          name,
          email: u.email || '—',
          role: u.role as AdminUserRow['role'],
          company: cmap[u.company_id] || `Компания #${u.company_id}`,
          company_id: u.company_id,
          is_active: !!u.is_active,
          status: u.is_active ? 'active' : 'blocked',
          created_at: u.created_at,
          first_name: u.first_name,
          last_name: u.last_name,
          phone: u.phone,
          telegram_id: u.telegram_id ?? null,
        };
      });
      setUsers(mapped);
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось загрузить пользователей',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const handleEdit = (user: AdminUserRow) => {
    setEditingUser(user);
    setModalMode('edit');
    setModalOpen(true);
  };

  const handleCreateUser = () => {
    setEditingUser(null);
    setModalMode('create');
    setModalOpen(true);
  };

  const handleDelete = async (userId: number) => {
    if (!window.confirm('Удалить этого пользователя?')) {
      return;
    }
    try {
      await api.deleteUser(userId);
      toast.success('Пользователь удалён');
      loadUsers();
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось удалить',
      );
    }
  };

  const handleBlock = async (userId: number) => {
    const u = users.find((x) => x.id === userId);
    if (!u) {
      return;
    }
    try {
      await api.updateUser(userId, { is_active: !u.is_active, is_blocked: u.is_active });
      toast.success('Статус пользователя обновлён');
      loadUsers();
    } catch (error) {
      const ax = error as AxiosError<{ detail?: string }>;
      toast.error(
        typeof ax.response?.data?.detail === 'string'
          ? ax.response.data.detail
          : 'Не удалось обновить статус',
      );
    }
  };

  if (loading) {
    return (
      <div className="admin-page">
        <div className="loading-container">
          <div className="spinner" />
        </div>
      </div>
    );
  }

  return (
    <div className="admin-page">
      <div className="admin-page-header">
        <div>
          <h1 className="admin-page-title">Пользователи</h1>
          <p className="admin-page-subtitle">Управление учётными записями</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={handleCreateUser}>
          + Создать пользователя
        </button>
      </div>

      <div className="admin-page-stats">
        <div className="stat-card">
          <span className="stat-label">Всего пользователей</span>
          <span className="stat-value">{users.length}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Активных</span>
          <span className="stat-value stat-success">
            {users.filter((u) => u.status === 'active').length}
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Заблокировано</span>
          <span className="stat-value stat-danger">
            {users.filter((u) => u.status === 'blocked').length}
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Администраторов</span>
          <span className="stat-value">{users.filter((u) => u.role === 'admin').length}</span>
        </div>
      </div>

      <div className="admin-page-content">
        <UserTable
          users={users}
          onEdit={handleEdit}
          onDelete={handleDelete}
          onBlock={handleBlock}
        />
      </div>

      <AdminUserModal
        open={modalOpen}
        mode={modalMode}
        user={editingUser}
        companies={companies}
        onClose={() => setModalOpen(false)}
        onSaved={loadUsers}
      />
    </div>
  );
};
