# PDF Check Auth Bot - Frontend

Modern React application for document authenticity verification.

## Features

- 🔐 **Authentication** - JWT-based auth with login/register
- 📄 **Document Management** - Upload, view, and manage documents
- 📊 **Dashboard** - Real-time statistics and recent documents
- 🎨 **Dark/Light Theme** - Toggle between themes
- 📱 **Responsive Design** - Works on all devices
- 🔍 **Advanced Filtering** - Filter documents by status, authenticity, bank
- 📥 **Export** - Export data to CSV, Excel, JSON
- 👥 **Admin Panel** - User and company management (admin only)

## Tech Stack

- **React 18** - UI framework
- **TypeScript** - Type safety
- **React Router** - Routing
- **Zustand** - State management
- **Axios** - HTTP client
- **React Hook Form** - Form handling
- **React Hot Toast** - Notifications
- **Chart.js** - Data visualization

## Getting Started

### Prerequisites

- Node.js 18+
- npm or yarn

### Installation

```bash
# Install dependencies
npm install

# Copy environment file
cp .env.example .env

# Update .env with your API URL
```

### Development

```bash
# Start development server
npm start

# Build for production
npm run build

# Run tests
npm test
```

The app will be available at `http://localhost:3000`

## Project Structure

```
frontend/
├── public/              # Static files
├── src/
│   ├── components/     # React components
│   │   ├── common/    # Common components
│   │   └── layout/    # Layout components
│   ├── pages/         # Page components
│   ├── services/      # API services
│   ├── store/         # Zustand stores
│   ├── types/         # TypeScript types
│   ├── styles/        # Global styles
│   ├── App.tsx        # Main app component
│   └── index.tsx      # Entry point
├── package.json
└── tsconfig.json
```

## Available Pages

### Public Pages
- `/login` - Login page
- `/register` - Registration page

### Protected Pages
- `/` - Dashboard with statistics
- `/documents` - Documents list with filters
- `/documents/:id` - Document details
- `/upload` - Upload new documents
- `/statistics` - Analytics and charts
- `/settings` - User settings

### Admin Pages (admin role required)
- `/admin/users` - User management
- `/admin/companies` - Company management
- `/admin/monitoring` - System monitoring

## Environment Variables

```env
REACT_APP_API_URL=http://localhost:8000/api/v1
REACT_APP_NAME="PDF Check Auth Bot"
```

## Features in Detail

### Authentication
- JWT access/refresh tokens
- Auto token refresh
- Protected routes by role (user, vip, admin)
- Remember me functionality

### Document Management
- Upload PDF, PNG, JPG files
- View document details
- Filter by status, authenticity, bank
- Pagination support
- Delete documents
- Export to CSV, Excel, JSON

### Dashboard
- Total documents count
- Documents by authenticity status
- Recent documents list
- Quick stats cards

### Theme System
- Light/Dark mode toggle
- Persistent theme selection
- CSS variables for easy customization

## API Integration

The app communicates with the backend API using axios with automatic:
- Token injection in headers
- Token refresh on 401
- Error handling
- Request/response interceptors

See `src/services/api.ts` for implementation.

## State Management

Using Zustand for simple, efficient state management:
- `authStore` - Authentication state
- `themeStore` - Theme preferences

## Styling

- CSS Variables for theming
- Modular CSS files per component
- Responsive design with flexbox/grid
- Mobile-first approach

## Contributing

1. Create feature branch
2. Make changes
3. Test thoroughly
4. Submit pull request

## License

Private project

## Contact

For questions or support, contact the development team.

