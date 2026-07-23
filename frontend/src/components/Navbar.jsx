import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../services/AuthContext";

export default function Navbar() {
  const { logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <nav className="navbar">
      <div className="nav-brand">Doc Agent</div>
      <div className="nav-links">
        <NavLink to="/crawl" className={({ isActive }) => (isActive ? "active" : "")}>
          Crawl
        </NavLink>
        <NavLink to="/documents" className={({ isActive }) => (isActive ? "active" : "")}>
          Documents
        </NavLink>
        <NavLink to="/ask" className={({ isActive }) => (isActive ? "active" : "")}>
          Ask
        </NavLink>
      </div>
      <button className="btn logout-btn" onClick={handleLogout}>
        Logout
      </button>
    </nav>
  );
}
