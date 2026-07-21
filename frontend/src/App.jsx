import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Navbar from "./components/Navbar";
import CrawlPage from "./pages/CrawlPage";
import DocumentsPage from "./pages/DocumentsPage";
import AskPage from "./pages/AskPage";
import "./App.css";

export default function App() {
  return (
    <BrowserRouter>
      <Navbar />
      <main className="main-content">
        <Routes>
          <Route path="/crawl" element={<CrawlPage />} />
          <Route path="/documents" element={<DocumentsPage />} />
          <Route path="/ask" element={<AskPage />} />
          <Route path="*" element={<Navigate to="/crawl" replace />} />
        </Routes>
      </main>
    </BrowserRouter>
  );
}
