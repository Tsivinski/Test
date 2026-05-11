# FRONTEND_ARCHITECTURE.md - Архитектура Frontend/UI

**Дата:** 2025-12-14  
**Статус:** Концептуальное проектирование

---

## 🎯 Цель документа

Определить архитектуру веб-интерфейса системы PDF Check Auth: технологии, структура, компоненты, страницы, UX/UI принципы.

---

## 🏗️ Общие принципы

### 1. Современный стек
- Использование современных фреймворков и библиотек
- Компонентный подход
- TypeScript для типобезопасности

### 2. Производительность
- Ленивая загрузка компонентов (code splitting)
- Оптимизация изображений
- Кэширование API запросов
- Минимальный bundle size

### 3. UX/UI
- Интуитивный интерфейс
- Адаптивный дизайн (mobile-first)
- Быстрая обратная связь
- Доступность (a11y)

### 4. Безопасность
- Валидация на клиенте и сервере
- Защита от XSS
- Безопасное хранение токенов
- CSRF защита

---

## 🛠️ Технологический стек

### Базовый шаблон: **Adminux PRO**

**Использование готового шаблона Adminux PRO** как основы для фронтенда.

**Преимущества:**
- ✅ Готовая структура и компоненты
- ✅ Профессиональный дизайн
- ✅ Адаптивная верстка
- ✅ Множество готовых страниц и компонентов
- ✅ Bootstrap 4 интеграция
- ✅ Material Icons
- ✅ Готовые дашборды с графиками

**Адаптация под наш проект:**
- Обновление до React 18+ с TypeScript
- Интеграция с нашим API
- Адаптация компонентов под наши страницы
- Добавление функционала для работы с документами

---

### Обновленный стек на основе Adminux PRO:

**Основные технологии:**
- **React 18+** с **TypeScript** (обновление с React 16)
- **Bootstrap 4/5** (из шаблона, можно обновить до 5)
- **Material Icons** (из шаблона)
- **SCSS** для стилей (из шаблона)

**Дополнительные библиотеки (добавляем к шаблону):**

**Управление состоянием:**
- **Zustand** или **Redux Toolkit** - для глобального состояния
- **React Query (TanStack Query)** - для работы с API и кэширования

**Маршрутизация:**
- **React Router** v6 (обновление с v5 из шаблона)

**UI компоненты:**
- Используем компоненты из Adminux PRO
- Дополнительно: **shadcn/ui** или **Mantine** для специфичных компонентов

**Формы:**
- **React Hook Form** + **Zod** - валидация форм

**Графики и визуализация:**
- **Chart.js** (уже есть в шаблоне) + **react-chartjs-2**
- **Recharts** - альтернатива для более сложных графиков
- **Plotly.js** - для сложных визуализаций (heatmaps, 3D)

**Уведомления:**
- **react-hot-toast** или **sonner** - toast уведомления
- Или использовать компоненты из шаблона

**HTTP клиент:**
- **axios** (предпочтительно) или **fetch** с оберткой

**Дата и время:**
- **date-fns** или **dayjs** (в шаблоне есть moment, можно заменить)

**Дополнительно:**
- **@fullcalendar/react** (уже есть в шаблоне) - для календарей
- **react-dropzone** - для drag & drop загрузки файлов
- **react-image-viewer** - для просмотра изображений документов

---

## 📁 Структура проекта (на основе Adminux PRO)

```
frontend/
├── src/
│   ├── assets/              # Ресурсы из Adminux PRO
│   │   ├── scss/           # SCSS стили шаблона
│   │   ├── vendor/         # Внешние библиотеки (Bootstrap, Material Icons, etc.)
│   │   ├── img/            # Изображения
│   │   └── js/             # JavaScript утилиты
│   │
│   ├── components/          # Переиспользуемые компоненты
│   │   ├── ui/             # Базовые UI компоненты (из шаблона + наши)
│   │   ├── forms/          # Компоненты форм
│   │   ├── charts/         # Компоненты графиков (из шаблона)
│   │   ├── documents/      # Компоненты для работы с документами (новые)
│   │   └── common/         # Общие компоненты
│   │
│   ├── layout/             # Layout компоненты из Adminux PRO
│   │   ├── Header/         # Header компонент
│   │   ├── Sidebar/        # Sidebar компонент (адаптируем меню)
│   │   ├── Subheader/      # Subheader компонент
│   │   └── Footer/         # Footer компонент
│   │
│   ├── pages/              # Страницы приложения
│   │   ├── auth/           # Авторизация (адаптируем login из шаблона)
│   │   ├── dashboard/      # Дашборд (адаптируем Production/Networking из шаблона)
│   │   ├── documents/      # Документы (новые страницы)
│   │   ├── settings/       # Настройки (адаптируем settings из шаблона)
│   │   ├── monitoring/     # Мониторинг (для админов, новые страницы)
│   │   └── admin/          # Админ панель (новые страницы)
│   │
│   ├── hooks/               # Custom React hooks
│   ├── services/           # API сервисы
│   ├── store/              # Глобальное состояние (Zustand/Redux)
│   ├── types/              # TypeScript типы
│   ├── utils/              # Утилиты
│   ├── constants/          # Константы
│   ├── config/             # Конфигурация
│   │
│   ├── App.tsx              # Главный компонент (адаптируем из шаблона)
│   ├── main.tsx             # Точка входа
│   └── router.tsx           # Конфигурация маршрутов
│
├── public/                  # Статические файлы из шаблона
├── package.json
├── tsconfig.json
├── vite.config.ts          # или webpack.config.js (обновляем с CRA)
└── .env                     # Переменные окружения
```

### Адаптация компонентов Adminux PRO:

**Используем как есть:**
- Layout компоненты (Header, Sidebar, Footer, Subheader)
- Базовые UI компоненты (кнопки, карточки, формы)
- Стили и темы
- Иконки Material Icons

**Адаптируем:**
- Sidebar меню - под наши маршруты
- Dashboard - под нашу статистику
- Forms - под наши формы (авторизация, настройки)
- Tables - под наши таблицы документов

**Создаем новые:**
- Компоненты для работы с документами
- Компоненты для мониторинга
- Компоненты для админ панели
- Компоненты для визуализации результатов анализа

---

## 🔐 Аутентификация и авторизация

### Хранение токенов:

**Access Token:**
- В памяти (state) - не сохраняется в localStorage
- Обновляется через Refresh Token

**Refresh Token:**
- В httpOnly cookie (предпочтительно) или localStorage
- Используется для обновления Access Token

### Защита маршрутов:

```typescript
// ProtectedRoute component
const ProtectedRoute = ({ children, requiredRole }: Props) => {
  const { user, isAuthenticated } = useAuth();
  
  if (!isAuthenticated) {
    return <Navigate to="/login" />;
  }
  
  if (requiredRole && user.role !== requiredRole && user.role !== 'admin') {
    return <Navigate to="/unauthorized" />;
  }
  
  return children;
};

// Использование
<Route
  path="/admin"
  element={
    <ProtectedRoute requiredRole="admin">
      <AdminPanel />
    </ProtectedRoute>
  }
/>
```

---

## 📄 Страницы и маршруты

### Публичные страницы:

#### 1. **`/login`** - Вход
- Форма входа (email, password)
- Забыли пароль?
- Регистрация (если разрешена)

#### 2. **`/register`** - Регистрация (опционально)
- Форма регистрации
- Выбор компании или создание новой
- Подтверждение email

#### 3. **`/reset-password`** - Сброс пароля
- Запрос сброса (email)
- Подтверждение сброса (token из email)

---

### Защищенные страницы (требуют авторизации):

#### 1. **`/dashboard`** - Главная страница
**Для всех пользователей:**
- Краткая статистика
- Последние документы
- Быстрые действия

**Компоненты:**
- `StatsCards` - карточки со статистикой
- `RecentDocuments` - список последних документов
- `QuickActions` - быстрые действия (загрузить документ)

---

#### 2. **`/documents`** - Документы
**Основная страница для работы с документами**

**Функционал:**
- Список документов с фильтрами и поиском
- Загрузка документов (drag & drop)
- Просмотр результатов анализа
- Экспорт результатов

**Компоненты:**
- `DocumentList` - список документов
- `DocumentFilters` - фильтры (статус, дата, подлинность)
- `DocumentUpload` - загрузка документов
- `DocumentCard` - карточка документа
- `DocumentDetails` - детали документа

**Фильтры:**
- По статусу (pending, processing, completed, failed)
- По подлинности (authentic, suspicious, fake)
- По дате загрузки
- По банку
- Поиск по имени файла

**Сортировка:**
- По дате загрузки (новые/старые)
- По статусу обработки
- По уверенности подлинности

---

#### 3. **`/documents/:id`** - Детали документа
**Подробная информация о документе**

**Секции:**
1. **Общая информация**
   - Имя файла, размер, дата загрузки
   - Статус обработки
   - Прогресс обработки (если processing)

2. **Результаты анализа**
   - Статус подлинности с уверенностью
   - Причины оценки (metadata, visual)
   - Heatmap визуализация (если есть)

3. **Извлеченные данные**
   - Все поля в структурированном виде
   - Статус извлечения каждого поля
   - Уверенность извлечения

4. **Визуализация**
   - Изображение чека
   - Heatmap аномалий
   - Аннотации

5. **Explainability**
   - Объяснение решения модели
   - Важные признаки
   - Визуализация внимания модели

**Компоненты:**
- `DocumentHeader` - заголовок с общей информацией
- `AuthenticityCard` - карточка подлинности
- `ExtractedDataTable` - таблица извлеченных данных
- `DocumentImageViewer` - просмотр изображения
- `HeatmapViewer` - просмотр heatmap
- `ExplainabilityPanel` - панель объяснимости

---

#### 4. **`/documents/upload`** - Загрузка документов
**Страница для загрузки документов**

**Функционал:**
- Drag & drop загрузка
- Множественная загрузка
- Прогресс загрузки
- Предпросмотр перед загрузкой

**Компоненты:**
- `FileUploadZone` - зона загрузки
- `UploadProgress` - прогресс загрузки
- `FilePreview` - предпросмотр файлов

---

#### 5. **`/documents/batch`** - Массовая загрузка (VIP и админы)
**Массовая загрузка документов**

**Функционал:**
- Загрузка до 50 файлов
- Прогресс обработки batch задачи
- Real-time обновление через WebSocket
- История batch задач

**Компоненты:**
- `BatchUploadZone` - зона загрузки
- `BatchProgress` - прогресс batch обработки
- `BatchHistory` - история batch задач

---

#### 6. **`/statistics`** - Статистика
**Статистика пользователя**

**Для обычных пользователей:**
- Личная статистика
- Графики загрузок
- Распределение по статусам

**Для VIP:**
- Расширенная статистика
- Статистика по этапам обработки
- Статистика по банкам

**Компоненты:**
- `StatsOverview` - общая статистика
- `UploadTimelineChart` - график загрузок по времени
- `StatusDistributionChart` - распределение по статусам
- `AuthenticityDistributionChart` - распределение по подлинности
- `ProcessingStagesChart` - статистика по этапам (VIP)
- `BankStatisticsChart` - статистика по банкам (VIP)

---

#### 7. **`/settings`** - Настройки
**Настройки пользователя и системы**

**Секции:**

**1. Личные настройки (все пользователи):**
- Профиль (имя, email)
- Смена пароля
- API ключи (создание, просмотр, удаление)
- Уведомления

**2. Настройки ИИ (все пользователи могут просматривать, только админы изменять):**
- Параметры обучения
- Параметры извлечения данных
- Параметры визуального анализа
- Параметры метаданных
- Параметры OCR
- Параметры подлинности
- Параметры для новых банков

**3. Настройки системы (только админы):**
- Rate limiting настройки
- Batch processing настройки
- Политика паролей
- Системные лимиты

**Компоненты:**
- `ProfileSettings` - настройки профиля
- `PasswordSettings` - смена пароля
- `ApiKeysSettings` - управление API ключами
- `AISettings` - настройки ИИ
- `SystemSettings` - настройки системы (админы)
- `SettingsTabs` - табы для навигации

---

#### 8. **`/monitoring`** - Мониторинг (только админы)
**Системный мониторинг**

**Секции:**

**1. Обзор системы:**
- Общая статистика (RPS, время ответа, ошибки)
- Графики в реальном времени
- Топ endpoints
- Топ ошибок

**2. Метрики API:**
- Запросы по endpoints
- Время ответа
- Количество ошибок
- Rate limiting статистика

**3. Метрики документов:**
- Обработанные документы
- Время обработки
- Распределение по статусам
- Очередь обработки

**4. Метрики ML:**
- Использование моделей
- Время инференса
- Уверенность предсказаний
- Точность моделей

**5. Системные метрики:**
- CPU, Memory, Disk
- БД соединения
- Redis использование

**6. Метрики безопасности:**
- Попытки входа
- Превышения rate limits
- Изменения ролей

**7. Логи:**
- Просмотр логов в реальном времени
- Фильтры и поиск
- Correlation ID трассировка

**8. Алерты:**
- Активные алерты
- История алертов
- Настройка порогов

**9. Аудит:**
- История изменений
- Фильтры по событиям
- Экспорт

**Компоненты:**
- `MonitoringDashboard` - дашборд мониторинга
- `MetricsCharts` - графики метрик
- `LogsViewer` - просмотр логов
- `AlertsPanel` - панель алертов
- `AuditLogViewer` - просмотр audit логов
- `MonitoringTabs` - табы для навигации

---

#### 9. **`/admin/users`** - Управление пользователями (только админы)
**Управление пользователями и ролями**

**Функционал:**
- Список всех пользователей
- Фильтры (роль, компания, статус)
- Поиск по email/имени
- Изменение роли пользователя
- Блокировка/разблокировка пользователя
- Просмотр статистики пользователя

**Компоненты:**
- `UsersList` - список пользователей
- `UserFilters` - фильтры
- `UserCard` - карточка пользователя
- `RoleChangeModal` - модальное окно изменения роли
- `UserDetails` - детали пользователя

---

#### 10. **`/admin/companies`** - Управление компаниями (только админы)
**Управление компаниями**

**Функционал:**
- Список компаний
- Создание/редактирование компании
- Статистика по компании
- Управление пользователями компании

**Компоненты:**
- `CompaniesList` - список компаний
- `CompanyForm` - форма компании
- `CompanyDetails` - детали компании

---

#### 11. **`/admin/models`** - Управление ML моделями (только админы)
**Управление ML моделями**

**Функционал:**
- Список версий моделей
- Загрузка новой модели
- Активация модели в production
- Просмотр метрик модели
- История переобучения

**Компоненты:**
- `ModelsList` - список моделей
- `ModelUpload` - загрузка модели
- `ModelMetrics` - метрики модели
- `ModelComparison` - сравнение моделей

---

## 🎨 UI/UX принципы

### Дизайн система:

**Цветовая палитра:**
- Primary: синий (#3B82F6)
- Success: зеленый (#10B981)
- Warning: желтый (#F59E0B)
- Error: красный (#EF4444)
- Neutral: серый (#6B7280)

**Типографика:**
- Заголовки: Inter, система
- Текст: Inter, система
- Моноширинный: JetBrains Mono (для кода, логов)

**Компоненты:**
- Кнопки: четкие состояния (default, hover, active, disabled)
- Формы: валидация в реальном времени
- Таблицы: сортировка, фильтрация, пагинация
- Модальные окна: затемнение фона, закрытие по ESC
- Уведомления: toast в углу экрана

---

### Адаптивность:

**Breakpoints:**
- Mobile: < 640px
- Tablet: 640px - 1024px
- Desktop: > 1024px

**Mobile-first подход:**
- Начинаем с мобильной версии
- Постепенно добавляем функционал для больших экранов

**Адаптивные компоненты:**
- Sidebar скрывается на мобильных (hamburger menu)
- Таблицы становятся карточками на мобильных
- Графики адаптируются под размер экрана

---

### Интерактивность:

**Обратная связь:**
- Loading состояния для всех асинхронных операций
- Skeleton screens вместо спиннеров
- Прогресс бары для долгих операций
- Toast уведомления для успеха/ошибок

**Анимации:**
- Плавные переходы (200-300ms)
- Минимальные анимации (не отвлекают)
- Использование CSS transitions

---

## 🔄 Управление состоянием

### Глобальное состояние (Zustand):

```typescript
// store/authStore.ts
interface AuthState {
  user: User | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  refreshToken: () => Promise<void>;
}

// store/uiStore.ts
interface UIState {
  sidebarOpen: boolean;
  theme: 'light' | 'dark';
  toggleSidebar: () => void;
  setTheme: (theme: 'light' | 'dark') => void;
}
```

### API состояние (React Query):

```typescript
// hooks/useDocuments.ts
const useDocuments = (filters: DocumentFilters) => {
  return useQuery({
    queryKey: ['documents', filters],
    queryFn: () => api.getDocuments(filters),
    staleTime: 30000, // 30 секунд
    refetchOnWindowFocus: false
  });
};

// hooks/useDocumentUpload.ts
const useDocumentUpload = () => {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: api.uploadDocument,
    onSuccess: () => {
      queryClient.invalidateQueries(['documents']);
    }
  });
};
```

---

## 📡 Интеграция с API

### API клиент:

```typescript
// services/api.ts
class ApiClient {
  private baseURL = import.meta.env.VITE_API_URL;
  private accessToken: string | null = null;
  
  async request<T>(endpoint: string, options?: RequestOptions): Promise<T> {
    const headers = {
      'Content-Type': 'application/json',
      ...(this.accessToken && { Authorization: `Bearer ${this.accessToken}` })
    };
    
    const response = await fetch(`${this.baseURL}${endpoint}`, {
      ...options,
      headers
    });
    
    if (response.status === 401) {
      // Попытка обновить токен
      await this.refreshAccessToken();
      return this.request(endpoint, options);
    }
    
    if (!response.ok) {
      throw new ApiError(response.status, await response.json());
    }
    
    return response.json();
  }
  
  async refreshAccessToken() {
    // Обновление токена через refresh token
  }
}
```

### Обработка ошибок:

```typescript
// utils/errorHandler.ts
export const handleApiError = (error: ApiError) => {
  switch (error.status) {
    case 401:
      // Перенаправление на логин
      break;
    case 403:
      // Показ сообщения о недостаточных правах
      break;
    case 429:
      // Показ сообщения о rate limit
      break;
    default:
      // Общая обработка ошибок
  }
};
```

---

## 🔔 Уведомления

### Toast уведомления:

```typescript
import toast from 'react-hot-toast';

// Успех
toast.success('Документ успешно загружен');

// Ошибка
toast.error('Ошибка при загрузке документа');

// Загрузка
const toastId = toast.loading('Обработка документа...');
// Позже
toast.success('Документ обработан', { id: toastId });
```

### Real-time уведомления (WebSocket):

```typescript
// hooks/useWebSocket.ts
const useWebSocket = (url: string) => {
  const [socket, setSocket] = useState<WebSocket | null>(null);
  
  useEffect(() => {
    const ws = new WebSocket(url);
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      // Обработка сообщения
      toast.success(`Документ ${data.document_id} обработан`);
    };
    
    setSocket(ws);
    return () => ws.close();
  }, [url]);
  
  return socket;
};
```

---

## 🎯 Резюме решений

### Технологии:
- ✅ **React 18+** с **TypeScript**
- ✅ **Zustand** или **Redux Toolkit** для состояния
- ✅ **React Query** для API
- ✅ **React Router** для маршрутизации
- ✅ **Tailwind CSS** + **shadcn/ui** или **Mantine** для UI
- ✅ **React Hook Form** + **Zod** для форм

### Структура:
- ✅ Компонентный подход
- ✅ Feature-based структура (опционально)
- ✅ Разделение на компоненты, страницы, hooks, services

### Страницы:
- ✅ Авторизация (login, register, reset-password)
- ✅ Dashboard для всех пользователей
- ✅ Документы (список, детали, загрузка, batch)
- ✅ Статистика (разная для user/vip/admin)
- ✅ Настройки (личные, ИИ, система)
- ✅ Мониторинг (только админы)
- ✅ Админ панель (пользователи, компании, модели)

### UI/UX:
- ✅ Адаптивный дизайн (mobile-first)
- ✅ Интуитивный интерфейс
- ✅ Быстрая обратная связь
- ✅ Доступность (a11y)

### Безопасность:
- ✅ Защита маршрутов по ролям
- ✅ Безопасное хранение токенов
- ✅ Валидация на клиенте и сервере

---

## 🎨 Адаптация Adminux PRO под наш проект

### Структура меню Sidebar (адаптация):

**Меню для обычных пользователей (user):**
```javascript
const userMenu = [
  {
    title: "Главная",
    icon: "dashboard",
    path: "/dashboard"
  },
  {
    title: "Документы",
    icon: "description",
    path: "/documents",
    submenu: [
      { title: "Все документы", path: "/documents" },
      { title: "Загрузить", path: "/documents/upload" }
    ]
  },
  {
    title: "Статистика",
    icon: "bar_chart",
    path: "/statistics"
  },
  {
    title: "Настройки",
    icon: "settings",
    path: "/settings"
  }
];
```

**Меню для VIP пользователей (vip):**
```javascript
const vipMenu = [
  ...userMenu,
  {
    title: "Массовая загрузка",
    icon: "cloud_upload",
    path: "/documents/batch"
  }
];
```

**Меню для администраторов (admin):**
```javascript
const adminMenu = [
  ...vipMenu,
  {
    title: "Мониторинг",
    icon: "monitoring",
    path: "/monitoring"
  },
  {
    title: "Администрирование",
    icon: "admin_panel_settings",
    submenu: [
      { title: "Пользователи", path: "/admin/users" },
      { title: "Компании", path: "/admin/companies" },
      { title: "ML Модели", path: "/admin/models" }
    ]
  }
];
```

---

### Адаптация Dashboard:

**Используем структуру Production/Networking dashboard из шаблона:**

1. **Статистические карточки** (Stats Cards)
   - Адаптируем под наши метрики:
     - Всего документов
     - Обработано сегодня
     - В обработке
     - Подлинных / Подозрительных / Поддельных

2. **Графики** (Chart.js из шаблона)
   - График загрузок по времени
   - Распределение по статусам подлинности
   - Статистика по этапам обработки (для VIP)

3. **Таблицы**
   - Последние документы
   - Быстрые действия

---

### Адаптация страниц из шаблона:

#### 1. **Login страница**
- Используем `login.react.js` из шаблона
- Адаптируем под наш API (`POST /api/v1/auth/login`)
- Добавляем обработку ошибок
- Добавляем валидацию форм

#### 2. **Settings страница**
- Используем `settings.html` из шаблона как основу
- Адаптируем под наши настройки:
  - Личные настройки
  - Настройки ИИ (для просмотра)
  - Настройки системы (только админы)

#### 3. **Tables страница**
- Используем `dataTable.html` из шаблона
- Адаптируем под таблицу документов
- Добавляем фильтры и поиск

#### 4. **Forms страница**
- Используем `form.html` из шаблона
- Адаптируем под наши формы:
  - Загрузка документов
  - Настройки ИИ
  - Управление пользователями

---

### Новые компоненты для нашего проекта:

#### 1. **DocumentCard** - карточка документа
```typescript
interface DocumentCardProps {
  document: Document;
  onView: (id: number) => void;
  onDownload?: (id: number) => void;
}

// Используем карточки из шаблона как основу
// Добавляем статус подлинности, прогресс обработки
```

#### 2. **DocumentUploadZone** - зона загрузки
```typescript
// Используем dropzone из шаблона (dropzone.html)
// Адаптируем под загрузку PDF файлов
// Добавляем валидацию и предпросмотр
```

#### 3. **AuthenticityBadge** - бейдж подлинности
```typescript
// Новый компонент для отображения статуса подлинности
// Используем стили badge из шаблона
// Цвета: зеленый (authentic), желтый (suspicious), красный (fake)
```

#### 4. **ProcessingProgress** - прогресс обработки
```typescript
// Используем progress компоненты из шаблона
// Адаптируем под этапы обработки документа
```

#### 5. **ExtractedDataTable** - таблица извлеченных данных
```typescript
// Используем таблицы из шаблона
// Адаптируем под структуру извлеченных данных
// Добавляем индикаторы статуса извлечения
```

#### 6. **HeatmapViewer** - просмотр heatmap
```typescript
// Новый компонент для визуализации heatmap
// Используем image viewer из шаблона как основу
// Добавляем overlay с аномалиями
```

#### 7. **MonitoringDashboard** - дашборд мониторинга
```typescript
// Используем структуру dashboard из шаблона
// Адаптируем под метрики системы
// Добавляем real-time обновление через WebSocket
```

---

### Цветовая схема и темы:

**Используем темы из Adminux PRO:**
- `style-darkblue-dark.scss` - основная тема (рекомендуется)
- `style-darkblue-light.scss` - светлая версия
- Другие темы по выбору

**Адаптируем цвета под наш проект:**
- Authentic (подлинный): зеленый (#10B981)
- Suspicious (подозрительный): желтый (#F59E0B)
- Fake (поддельный): красный (#EF4444)
- Processing (в обработке): синий (#3B82F6)

---

### Миграция с React 16 на React 18:

**Изменения:**
1. Обновление зависимостей в `package.json`
2. Замена `React.Component` на функциональные компоненты с hooks
3. Обновление React Router с v5 на v6
4. Обновление Chart.js и react-chartjs-2
5. Добавление TypeScript

**План миграции:**
1. Обновить зависимости
2. Постепенно переписывать классовые компоненты на функциональные
3. Добавить TypeScript типы
4. Обновить маршрутизацию
5. Протестировать все компоненты

---

### Интеграция с нашим API:

**API клиент:**
```typescript
// services/api.ts
import axios from 'axios';

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1',
  headers: {
    'Content-Type': 'application/json'
  }
});

// Interceptor для добавления токена
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Interceptor для обновления токена
apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401) {
      // Обновление токена через refresh token
      await refreshAccessToken();
      return apiClient.request(error.config);
    }
    return Promise.reject(error);
  }
);
```

---

### Примеры адаптированных компонентов:

#### DocumentList (на основе таблиц из шаблона):
```typescript
import { useQuery } from '@tanstack/react-query';
import { Table } from 'react-bootstrap'; // из шаблона

const DocumentList = () => {
  const { data, isLoading } = useQuery({
    queryKey: ['documents'],
    queryFn: () => api.getDocuments()
  });

  return (
    <div className="card"> {/* стили из шаблона */}
      <div className="card-header">
        <h4>Документы</h4>
      </div>
      <div className="card-body">
        <Table responsive> {/* из шаблона */}
          <thead>
            <tr>
              <th>Имя файла</th>
              <th>Статус</th>
              <th>Подлинность</th>
              <th>Дата загрузки</th>
              <th>Действия</th>
            </tr>
          </thead>
          <tbody>
            {data?.map(doc => (
              <tr key={doc.id}>
                <td>{doc.filename}</td>
                <td>
                  <span className={`badge badge-${getStatusColor(doc.status)}`}>
                    {doc.status}
                  </span>
                </td>
                <td>
                  <AuthenticityBadge status={doc.authenticity_status} />
                </td>
                <td>{formatDate(doc.uploaded_at)}</td>
                <td>
                  <button 
                    className="btn btn-sm btn-primary"
                    onClick={() => navigate(`/documents/${doc.id}`)}
                  >
                    Просмотр
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      </div>
    </div>
  );
};
```

---

## ✅ Резюме адаптации Adminux PRO

### Что используем из шаблона:
- ✅ Layout компоненты (Header, Sidebar, Footer)
- ✅ Базовые UI компоненты (кнопки, карточки, формы, таблицы)
- ✅ Стили и темы (SCSS)
- ✅ Material Icons
- ✅ Chart.js интеграция
- ✅ Структура проекта

### Что адаптируем:
- ✅ Sidebar меню под наши маршруты
- ✅ Dashboard под нашу статистику
- ✅ Forms под наши формы
- ✅ Tables под наши данные
- ✅ Обновление до React 18 + TypeScript

### Что создаем новое:
- ✅ Компоненты для работы с документами
- ✅ Компоненты для мониторинга
- ✅ Компоненты для админ панели
- ✅ Интеграция с нашим API
- ✅ WebSocket для real-time обновлений

---

## 🔄 Real-time обновления (WebSocket)

### Для всех пользователей:

**Использование WebSocket для:**
- Обновление статуса обработки документов в реальном времени
- Уведомления о завершении обработки
- Обновление статистики (опционально, можно через polling)
- Batch обработка прогресс

### Реализация:

**WebSocket клиент:**
```typescript
// hooks/useWebSocket.ts
import { useEffect, useRef, useState } from 'react';

interface WebSocketMessage {
  type: string;
  data: any;
}

export const useWebSocket = (url: string, onMessage?: (message: WebSocketMessage) => void) => {
  const [isConnected, setIsConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    const wsUrl = `${url}?token=${token}`;
    
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setIsConnected(true);
      console.log('WebSocket connected');
    };

    ws.onmessage = (event) => {
      const message: WebSocketMessage = JSON.parse(event.data);
      if (onMessage) {
        onMessage(message);
      }
    };

    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };

    ws.onclose = () => {
      setIsConnected(false);
      // Переподключение через 3 секунды
      setTimeout(() => {
        if (wsRef.current?.readyState === WebSocket.CLOSED) {
          // Переподключение
        }
      }, 3000);
    };

    return () => {
      ws.close();
    };
  }, [url]);

  const sendMessage = (message: WebSocketMessage) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message));
    }
  };

  return { isConnected, sendMessage };
};
```

**Использование в компонентах:**
```typescript
// components/DocumentStatus.tsx
const DocumentStatus = ({ documentId }: { documentId: number }) => {
  const [status, setStatus] = useState('pending');
  
  useWebSocket(`ws://api/v1/ws/documents/${documentId}`, (message) => {
    if (message.type === 'status_update') {
      setStatus(message.data.status);
    }
    if (message.type === 'processing_complete') {
      // Обновить данные документа
      queryClient.invalidateQueries(['document', documentId]);
      toast.success('Документ обработан');
    }
  });

  return <div>Статус: {status}</div>;
};
```

**WebSocket endpoints (из API_ARCHITECTURE.md):**
- `WS /api/v1/ws/documents/{document_id}` - обновления конкретного документа
- `WS /api/v1/ws/batches/{batch_id}` - прогресс batch обработки
- `WS /api/v1/ws/notifications` - общие уведомления пользователя

---

## 📁 Обработка больших файлов

### Прогресс загрузки:

**Компонент загрузки с прогрессом:**
```typescript
// components/DocumentUpload.tsx
import { useDropzone } from 'react-dropzone';
import axios from 'axios';

const DocumentUpload = () => {
  const [uploadProgress, setUploadProgress] = useState<Record<string, number>>({});
  const [uploading, setUploading] = useState(false);

  const onDrop = async (acceptedFiles: File[]) => {
    setUploading(true);
    
    for (const file of acceptedFiles) {
      const formData = new FormData();
      formData.append('file', file);

      try {
        await axios.post('/api/v1/documents/upload', formData, {
          headers: { 'Content-Type': 'multipart/form-data' },
          onUploadProgress: (progressEvent) => {
            const percentCompleted = Math.round(
              (progressEvent.loaded * 100) / (progressEvent.total || 1)
            );
            setUploadProgress(prev => ({
              ...prev,
              [file.name]: percentCompleted
            }));
          }
        });
        
        toast.success(`Файл ${file.name} загружен`);
      } catch (error) {
        toast.error(`Ошибка загрузки ${file.name}`);
      }
    }
    
    setUploading(false);
  };

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'application/pdf': ['.pdf'] },
    maxSize: 50 * 1024 * 1024 // 50MB
  });

  return (
    <div {...getRootProps()} className="dropzone">
      <input {...getInputProps()} />
      {isDragActive ? (
        <p>Перетащите файлы сюда...</p>
      ) : (
        <p>Перетащите PDF файлы или нажмите для выбора</p>
      )}
      
      {Object.entries(uploadProgress).map(([filename, progress]) => (
        <div key={filename} className="upload-progress">
          <div className="progress-bar" style={{ width: `${progress}%` }} />
          <span>{filename}: {progress}%</span>
        </div>
      ))}
    </div>
  );
};
```

### Предпросмотр перед загрузкой:

**Компонент предпросмотра:**
```typescript
// components/FilePreview.tsx
const FilePreview = ({ file }: { file: File }) => {
  const [preview, setPreview] = useState<string | null>(null);

  useEffect(() => {
    if (file.type === 'application/pdf') {
      // Используем PDF.js для предпросмотра
      const reader = new FileReader();
      reader.onload = (e) => {
        // Конвертация первой страницы PDF в изображение
        // Используем pdf.js или отправляем на сервер для конвертации
        setPreview(e.target?.result as string);
      };
      reader.readAsDataURL(file);
    }
  }, [file]);

  return (
    <div className="file-preview">
      {preview && <img src={preview} alt="Preview" />}
      <div className="file-info">
        <p>Имя: {file.name}</p>
        <p>Размер: {(file.size / 1024 / 1024).toFixed(2)} MB</p>
      </div>
    </div>
  );
};
```

### Обработка ошибок при загрузке:

**Retry механизм:**
```typescript
const uploadWithRetry = async (file: File, maxRetries = 3) => {
  for (let attempt = 1; attempt <= maxRetries; attempt++) {
    try {
      await uploadFile(file);
      return { success: true };
    } catch (error) {
      if (attempt === maxRetries) {
        return { success: false, error };
      }
      // Экспоненциальная задержка перед повтором
      await new Promise(resolve => setTimeout(resolve, 1000 * attempt));
    }
  }
};
```

### Валидация файлов:

```typescript
const validateFile = (file: File): { valid: boolean; error?: string } => {
  // Проверка типа
  if (file.type !== 'application/pdf') {
    return { valid: false, error: 'Только PDF файлы разрешены' };
  }
  
  // Проверка размера (50MB)
  if (file.size > 50 * 1024 * 1024) {
    return { valid: false, error: 'Файл слишком большой (максимум 50MB)' };
  }
  
  // Проверка магических байтов (опционально на клиенте)
  // Полная проверка на сервере
  
  return { valid: true };
};
```

---

## 🎨 Визуализация результатов анализа

### Решение: Комбинация интерактивного изображения с explainability панелью

**Используем два компонента вместе:**
1. **Интерактивное изображение с overlay** - для визуального отображения аномалий
2. **Explainability панель** - для объяснения решения модели

---

#### Компонент 1: **Интерактивное изображение с overlay**

**Компонент:**
```typescript
// components/DocumentImageViewer.tsx
import { useState } from 'react';
import { TransformWrapper, TransformComponent } from 'react-zoom-pan-pinch';

interface Anomaly {
  type: string;
  confidence: number;
  location: { x: number; y: number; width: number; height: number };
}

const DocumentImageViewer = ({ 
  imageUrl, 
  anomalies,
  onAnomalySelect 
}: { 
  imageUrl: string; 
  anomalies: Anomaly[];
  onAnomalySelect?: (anomaly: Anomaly) => void;
}) => {
  const [selectedAnomaly, setSelectedAnomaly] = useState<Anomaly | null>(null);

  const handleAnomalyClick = (anomaly: Anomaly) => {
    setSelectedAnomaly(anomaly);
    if (onAnomalySelect) {
      onAnomalySelect(anomaly);
    }
  };

  return (
    <div className="document-viewer">
      <TransformWrapper>
        {({ zoomIn, zoomOut, resetTransform }) => (
          <>
            <div className="controls">
              <button onClick={zoomIn} className="btn btn-sm btn-primary">
                <i className="material-icons">zoom_in</i>
              </button>
              <button onClick={zoomOut} className="btn btn-sm btn-primary">
                <i className="material-icons">zoom_out</i>
              </button>
              <button onClick={resetTransform} className="btn btn-sm btn-secondary">
                <i className="material-icons">refresh</i> Сброс
              </button>
            </div>
            
            <TransformComponent>
              <div className="image-container" style={{ position: 'relative' }}>
                <img src={imageUrl} alt="Document" />
                
                {/* Overlay с аномалиями */}
                {anomalies.map((anomaly, index) => (
                  <div
                    key={index}
                    className={`anomaly-overlay ${anomaly.type} ${selectedAnomaly === anomaly ? 'selected' : ''}`}
                    style={{
                      position: 'absolute',
                      left: `${anomaly.location.x}px`,
                      top: `${anomaly.location.y}px`,
                      width: `${anomaly.location.width}px`,
                      height: `${anomaly.location.height}px`,
                      border: `2px solid ${getAnomalyColor(anomaly.type)}`,
                      cursor: 'pointer',
                      backgroundColor: selectedAnomaly === anomaly 
                        ? `${getAnomalyColor(anomaly.type)}33` 
                        : 'transparent'
                    }}
                    onClick={() => handleAnomalyClick(anomaly)}
                    title={`${anomaly.type}: ${(anomaly.confidence * 100).toFixed(1)}%`}
                  />
                ))}
              </div>
            </TransformComponent>
          </>
        )}
      </TransformWrapper>
      
      {/* Панель с деталями аномалии */}
      {selectedAnomaly && (
        <div className="anomaly-details card">
          <div className="card-header">
            <h5>Детали аномалии</h5>
            <button 
              className="btn btn-sm btn-link"
              onClick={() => setSelectedAnomaly(null)}
            >
              <i className="material-icons">close</i>
            </button>
          </div>
          <div className="card-body">
            <p><strong>Тип:</strong> {selectedAnomaly.type}</p>
            <p><strong>Уверенность:</strong> {(selectedAnomaly.confidence * 100).toFixed(1)}%</p>
            <p><strong>Расположение:</strong> x: {selectedAnomaly.location.x}, y: {selectedAnomaly.location.y}</p>
          </div>
        </div>
      )}
    </div>
  );
};

const getAnomalyColor = (type: string): string => {
  const colors: Record<string, string> = {
    manipulation: '#EF4444',    // Красный
    structural: '#F59E0B',      // Желтый
    quality: '#3B82F6',          // Синий
    font_anomaly: '#8B5CF6',     // Фиолетовый
  };
  return colors[type] || '#6B7280';
};
```

**Библиотеки:**
- `react-zoom-pan-pinch` - для zoom/pan функциональности

---

#### Компонент 2: **Explainability панель**

**Компонент:**
```typescript
// components/ExplainabilityPanel.tsx
interface ExplainabilityData {
  shap_values: number[];
  feature_importance: Array<{ feature: string; importance: number }>;
  attention_map: string; // URL к изображению attention map
  overall_explanation: string; // Текстовое объяснение решения
}

const ExplainabilityPanel = ({ 
  data,
  selectedAnomaly 
}: { 
  data: ExplainabilityData;
  selectedAnomaly?: Anomaly | null;
}) => {
  return (
    <div className="explainability-panel">
      <div className="card">
        <div className="card-header">
          <h4>Объяснение решения модели</h4>
        </div>
        <div className="card-body">
          {/* Общее объяснение */}
          <div className="overall-explanation mb-4">
            <h5>Общая оценка</h5>
            <p>{data.overall_explanation}</p>
          </div>
          
          {/* Важность признаков */}
          <div className="feature-importance mb-4">
            <h5>Важность признаков</h5>
            <div className="feature-list">
              {data.feature_importance
                .sort((a, b) => Math.abs(b.importance) - Math.abs(a.importance))
                .slice(0, 10) // Топ 10 признаков
                .map((item, index) => (
                  <div key={index} className="feature-bar mb-2">
                    <div className="d-flex justify-content-between mb-1">
                      <span className="feature-name">{item.feature}</span>
                      <span className={`importance-value ${item.importance > 0 ? 'text-success' : 'text-danger'}`}>
                        {item.importance > 0 ? '+' : ''}{item.importance.toFixed(3)}
                      </span>
                    </div>
                    <div className="progress" style={{ height: '8px' }}>
                      <div
                        className={`progress-bar ${item.importance > 0 ? 'bg-success' : 'bg-danger'}`}
                        style={{
                          width: `${Math.abs(item.importance) * 100}%`
                        }}
                      />
                    </div>
                  </div>
                ))}
            </div>
          </div>
          
          {/* Attention map */}
          <div className="attention-map mb-4">
            <h5>Карта внимания модели</h5>
            <p className="text-muted small">
              Области, на которые модель обращала наибольшее внимание при анализе
            </p>
            <img 
              src={data.attention_map} 
              alt="Attention Map" 
              className="img-fluid"
              style={{ border: '1px solid #ddd', borderRadius: '4px' }}
            />
          </div>
          
          {/* Детали для выбранной аномалии */}
          {selectedAnomaly && (
            <div className="anomaly-explanation">
              <h5>Объяснение аномалии: {selectedAnomaly.type}</h5>
              <p>
                Модель обнаружила эту аномалию с уверенностью {(selectedAnomaly.confidence * 100).toFixed(1)}%.
                Это может указывать на {getAnomalyDescription(selectedAnomaly.type)}.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

const getAnomalyDescription = (type: string): string => {
  const descriptions: Record<string, string> = {
    manipulation: 'признаки редактирования или манипуляций с документом',
    structural: 'структурные аномалии в расположении элементов',
    quality: 'проблемы с качеством изображения или сканирования',
    font_anomaly: 'аномалии в шрифтах или тексте',
  };
  return descriptions[type] || 'потенциальные проблемы с документом';
};
```

---

#### Комбинированный компонент:

**Использование обоих компонентов вместе:**
```typescript
// pages/DocumentDetails.tsx
const DocumentDetails = ({ documentId }: { documentId: number }) => {
  const { data: document } = useQuery({
    queryKey: ['document', documentId],
    queryFn: () => api.getDocument(documentId)
  });
  
  const [selectedAnomaly, setSelectedAnomaly] = useState<Anomaly | null>(null);

  if (!document) return <div>Загрузка...</div>;

  return (
    <div className="document-details-page">
      <div className="row">
        {/* Левая колонка - изображение */}
        <div className="col-lg-7">
          <DocumentImageViewer
            imageUrl={document.image_url}
            anomalies={document.visual_anomalies}
            onAnomalySelect={setSelectedAnomaly}
          />
        </div>
        
        {/* Правая колонка - explainability */}
        <div className="col-lg-5">
          <ExplainabilityPanel
            data={document.explainability_data}
            selectedAnomaly={selectedAnomaly}
          />
        </div>
      </div>
    </div>
  );
};
```

**Преимущества комбинации:**
- ✅ Визуальное отображение аномалий на изображении
- ✅ Интерактивность (zoom, pan, выбор аномалий)
- ✅ Детальное объяснение решения модели
- ✅ Связь между визуальными аномалиями и объяснением
- ✅ Лучший UX для понимания результатов анализа

---

## 🌓 Темы оформления

### Темная тема по умолчанию:

**Используем темную тему из Adminux PRO:**
- `style-darkblue-dark.scss` - основная тема
- Все компоненты адаптированы под темную тему

### Переключение темы:

**Компонент переключения:**
```typescript
// components/ThemeToggle.tsx
import { useTheme } from '../hooks/useTheme';

const ThemeToggle = () => {
  const { theme, toggleTheme } = useTheme();

  return (
    <button 
      className="theme-toggle"
      onClick={toggleTheme}
      title={theme === 'dark' ? 'Переключить на светлую тему' : 'Переключить на темную тему'}
    >
      <i className="material-icons">
        {theme === 'dark' ? 'light_mode' : 'dark_mode'}
      </i>
    </button>
  );
};
```

**Hook для управления темой:**
```typescript
// hooks/useTheme.ts
import { useState, useEffect } from 'react';

type Theme = 'dark' | 'light';

export const useTheme = () => {
  const [theme, setTheme] = useState<Theme>(() => {
    // Загружаем из localStorage или используем темную по умолчанию
    const saved = localStorage.getItem('theme') as Theme;
    return saved || 'dark';
  });

  useEffect(() => {
    // Применяем тему к body
    document.body.className = theme === 'dark' ? 'theme-dark' : 'theme-light';
    // Меняем CSS файл
    const styleLink = document.getElementById('stylelink') as HTMLLinkElement;
    if (styleLink) {
      styleLink.href = theme === 'dark' 
        ? '/assets/css/style-darkblue-dark.css'
        : '/assets/css/style-darkblue-light.css';
    }
    // Сохраняем в localStorage
    localStorage.setItem('theme', theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme(prev => prev === 'dark' ? 'light' : 'dark');
  };

  return { theme, toggleTheme, setTheme };
};
```

**Сохранение выбора:**
- Сохраняется в `localStorage`
- Применяется при загрузке страницы
- Синхронизируется между вкладками (через `storage` event)

---

## 📊 Экспорт данных

### Экспорт результатов анализа:

**API endpoints:**
```
GET /api/v1/documents/{document_id}/export?format=pdf|excel|json
GET /api/v1/documents/{document_id}/export/pdf
GET /api/v1/documents/{document_id}/export/excel
GET /api/v1/documents/{document_id}/export/json
```

**Компонент экспорта:**
```typescript
// components/ExportButton.tsx
const ExportButton = ({ documentId }: { documentId: number }) => {
  const [exporting, setExporting] = useState(false);

  const handleExport = async (format: 'pdf' | 'excel' | 'json') => {
    setExporting(true);
    try {
      const response = await api.get(`/documents/${documentId}/export/${format}`, {
        responseType: 'blob'
      });
      
      // Создаем ссылку для скачивания
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `document_${documentId}.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      
      toast.success(`Экспорт в ${format.toUpperCase()} завершен`);
    } catch (error) {
      toast.error('Ошибка экспорта');
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="dropdown">
      <button 
        className="btn btn-primary dropdown-toggle"
        disabled={exporting}
      >
        {exporting ? 'Экспорт...' : 'Экспорт'}
      </button>
      <div className="dropdown-menu">
        <button 
          className="dropdown-item"
          onClick={() => handleExport('pdf')}
        >
          <i className="material-icons">picture_as_pdf</i> PDF
        </button>
        <button 
          className="dropdown-item"
          onClick={() => handleExport('excel')}
        >
          <i className="material-icons">table_chart</i> Excel
        </button>
        <button 
          className="dropdown-item"
          onClick={() => handleExport('json')}
        >
          <i className="material-icons">code</i> JSON
        </button>
      </div>
    </div>
  );
};
```

### Экспорт статистики:

**API endpoints:**
```
GET /api/v1/users/me/stats/export?format=pdf|excel|json
GET /api/v1/users/me/stats/export/pdf
GET /api/v1/users/me/stats/export/excel
GET /api/v1/users/me/stats/export/json
```

**Формат экспорта:**
- **PDF:** Красиво оформленный отчет с графиками
- **Excel:** Таблицы с данными и графиками
- **JSON:** Структурированные данные для дальнейшей обработки

---

## 🤖 Интеграция с Telegram ботом

### Архитектура интеграции:

#### 1. **Общая база данных**
- Пользователи могут быть зарегистрированы и в веб, и в Telegram
- Связь через `telegram_id` в таблице `users`
- Один пользователь = один аккаунт (может использовать и веб, и бот)

#### 2. **Синхронизация данных**

**Документы:**
- Документы, загруженные через веб, видны в боте
- Документы, загруженные через бот, видны в вебе
- Единая история документов

**Настройки:**
- Настройки ИИ синхронизируются (только просмотр в боте, изменение через веб)
- Личные настройки синхронизируются

**Уведомления:**
- Уведомления из веба могут отправляться в Telegram (опционально)
- Уведомления из бота могут отображаться в вебе (опционально)

#### 3. **Аутентификация**

**Связывание аккаунтов:**
```typescript
// Страница в вебе для связывания с Telegram
// /settings/telegram-link

const TelegramLink = () => {
  const [linkCode, setLinkCode] = useState<string | null>(null);
  const [qrCode, setQrCode] = useState<string | null>(null);

  useEffect(() => {
    // Генерируем уникальный код для связывания
    api.post('/auth/telegram/generate-link-code')
      .then(response => {
        setLinkCode(response.data.code);
        setQrCode(response.data.qr_code);
      });
  }, []);

  return (
    <div className="telegram-link">
      <h4>Связать с Telegram ботом</h4>
      <p>Отсканируйте QR код или отправьте код боту:</p>
      {qrCode && <img src={qrCode} alt="QR Code" />}
      {linkCode && (
        <div className="link-code">
          <code>{linkCode}</code>
          <button onClick={() => navigator.clipboard.writeText(linkCode)}>
            Копировать
          </button>
        </div>
      )}
      <p>Отправьте этот код боту командой /link {linkCode}</p>
    </div>
  );
};
```

**API endpoints:**
```
POST /api/v1/auth/telegram/generate-link-code
  Response: { code: "ABC123", qr_code: "data:image/png;base64,..." }

POST /api/v1/auth/telegram/link
  Request: { code: "ABC123", telegram_id: 123456789 }
  Response: { success: true, user_id: 123 }
```

#### 4. **Синхронизация в реальном времени**

**WebSocket для синхронизации:**
```typescript
// Когда документ обработан через бот, обновляем веб через WebSocket
// Когда документ обработан через веб, отправляем уведомление в Telegram

// В компоненте документов
useWebSocket('/api/v1/ws/documents', (message) => {
  if (message.type === 'document_processed') {
    // Обновляем список документов
    queryClient.invalidateQueries(['documents']);
    
    // Если документ был загружен через бот, показываем уведомление
    if (message.data.source === 'telegram') {
      toast.info('Новый документ обработан через Telegram бот');
    }
  }
});
```

#### 5. **Общие уведомления**

**Настройки уведомлений:**
```typescript
// Страница настроек уведомлений
// /settings/notifications

interface NotificationSettings {
  email_notifications: boolean;
  telegram_notifications: boolean;
  web_notifications: boolean;
  notification_types: {
    document_processed: boolean;
    document_failed: boolean;
    batch_completed: boolean;
    system_alerts: boolean; // только для админов
  };
}

const NotificationSettings = () => {
  const { data: settings } = useQuery({
    queryKey: ['notification-settings'],
    queryFn: () => api.get('/users/me/notification-settings')
  });

  const updateSettings = useMutation({
    mutationFn: (newSettings: NotificationSettings) =>
      api.put('/users/me/notification-settings', newSettings)
  });

  // Форма настроек...
};
```

**API endpoints:**
```
GET /api/v1/users/me/notification-settings
PUT /api/v1/users/me/notification-settings
```

#### 6. **Единый интерфейс статистики**

**Статистика доступна и в вебе, и в боте:**
- Те же данные
- Те же метрики
- Синхронизация в реальном времени

#### 7. **Управление через веб**

**Для админов:**
- Просмотр активности пользователей в боте
- Статистика использования бота
- Управление командами бота (через веб)

**API endpoints:**
```
GET /api/v1/admin/telegram/stats
GET /api/v1/admin/telegram/users
GET /api/v1/admin/telegram/commands
PUT /api/v1/admin/telegram/commands
```

#### 8. **Безопасность**

**Проверка прав:**
- При связывании аккаунта проверяется, что Telegram ID не используется другим пользователем
- При доступе через бот проверяется связь с веб-аккаунтом
- Токены для бота отдельные от веб-токенов

---

### Схема взаимодействия:

```
┌─────────────┐         ┌──────────────┐         ┌─────────────┐
│   Веб UI    │◄───────►│   Backend    │◄───────►│ Telegram Bot│
│             │  API    │              │  API    │             │
│             │         │              │         │             │
│  - Загрузка │         │  - Обработка │         │  - Команды  │
│  - Просмотр │         │  - Хранение  │         │  - Загрузка │
│  - Настройки│         │  - Синхрониз.│         │  - Статистика│
└─────────────┘         └──────────────┘         └─────────────┘
                              │
                              │ WebSocket
                              │
                              ▼
                        ┌──────────────┐
                        │   Database    │
                        │              │
                        │  - Users     │
                        │  - Documents │
                        │  - Settings  │
                        └──────────────┘
```

---

### Резюме интеграции:

**Общее:**
- ✅ Единая база данных
- ✅ Синхронизация документов
- ✅ Синхронизация настроек
- ✅ Единая статистика

**Аутентификация:**
- ✅ Связывание аккаунтов через код/QR
- ✅ Отдельные токены для веба и бота

**Уведомления:**
- ✅ Настраиваемые уведомления (email, telegram, web)
- ✅ Синхронизация через WebSocket

**Безопасность:**
- ✅ Проверка прав доступа
- ✅ Защита от дублирования связей

---

**Следующий шаг:** Развертывание (Deployment) - пункт 4.

