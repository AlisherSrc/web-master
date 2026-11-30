import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Navbar() {
  const { isAuthenticated, user, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/");
  }

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <Link to="/" className="brand">
          <span className="brand-orb" aria-hidden="true" />
          <span>
            <strong>Celestial</strong> Classifier
          </span>
        </Link>

        <nav className="nav-links" aria-label="Primary">
          <NavLink to="/" end className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Explore
          </NavLink>
          <NavLink to="/workbench" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Workbench {!isAuthenticated && <span className="lock-pill">JWT</span>}
          </NavLink>
          <NavLink to="/observatories" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Observatories &amp; Tags {!isAuthenticated && <span className="lock-pill">JWT</span>}
          </NavLink>
          <NavLink to="/profile" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Profile {!isAuthenticated && <span className="lock-pill">JWT</span>}
          </NavLink>
        </nav>

        <div className="nav-actions">
          {isAuthenticated && user ? (
            <>
              <Link to="/profile" className="user-chip" title="Open Astronomer Profile">
                <span className="avatar-dot">{user.username.slice(0, 2).toUpperCase()}</span>
                <span>@{user.username}</span>
              </Link>
              <button type="button" className="btn btn-ghost btn-sm" onClick={handleLogout}>
                Sign Out
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="btn btn-ghost btn-sm">
                Sign In
              </Link>
              <Link to="/signup" className="btn btn-primary btn-sm">
                Sign Up
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
