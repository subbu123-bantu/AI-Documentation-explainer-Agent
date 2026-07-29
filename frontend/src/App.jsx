import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./services/AuthContext";
import { CrawlProvider } from "./services/CrawlContext";
import { AskProvider } from "./services/AskContext";
import Navbar from "./components/Navbar";
import CrawlPage from "./pages/CrawlPage";
import DocumentsPage from "./pages/DocumentsPage";
import AskPage from "./pages/AskPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import "./App.css";

function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="page">Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

function AppRoutes() {
  const { user, loading } = useAuth();

  if (loading) return <div className="page">Loading...</div>;

  return (
    <>
      {user && <Navbar />}
      <main className="main-content">
        <Routes>
          <Route path="/login" element={user ? <Navigate to="/crawl" replace /> : <LoginPage />} />
          <Route path="/register" element={user ? <Navigate to="/crawl" replace /> : <RegisterPage />} />
          <Route path="/crawl" element={<ProtectedRoute><CrawlPage /></ProtectedRoute>} />
          <Route path="/documents" element={<ProtectedRoute><DocumentsPage /></ProtectedRoute>} />
          <Route path="/ask" element={<ProtectedRoute><AskPage /></ProtectedRoute>} />
          <Route path="*" element={<Navigate to={user ? "/crawl" : "/login"} replace />} />
        </Routes>
      </main>
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <CrawlProvider>
          <AskProvider>
            <AppRoutes />
          </AskProvider>
        </CrawlProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
