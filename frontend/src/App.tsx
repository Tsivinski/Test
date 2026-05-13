/**
 * Main App component with routing.
 */
import React, { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import { useAuthStore } from './store/authStore';
import { useThemeStore } from './store/themeStore';
import { AdminuxLayout } from './components/layout/AdminuxLayout';
import { ProtectedRoute } from './components/common/ProtectedRoute';
import { GuestRoute } from './components/common/GuestRoute';
import { WebSocketProvider } from './components/common/WebSocketProvider';
import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { ForgotPassword } from './pages/ForgotPassword';
import { Dashboard } from './pages/Dashboard';
import { Documents } from './pages/Documents';
import { DocumentDetails } from './pages/DocumentDetails';
import { Analytics } from './pages/Analytics';
import { Settings } from './pages/Settings';
import { AdminUsers } from './pages/admin/Users';
import { AdminCompanies } from './pages/admin/Companies';
import { AdminModels } from './pages/admin/Models';
import { AdminMonitoring } from './pages/admin/Monitoring';
import { AdminPdfMetadata } from './pages/admin/PdfMetadata';
import { AdminReferenceReceipts } from './pages/admin/ReferenceReceipts';
import { AdminReferenceReceiptDetail } from './pages/admin/ReferenceReceiptDetail';
import './styles/adminux.scss';
import './styles/index.css';
import './pages/Auth.css';

const App: React.FC = () => {
  const { loadUser, isLoading } = useAuthStore();
  const { theme } = useThemeStore();

  useEffect(() => {
    void loadUser();
  }, [loadUser]);

  if (isLoading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
      </div>
    );
  }

  return (
    <BrowserRouter
      future={{
        v7_startTransition: true,
        v7_relativeSplatPath: true,
      }}
    >
      <WebSocketProvider>
        <Toaster
          position="top-right"
          toastOptions={{
            duration: 3000,
            style: {
              background: theme === 'dark' ? '#1e293b' : '#ffffff',
              color: theme === 'dark' ? '#f1f5f9' : '#1e293b',
            },
          }}
        />
        
        <Routes>
        <Route
          path="/login"
          element={
            <GuestRoute>
              <Login />
            </GuestRoute>
          }
        />
        <Route
          path="/register"
          element={
            <GuestRoute>
              <Register />
            </GuestRoute>
          }
        />
        <Route
          path="/forgot-password"
          element={
            <GuestRoute>
              <ForgotPassword />
            </GuestRoute>
          }
        />
        
        <Route path="/" element={
          <ProtectedRoute>
            <AdminuxLayout><Dashboard /></AdminuxLayout>
          </ProtectedRoute>
        } />
        
        <Route path="/dashboard" element={
          <ProtectedRoute>
            <AdminuxLayout><Dashboard /></AdminuxLayout>
          </ProtectedRoute>
        } />
        
        <Route path="/documents" element={
          <ProtectedRoute>
            <AdminuxLayout><Documents /></AdminuxLayout>
          </ProtectedRoute>
        } />
        
        <Route path="/documents/:id" element={
          <ProtectedRoute>
            <AdminuxLayout><DocumentDetails /></AdminuxLayout>
          </ProtectedRoute>
        } />
        
        <Route path="/upload" element={<Navigate to="/documents?view=upload" replace />} />
        
        <Route path="/analytics" element={
          <ProtectedRoute>
            <AdminuxLayout><Analytics /></AdminuxLayout>
          </ProtectedRoute>
        } />
        
        <Route path="/settings" element={
          <ProtectedRoute>
            <AdminuxLayout><Settings /></AdminuxLayout>
          </ProtectedRoute>
        } />
        
        <Route path="/admin/users" element={
          <ProtectedRoute requireRole="admin">
            <AdminuxLayout><AdminUsers /></AdminuxLayout>
          </ProtectedRoute>
        } />
        
        <Route path="/admin/companies" element={
          <ProtectedRoute requireRole="admin">
            <AdminuxLayout><AdminCompanies /></AdminuxLayout>
          </ProtectedRoute>
        } />
        
        <Route path="/admin/models" element={
          <ProtectedRoute requireRole="admin">
            <AdminuxLayout><AdminModels /></AdminuxLayout>
          </ProtectedRoute>
        } />
        
        <Route path="/admin/monitoring" element={
          <ProtectedRoute requireRole="admin">
            <AdminuxLayout><AdminMonitoring /></AdminuxLayout>
          </ProtectedRoute>
        } />

        <Route path="/admin/pdf-metadata" element={
          <ProtectedRoute requireRole="admin">
            <AdminuxLayout><AdminPdfMetadata /></AdminuxLayout>
          </ProtectedRoute>
        } />

        <Route path="/admin/reference-receipts" element={
          <ProtectedRoute requireRole="admin">
            <AdminuxLayout><AdminReferenceReceipts /></AdminuxLayout>
          </ProtectedRoute>
        } />

        <Route path="/admin/reference-receipts/:id" element={
          <ProtectedRoute requireRole="admin">
            <AdminuxLayout><AdminReferenceReceiptDetail /></AdminuxLayout>
          </ProtectedRoute>
        } />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </WebSocketProvider>
    </BrowserRouter>
  );
};

export default App;

