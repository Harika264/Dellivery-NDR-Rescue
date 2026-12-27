import { useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { clearAuth, getStoredUser, getToken } from './api';
import type { User } from './types';
import { Layout } from './components/Layout';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { ShipmentsPage } from './pages/ShipmentsPage';
import { ShipmentDetailPage } from './pages/ShipmentDetailPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { SettingsPage } from './pages/SettingsPage';
import { CustomerChatPage } from './pages/CustomerChatPage';

export default function App() {
  const [user, setUser] = useState<User | null>(() => (getToken() ? getStoredUser() : null));

  useEffect(() => {
    const onExpired = () => setUser(null);
    window.addEventListener('dlv-auth-expired', onExpired);
    return () => window.removeEventListener('dlv-auth-expired', onExpired);
  }, []);

  function handleLogout() {
    clearAuth();
    setUser(null);
  }

  return (
    <BrowserRouter>
      <Routes>
        {/* Separate customer-facing rescue chat interface (public, no WA branding) */}
        <Route path="/chat" element={<CustomerChatPage />} />

        {/* Protected Operations Console */}
        <Route
          path="/*"
          element={
            !user ? (
              <LoginPage onLogin={setUser} />
            ) : (
              <Layout user={user} onLogout={handleLogout}>
                <Routes>
                  <Route path="/" element={<DashboardPage />} />
                  <Route path="/shipments" element={<ShipmentsPage />} />
                  <Route path="/shipments/:awb" element={<ShipmentDetailPage />} />
                  <Route path="/analytics" element={<AnalyticsPage />} />
                  <Route path="/settings" element={<SettingsPage />} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </Layout>
            )
          }
        />
      </Routes>
    </BrowserRouter>
  );
}
