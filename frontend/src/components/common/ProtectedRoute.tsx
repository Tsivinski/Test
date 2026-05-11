/**
 * Protected route component for authentication.
 */
import React from 'react';
import { Navigate } from 'react-router-dom';
import { useAuthStore } from '../../store/authStore';

interface ProtectedRouteProps {
  children: React.ReactNode;
  requireRole?: 'user' | 'vip' | 'admin';
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  children,
  requireRole,
}) => {
  const { isAuthenticated, user, isLoading } = useAuthStore();

  if (isLoading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (requireRole) {
    const roleHierarchy = { user: 0, vip: 1, admin: 2 };
    const userRole = roleHierarchy[user?.role || 'user'];
    const requiredRole = roleHierarchy[requireRole];

    if (userRole < requiredRole) {
      return <Navigate to="/" replace />;
    }
  }

  return <>{children}</>;
};

