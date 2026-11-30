import { useCallback, useEffect, useState } from "react";
import { catalogApi } from "../api/client";

export default function ObservatoriesPage() {
  const [tab, setTab] = useState("observatories");
  const [observatories, setObservatories] = useState([]);
  const [tags, setTags] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Observatory form
  const [obsForm, setObsForm] = useState({
    code: "",
    name: "",
    location: "",
    observatory_type: "ground",
    aperture_meters: "",
    description: "",
  });
  const [savingObs, setSavingObs] = useState(false);

  // Tag form
  const [tagForm, setTagForm] = useState({
    slug: "",
    name: "",
    color: "#38bdf8",
    description: "",
  });
  const [savingTag, setSavingTag] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [obs, tg] = await Promise.all([catalogApi.getObservatories(), catalogApi.getTags()]);
      setObservatories(obs);
      setTags(tg);
    } catch (err) {
      setError(err.message || "Failed to load observatories and tags.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleCreateObservatory(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSavingObs(true);
    try {
      const created = await catalogApi.createObservatory({
        code: obsForm.code.trim(),
        name: obsForm.name.trim(),
        location: obsForm.location.trim(),
        observatory_type: obsForm.observatory_type,
        aperture_meters: obsForm.aperture_meters ? Number(obsForm.aperture_meters) : null,
        description: obsForm.description.trim() || null,
      });
      setSuccess(`Created observatory ${created.code} — ${created.name}.`);
      setObsForm({ code: "", name: "", location: "", observatory_type: "ground", aperture_meters: "", description: "" });
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to create observatory.");
    } finally {
      setSavingObs(false);
    }
  }

  async function handleDeleteObservatory(obs) {
    setError("");
    setSuccess("");
    try {
      await catalogApi.deleteObservatory(obs.id);
      setSuccess(`Deleted observatory ${obs.code}.`);
      await loadData();
    } catch (err) {
      setError(err.message || "Could not delete observatory.");
    }
  }

  async function handleCreateTag(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSavingTag(true);
    try {
      const created = await catalogApi.createTag({
        slug: tagForm.slug.trim(),
        name: tagForm.name.trim(),
        color: tagForm.color,
        description: tagForm.description.trim() || null,
      });
      setSuccess(`Created scientific tag #${created.slug}.`);
      setTagForm({ slug: "", name: "", color: "#38bdf8", description: "" });
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to create tag.");
    } finally {
      setSavingTag(false);
    }
  }

  async function handleDeleteTag(tag) {
    setError("");
    setSuccess("");
    try {
      await catalogApi.deleteTag(tag.id);
      setSuccess(`Deleted tag #${tag.slug}.`);
      await loadData();
    } catch (err) {
      setError(err.message || "Could not delete tag.");
    }
  }

  return (
    <main className="container">
      <div className="page-header">
        <div>
          <h1>Observatories &amp; Scientific Tags</h1>
          <p>
            Protected CRUD management for 1:N Observatories and M:N Scientific Tags linked across deep-sky observations.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="tabs">
        <button
          type="button"
          className={`tab-btn ${tab === "observatories" ? "active" : ""}`}
          onClick={() => setTab("observatories")}
        >
          Observatories ({observatories.length})
        </button>
        <button
          type="button"
          className={`tab-btn ${tab === "tags" ? "active" : ""}`}
          onClick={() => setTab("tags")}
        >
          Scientific Tags ({tags.length})
        </button>
      </div>

      {loading ? (
        <div className="page-center">
          <div className="spinner-lg" />
        </div>
      ) : tab === "observatories" ? (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <section className="card">
            <h2 className="card-title">Register Observatory</h2>
            <p className="card-subtitle">Adds a new telescope or radio array via POST /api/observatories.</p>
            <form className="form-stack" onSubmit={handleCreateObservatory}>
              <div className="form-row">
                <div className="field">
                  <label htmlFor="obs-code">Code *</label>
                  <input
                    id="obs-code"
                    required
                    minLength={2}
                    maxLength={32}
                    value={obsForm.code}
                    onChange={(e) => setObsForm((f) => ({ ...f, code: e.target.value }))}
                    placeholder="GEMINI_N"
                  />
                </div>
                <div className="field">
                  <label htmlFor="obs-type">Type *</label>
                  <select
                    id="obs-type"
                    value={obsForm.observatory_type}
                    onChange={(e) => setObsForm((f) => ({ ...f, observatory_type: e.target.value }))}
                  >
                    <option value="space">space</option>
                    <option value="ground">ground</option>
                    <option value="radio">radio</option>
                    <option value="amateur">amateur</option>
                  </select>
                </div>
              </div>

              <div className="field">
                <label htmlFor="obs-name">Name *</label>
                <input
                  id="obs-name"
                  required
                  value={obsForm.name}
                  onChange={(e) => setObsForm((f) => ({ ...f, name: e.target.value }))}
                  placeholder="Gemini North Observatory"
                />
              </div>

              <div className="form-row">
                <div className="field">
                  <label htmlFor="obs-loc">Location *</label>
                  <input
                    id="obs-loc"
                    required
                    value={obsForm.location}
                    onChange={(e) => setObsForm((f) => ({ ...f, location: e.target.value }))}
                    placeholder="Mauna Kea, Hawaii, USA"
                  />
                </div>
                <div className="field">
                  <label htmlFor="obs-ap">Aperture (m)</label>
                  <input
                    id="obs-ap"
                    type="number"
                    step="0.01"
                    min="0.01"
                    value={obsForm.aperture_meters}
                    onChange={(e) => setObsForm((f) => ({ ...f, aperture_meters: e.target.value }))}
                    placeholder="8.10"
                  />
                </div>
              </div>

              <div className="field">
                <label htmlFor="obs-desc">Description</label>
                <textarea
                  id="obs-desc"
                  value={obsForm.description}
                  onChange={(e) => setObsForm((f) => ({ ...f, description: e.target.value }))}
                />
              </div>

              <button type="submit" className="btn btn-primary" disabled={savingObs}>
                {savingObs && <span className="spinner-sm" />}
                {savingObs ? "Registering..." : "Create Observatory"}
              </button>
            </form>
          </section>

          <section className="card">
            <h2 className="card-title">Registered Observatories</h2>
            <p className="card-subtitle">Deleting an observatory preserves linked observations with observatory_id = NULL.</p>
            <div className="item-list">
              {observatories.map((obs) => (
                <div key={obs.id} className="item-row">
                  <div style={{ flex: 1 }}>
                    <div className="badge-row" style={{ marginBottom: 4 }}>
                      <span className="badge badge-obs">{obs.code}</span>
                      <strong>{obs.name}</strong>
                      <span className="badge">{obs.observatory_type}</span>
                    </div>
                    <div className="small muted">
                      {obs.location}
                      {obs.aperture_meters ? ` · ${obs.aperture_meters}m aperture` : ""} · {obs.classification_count} observations
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => handleDeleteObservatory(obs)}
                  >
                    Delete
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      ) : (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <section className="card">
            <h2 className="card-title">Create Scientific Tag</h2>
            <p className="card-subtitle">Adds a reusable M:N tag via POST /api/tags.</p>
            <form className="form-stack" onSubmit={handleCreateTag}>
              <div className="form-row">
                <div className="field">
                  <label htmlFor="tag-slug">Slug *</label>
                  <input
                    id="tag-slug"
                    required
                    value={tagForm.slug}
                    onChange={(e) => setTagForm((f) => ({ ...f, slug: e.target.value }))}
                    placeholder="exoplanet-transit"
                  />
                </div>
                <div className="field">
                  <label htmlFor="tag-name">Display Name *</label>
                  <input
                    id="tag-name"
                    required
                    value={tagForm.name}
                    onChange={(e) => setTagForm((f) => ({ ...f, name: e.target.value }))}
                    placeholder="Exoplanet Transit"
                  />
                </div>
                <div className="field">
                  <label htmlFor="tag-color">Color</label>
                  <input
                    id="tag-color"
                    type="color"
                    style={{ height: 40, padding: 4 }}
                    value={tagForm.color}
                    onChange={(e) => setTagForm((f) => ({ ...f, color: e.target.value }))}
                  />
                </div>
              </div>

              <div className="field">
                <label htmlFor="tag-desc">Description</label>
                <textarea
                  id="tag-desc"
                  value={tagForm.description}
                  onChange={(e) => setTagForm((f) => ({ ...f, description: e.target.value }))}
                />
              </div>

              <button type="submit" className="btn btn-primary" disabled={savingTag}>
                {savingTag && <span className="spinner-sm" />}
                {savingTag ? "Creating..." : "Create Tag"}
              </button>
            </form>
          </section>

          <section className="card">
            <h2 className="card-title">All Scientific Tags</h2>
            <p className="card-subtitle">Many-to-Many tags linked through classification_tags.</p>
            <div className="item-list">
              {tags.map((t) => (
                <div key={t.id} className="item-row">
                  <div style={{ flex: 1 }}>
                    <div className="badge-row" style={{ marginBottom: 4 }}>
                      <span className="tag-pill">
                        <span className="tag-dot" style={{ backgroundColor: t.color }} />
                        {t.name}
                      </span>
                      <span className="mono small muted">#{t.slug}</span>
                      <span className="badge">{t.classification_count} linked</span>
                    </div>
                    {t.description && <div className="small muted">{t.description}</div>}
                  </div>
                  <button type="button" className="btn btn-danger btn-sm" onClick={() => handleDeleteTag(t)}>
                    Delete
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </main>
  );
}
