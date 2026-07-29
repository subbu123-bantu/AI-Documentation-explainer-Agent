import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../services/AuthContext";
import { useCrawl } from "../services/CrawlContext";

export default function Navbar() {
  const { user, logout } = useAuth();
  const { crawl } = useCrawl();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  const isCrawling = crawl.active && crawl.loading;

  return (
    <nav className="navbar">
      <div className="nav-brand">Doc Agent</div>
      <div className="nav-links">
        <NavLink to="/crawl" className={({ isActive }) => (isActive ? "active" : "")}>
          Crawl
          {isCrawling && <span className="crawl-badge" title={`Crawling: ${crawl.progress.current}/${crawl.progress.total}`} />}
        </NavLink>
        <NavLink to="/documents" className={({ isActive }) => (isActive ? "active" : "")}>
          Documents
        </NavLink>
        <NavLink to="/ask" className={({ isActive }) => (isActive ? "active" : "")}>
          Ask
        </NavLink>
      </div>
      <div className="nav-right">
        {isCrawling && (
          <span className="nav-crawl-indicator" title={`${crawl.progress.current}/${crawl.progress.total} files`}>
            Crawling...
          </span>
        )}
        <span className="nav-user">{user?.username}</span>
        <button type="button" className="btn logout-btn" onClick={handleLogout}>
          Logout
        </button>
      </div>
    </nav>
  );
}
