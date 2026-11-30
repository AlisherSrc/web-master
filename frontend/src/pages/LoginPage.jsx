import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from?.pathname || "/profile";

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login({ username: username.trim(), password });
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(err.message || "Sign in failed. Please check your credentials.");
    } finally {
      setSubmitting(false);
    }
  }

  function fillDemo() {
    setUsername("astronomer");
    setPassword("StarGazer2026!");
    setError("");
  }

  return (
    <main className="container">
      <div className="auth-wrapper">
        <div className="card">
          <h1 className="card-title" style={{ fontSize: "1.45rem" }}>
            Sign In to Celestial Classifier
          </h1>
          <p className="card-subtitle">
            Authenticate with JWT to access your Astronomer Profile, Observation Workbench, and CRUD controls.
          </p>

          {location.state?.from && (
            <div className="alert alert-info">
              Please sign in to access <strong>{location.state.from.pathname}</strong>.
            </div>
          )}

          {error && <div className="alert alert-error">{error}</div>}

          <form className="form-stack" onSubmit={handleSubmit}>
            <div className="field">
              <label htmlFor="login-username">Username or Email</label>
              <input
                id="login-username"
                type="text"
                autoComplete="username"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="astronomer or astronomer@celestial.org"
              />
            </div>

            <div className="field">
              <label htmlFor="login-password">Password</label>
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
              />
            </div>

            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting && <span className="spinner-sm" />}
              {submitting ? "Authenticating..." : "Sign In"}
            </button>
          </form>

          <hr className="divider" />

          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.75rem", flexWrap: "wrap" }}>
            <div className="small muted">
              Demo account: <span className="mono">astronomer</span> / <span className="mono">StarGazer2026!</span>
            </div>
            <button type="button" className="btn btn-secondary btn-sm" onClick={fillDemo}>
              Use Demo Credentials
            </button>
          </div>

          <p className="auth-footer">
            New observer? <Link to="/signup">Create an astronomer account</Link>
          </p>
        </div>
      </div>
    </main>
  );
}
