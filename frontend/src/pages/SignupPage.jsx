import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { catalogApi } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function SignupPage() {
  const { signup } = useAuth();
  const navigate = useNavigate();

  const [observatories, setObservatories] = useState([]);
  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    confirmPassword: "",
    full_name: "",
    affiliation: "",
    specialization: "",
    home_observatory_id: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    catalogApi.getObservatories().then(setObservatories).catch(() => {});
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    if (form.password !== form.confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await signup({
        username: form.username.trim(),
        email: form.email.trim(),
        password: form.password,
        full_name: form.full_name.trim() || undefined,
        affiliation: form.affiliation.trim() || undefined,
        specialization: form.specialization.trim() || undefined,
        home_observatory_id: form.home_observatory_id ? Number(form.home_observatory_id) : undefined,
      });
      navigate("/profile", { replace: true });
    } catch (err) {
      setError(err.message || "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="container">
      <div className="auth-wrapper" style={{ maxWidth: 560 }}>
        <div className="card">
          <h1 className="card-title" style={{ fontSize: "1.45rem" }}>
            Create Astronomer Account
          </h1>
          <p className="card-subtitle">
            Sign up to create your User account and 1:1 Astronomer Profile, receive JWT tokens, and log deep-space observations.
          </p>

          {error && <div className="alert alert-error">{error}</div>}

          <form className="form-stack" onSubmit={handleSubmit}>
            <div className="form-row">
              <div className="field">
                <label htmlFor="su-username">Username *</label>
                <input
                  id="su-username"
                  type="text"
                  required
                  minLength={3}
                  maxLength={64}
                  value={form.username}
                  onChange={(e) => setForm((f) => ({ ...f, username: e.target.value }))}
                  placeholder="nova_observer"
                />
              </div>
              <div className="field">
                <label htmlFor="su-email">Email *</label>
                <input
                  id="su-email"
                  type="email"
                  required
                  value={form.email}
                  onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
                  placeholder="nova@celestial.org"
                />
              </div>
            </div>

            <div className="form-row">
              <div className="field">
                <label htmlFor="su-pw">Password * (min 8 chars, letter + digit)</label>
                <input
                  id="su-pw"
                  type="password"
                  required
                  minLength={8}
                  value={form.password}
                  onChange={(e) => setForm((f) => ({ ...f, password: e.target.value }))}
                  placeholder="Cosmos2026!"
                />
              </div>
              <div className="field">
                <label htmlFor="su-pw2">Confirm Password *</label>
                <input
                  id="su-pw2"
                  type="password"
                  required
                  minLength={8}
                  value={form.confirmPassword}
                  onChange={(e) => setForm((f) => ({ ...f, confirmPassword: e.target.value }))}
                  placeholder="Repeat password"
                />
              </div>
            </div>

            <hr className="divider" />
            <div className="kv-label">1:1 Astronomer Profile (Optional)</div>

            <div className="form-row">
              <div className="field">
                <label htmlFor="su-name">Full Name</label>
                <input
                  id="su-name"
                  type="text"
                  value={form.full_name}
                  onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))}
                  placeholder="Dr. Nova Alimova"
                />
              </div>
              <div className="field">
                <label htmlFor="su-aff">Affiliation</label>
                <input
                  id="su-aff"
                  type="text"
                  value={form.affiliation}
                  onChange={(e) => setForm((f) => ({ ...f, affiliation: e.target.value }))}
                  placeholder="KBTU Observatory Lab"
                />
              </div>
            </div>

            <div className="form-row">
              <div className="field">
                <label htmlFor="su-spec">Specialization</label>
                <input
                  id="su-spec"
                  type="text"
                  value={form.specialization}
                  onChange={(e) => setForm((f) => ({ ...f, specialization: e.target.value }))}
                  placeholder="Exoplanet Spectroscopy"
                />
              </div>
              <div className="field">
                <label htmlFor="su-obs">Home Observatory</label>
                <select
                  id="su-obs"
                  value={form.home_observatory_id}
                  onChange={(e) => setForm((f) => ({ ...f, home_observatory_id: e.target.value }))}
                >
                  <option value="">None selected</option>
                  {observatories.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.code} — {o.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting && <span className="spinner-sm" />}
              {submitting ? "Creating account..." : "Create Account & Sign In"}
            </button>
          </form>

          <p className="auth-footer">
            Already registered? <Link to="/login">Sign in</Link>
          </p>
        </div>
      </div>
    </main>
  );
}
