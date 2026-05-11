import React, { useState, useEffect } from 'react';
import { AdminuxHeader } from './AdminuxHeader';
import { AdminuxSidebar } from './AdminuxSidebar';
import './AdminuxLayout.css';

interface AdminuxLayoutProps {
  children: React.ReactNode;
}

export const AdminuxLayout: React.FC<AdminuxLayoutProps> = ({ children }) => {
  const [isMobile, setIsMobile] = useState(
    () => typeof window !== 'undefined' && window.innerWidth < 768
  );
  const [sidebarOpen, setSidebarOpen] = useState(
    () => typeof window === 'undefined' || window.innerWidth >= 768
  );

  // Handle responsive sidebar
  useEffect(() => {
    const handleResize = () => {
      const mobile = window.innerWidth < 768;
      setIsMobile(mobile);
      if (mobile) {
        setSidebarOpen(false);
      } else {
        setSidebarOpen(true);
      }
    };

    handleResize();

    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const toggleSidebar = () => {
    setSidebarOpen(!sidebarOpen);
  };

  return (
    <div className={`adminux-layout ${sidebarOpen ? 'sidebar-open' : 'sidebar-closed'}`}>
      <AdminuxSidebar isOpen={sidebarOpen} />
      <AdminuxHeader onToggleSidebar={toggleSidebar} />
      
      <main className="adminux-content">
        <div className="container-fluid">
          {children}
        </div>
      </main>

      {/* Mobile overlay */}
      {sidebarOpen && isMobile && (
        <div className="sidebar-overlay" onClick={toggleSidebar} role="presentation" />
      )}
    </div>
  );
};
