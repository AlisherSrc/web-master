import { useEffect, useMemo, useState } from "react";
import { catalogApi, decodeJwtPayload } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function ProfilePage() {
  const { user, tokens, updateUsername, updateProfile, changePassword, refreshSession, logout } = useAuth();

  const [observatories, setObservatories] = useState([]);

  // Username form state
  const [newUsername, setNewUsername] = useState(user?.username || "");
  const [usernameLoading, setUsernameLoading] = useState(false);
  const [usernameError, setUsernameError] = useState("");
  const [usernameSuccess, setUsernameSuccess] = useState("");

  // 1:1 Profile form state
  const [profileForm, setProfileForm] = useState({
    email: user?.email || "",
    full_name: user?.profile?.full_name || "",
    affiliation: user?.profile?.affiliation || "",
    specialization: user?.profile?.specialization || "",
    bio: user?.profile?.bio || "",
    home_observatory_id: user?.profile?.home_observatory_id ? String(user.profile.home_observatory_id) : "",
    orcid: user?.profile?.orcid || "",
  });
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileError, setProfileError] = useState("");
  const [profileSuccess, setProfileSuccess] = useState("");

  // Change password form state
  const [pwForm, setPwForm] = useState({
    current_password: "",
    new_password: "",
    confirm_password: "",
  });
  const [pwLoading, setPwLoading] = useState(false);
  const [pwError, setPwError] = useState("");
  const [pwSuccess, setPwSuccess] = useState("");

  // JWT session state
  const [refreshLoading, setRefreshLoading] = useState(false);
  const [refreshMsg, setRefreshMsg] = useState("");
  const [refreshErr, setRefreshErr] = useState("");

  useEffect(() => {
    catalogApi.getObservatories().then(setObservatories).catch(() => {});
  }, []);

  useEffect(() => {
    if (!user) return;
    setNewUsername(user.username || "");
    setProfileForm({
      email: user.email || "",
      full_name: user.profile?.full_name || "",
      affiliation: user.profile?.affiliation || "",
      specialization: user.profile?.specialization || "",
      bio: user.profile?.bio || "",
      home_observatory_id: user.profile?.home_observatory_id ? String(user.profile.home_observatory_id) : "",
      orcid: user.profile?.orcid || "",
    });
  }, [user]);

  const jwtClaims = useMemo(() => decodeJwtPayload(tokens.accessToken), [tokens.accessToken]);

  async function handleUsernameSubmit(e) {
    e.preventDefault();
    setUsernameError("");
    setUsernameSuccess("");
    setUsernameLoading(true);
    try {
      const updated = await updateUsername(newUsername.trim());
      setUsernameSuccess(`Username updated to @${updated.username}. A fresh JWT token has been issued.`);
    } catch (err) {
      setUsernameError(err.message || "Could not update username.");
    } finally {
      setUsernameLoading(false);
    }
  }

  async function handleProfileSubmit(e) {
    e.preventDefault();
    setProfileError("");
    setProfileSuccess("");
    setProfileLoading(true);
    try {
      await updateProfile({
        email: profileForm.email.trim(),
        full_name: profileForm.full_name.trim() || null,
        affiliation: profileForm.affiliation.trim() || null,
        specialization: profileForm.specialization.trim() || null,
        bio: profileForm.bio.trim() || null,
        home_observatory_id: profileForm.home_observatory_id ? Number(profileForm.home_observatory_id) : null,
        orcid: profileForm.orcid.trim() || null,
      });
      setProfileSuccess("Astronomer profile saved successfully.");
    } catch (err) {
      setProfileError(err.message || "Could not save profile.");
    } finally {
      setProfileLoading(false);
    }
  }

  async function handlePasswordSubmit(e) {
    e.preventDefault();
    setPwError("");
    setPwSuccess("");

    if (pwForm.new_password !== pwForm.confirm_password) {
      setPwError("New password and confirmation do not match.");
      return;
    }

    setPwLoading(true);
    try {
      const res = await changePassword({
        current_password: pwForm.current_password,
        new_password: pwForm.new_password,
      });
      setPwSuccess(res.detail || "Password updated successfully.");
      setPwForm({ current_password: "", new_password: "", confirm_password: "" });
    } catch (err) {
      setPwError(err.message || "Password change failed.");
    } finally {
      setPwLoading(false);
    }
  }

  async function handleRefreshToken() {
    setRefreshErr("");
    setRefreshMsg("");
    setRefreshLoading(true);
    try {
      await refreshSession();
      setRefreshMsg("JWT access & refresh tokens rotated successfully.");
    } catch (err) {
      setRefreshErr(err.message || "Failed to refresh JWT session.");
    } finally {
      setRefreshLoading(false);
    }
  }

  if (!user) return null;

  return (
    <main className="container">
      <div className="page-header">
        <div>
          <h1>Astronomer Profile</h1>
          <p>
            Protected route displaying your current account, 1:1 Astronomer Profile, username settings, password management, and JWT session.
          </p>
        </div>
        <button type="button" className="btn btn-danger btn-sm" onClick={logout}>
          Sign Out
        </button>
      </div>

      {/* Current User Information Summary */}
      <section className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="badge-row" style={{ marginBottom: "0.9rem" }}>
          <span className="avatar-dot" style={{ width: 40, height: 40, fontSize: "0.95rem" }}>
            {user.username.slice(0, 2).toUpperCase()}
          </span>
          <div>
            <h2 className="card-title" style={{ marginBottom: 2 }}>
              {user.profile?.full_name || user.username}
            </h2>
            <div className="small muted">
              @{user.username} · {user.email}
            </div>
          </div>
          {user.profile?.home_observatory && (
            <span className="badge badge-obs" style={{ marginLeft: "auto" }}>
              Home Observatory: {user.profile.home_observatory.code} ({user.profile.home_observatory.name})
            </span>
          )}
        </div>

        <div className="kv-grid">
          <div className="kv-box">
            <div className="kv-label">User ID</div>
            <div className="kv-val mono">#{user.id}</div>
          </div>
          <div className="kv-box">
            <div className="kv-label">Username</div>
            <div className="kv-val">@{user.username}</div>
          </div>
          <div className="kv-box">
            <div className="kv-label">Affiliation</div>
            <div className="kv-val">{user.profile?.affiliation || "—"}</div>
          </div>
          <div className="kv-box">
            <div className="kv-label">Specialization</div>
            <div className="kv-val">{user.profile?.specialization || "—"}</div>
          </div>
          <div className="kv-box">
            <div className="kv-label">Observations Logged</div>
            <div className="kv-val">{user.classifications_count}</div>
          </div>
          <div className="kv-box">
            <div className="kv-label">Peer Notes Authored</div>
            <div className="kv-val">{user.notes_count}</div>
          </div>
          <div className="kv-box">
            <div className="kv-label">Member Since</div>
            <div className="kv-val">{new Date(user.created_at).toLocaleDateString()}</div>
          </div>
        </div>
      </section>

      <div className="grid-2">
        {/* Update Username */}
        <section className="card">
          <h2 className="card-title">Update Username</h2>
          <p className="card-subtitle">Change your unique handle via PATCH /api/auth/me/username.</p>

          {usernameError && <div className="alert alert-error">{usernameError}</div>}
          {usernameSuccess && <div className="alert alert-success">{usernameSuccess}</div>}

          <form className="form-stack" onSubmit={handleUsernameSubmit}>
            <div className="field">
              <label htmlFor="upd-username">New Username</label>
              <input
                id="upd-username"
                type="text"
                required
                minLength={3}
                maxLength={64}
                value={newUsername}
                onChange={(e) => setNewUsername(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={usernameLoading}>
              {usernameLoading && <span className="spinner-sm" />}
              {usernameLoading ? "Updating..." : "Update Username"}
            </button>
          </form>
        </section>

        {/* Change Password */}
        <section className="card">
          <h2 className="card-title">Change Password</h2>
          <p className="card-subtitle">Verify your current password and set a new hashed credential.</p>

          {pwError && <div className="alert alert-error">{pwError}</div>}
          {pwSuccess && <div className="alert alert-success">{pwSuccess}</div>}

          <form className="form-stack" onSubmit={handlePasswordSubmit}>
            <div className="field">
              <label htmlFor="pw-curr">Current Password</label>
              <input
                id="pw-curr"
                type="password"
                required
                value={pwForm.current_password}
                onChange={(e) => setPwForm((f) => ({ ...f, current_password: e.target.value }))}
              />
            </div>
            <div className="form-row">
              <div className="field">
                <label htmlFor="pw-new">New Password</label>
                <input
                  id="pw-new"
                  type="password"
                  required
                  minLength={8}
                  value={pwForm.new_password}
                  onChange={(e) => setPwForm((f) => ({ ...f, new_password: e.target.value }))}
                />
              </div>
              <div className="field">
                <label htmlFor="pw-conf">Confirm New Password</label>
                <input
                  id="pw-conf"
                  type="password"
                  required
                  minLength={8}
                  value={pwForm.confirm_password}
                  onChange={(e) => setPwForm((f) => ({ ...f, confirm_password: e.target.value }))}
                />
              </div>
            </div>
            <button type="submit" className="btn btn-primary" disabled={pwLoading}>
              {pwLoading && <span className="spinner-sm" />}
              {pwLoading ? "Updating password..." : "Change Password"}
            </button>
          </form>
        </section>

        {/* Edit 1:1 Astronomer Profile */}
        <section className="card">
          <h2 className="card-title">Edit 1:1 Astronomer Profile</h2>
          <p className="card-subtitle">
            Updates your one-to-one <span className="mono">astronomer_profiles</span> record and email.
          </p>

          {profileError && <div className="alert alert-error">{profileError}</div>}
          {profileSuccess && <div className="alert alert-success">{profileSuccess}</div>}

          <form className="form-stack" onSubmit={handleProfileSubmit}>
            <div className="form-row">
              <div className="field">
                <label htmlFor="prof-fullname">Full Name</label>
                <input
                  id="prof-fullname"
                  type="text"
                  value={profileForm.full_name}
                  onChange={(e) => setProfileForm((f) => ({ ...f, full_name: e.target.value }))}
                />
              </div>
              <div className="field">
                <label htmlFor="prof-email">Email</label>
                <input
                  id="prof-email"
                  type="email"
                  required
                  value={profileForm.email}
                  onChange={(e) => setProfileForm((f) => ({ ...f, email: e.target.value }))}
                />
              </div>
            </div>

            <div className="form-row">
              <div className="field">
                <label htmlFor="prof-aff">Affiliation</label>
                <input
                  id="prof-aff"
                  type="text"
                  value={profileForm.affiliation}
                  onChange={(e) => setProfileForm((f) => ({ ...f, affiliation: e.target.value }))}
                />
              </div>
              <div className="field">
                <label htmlFor="prof-spec">Specialization</label>
                <input
                  id="prof-spec"
                  type="text"
                  value={profileForm.specialization}
                  onChange={(e) => setProfileForm((f) => ({ ...f, specialization: e.target.value }))}
                />
              </div>
            </div>

            <div className="form-row">
              <div className="field">
                <label htmlFor="prof-obs">Home Observatory</label>
                <select
                  id="prof-obs"
                  value={profileForm.home_observatory_id}
                  onChange={(e) => setProfileForm((f) => ({ ...f, home_observatory_id: e.target.value }))}
                >
                  <option value="">None</option>
                  {observatories.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.code} — {o.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="prof-orcid">ORCID</label>
                <input
                  id="prof-orcid"
                  type="text"
                  value={profileForm.orcid}
                  onChange={(e) => setProfileForm((f) => ({ ...f, orcid: e.target.value }))}
                  placeholder="0000-0002-1825-0097"
                />
              </div>
            </div>

            <div className="field">
              <label htmlFor="prof-bio">Bio</label>
              <textarea
                id="prof-bio"
                value={profileForm.bio}
                onChange={(e) => setProfileForm((f) => ({ ...f, bio: e.target.value }))}
              />
            </div>

            <button type="submit" className="btn btn-primary" disabled={profileLoading}>
              {profileLoading && <span className="spinner-sm" />}
              {profileLoading ? "Saving..." : "Save Profile"}
            </button>
          </form>
        </section>

        {/* JWT Session Inspector */}
        <section className="card">
          <h2 className="card-title">Active JWT Session</h2>
          <p className="card-subtitle">
            Bearer access token attached automatically to all protected POST, PUT, PATCH, and DELETE calls.
          </p>

          {refreshErr && <div className="alert alert-error">{refreshErr}</div>}
          {refreshMsg && <div className="alert alert-success">{refreshMsg}</div>}

          <div className="kv-grid" style={{ marginBottom: "1rem" }}>
            <div className="kv-box">
              <div className="kv-label">Subject (sub)</div>
              <div className="kv-val mono">{jwtClaims?.sub || "—"}</div>
            </div>
            <div className="kv-box">
              <div className="kv-label">Token Type</div>
              <div className="kv-val mono">{jwtClaims?.type || "access"}</div>
            </div>
            <div className="kv-box">
              <div className="kv-label">Expires At</div>
              <div className="kv-val small">
                {jwtClaims?.exp ? new Date(jwtClaims.exp * 1000).toLocaleString() : "—"}
              </div>
            </div>
          </div>

          <div className="kv-box" style={{ marginBottom: "1rem" }}>
            <div className="kv-label">Access Token Preview</div>
            <div className="kv-val mono small" style={{ color: "#94a3b8" }}>
              {tokens.accessToken ? `${tokens.accessToken.slice(0, 48)}...` : "None"}
            </div>
          </div>

          <div className="badge-row">
            <button type="button" className="btn btn-secondary" onClick={handleRefreshToken} disabled={refreshLoading}>
              {refreshLoading && <span className="spinner-sm" />}
              {refreshLoading ? "Refreshing..." : "Refresh JWT Token"}
            </button>
            <button type="button" className="btn btn-ghost" onClick={logout}>
              Clear Session &amp; Sign Out
            </button>
          </div>
        </section>
      </div>
    </main>
  );
}
