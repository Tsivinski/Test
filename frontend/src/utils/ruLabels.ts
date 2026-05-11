/** Русские подписи для статусов и полей API (отображение в UI). */

export function documentStatusRu(status: string | undefined): string {
  if (!status) return '—';
  const map: Record<string, string> = {
    pending: 'Ожидает',
    processing: 'Обрабатывается',
    completed: 'Завершён',
    failed: 'Ошибка',
  };
  return map[status] ?? status;
}

export function authenticityStatusRu(status: string | undefined): string {
  if (!status) return '—';
  const map: Record<string, string> = {
    authentic: 'Подлинный',
    suspicious: 'Подозрительный',
    fake: 'Поддельный',
  };
  return map[status] ?? status;
}

export function userRoleRu(role: string | undefined): string {
  if (!role) return '—';
  const map: Record<string, string> = {
    admin: 'Администратор',
    vip: 'VIP',
    user: 'Пользователь',
  };
  return map[role] ?? role;
}
