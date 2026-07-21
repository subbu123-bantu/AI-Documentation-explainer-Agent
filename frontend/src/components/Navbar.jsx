import { NavLink } from "react-router-dom";

export default function Navbar() {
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
    </nav>
  );
}
