import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { buildImageUrl, catalogApi } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function ExplorePage() {
  const { isAuthenticated } = useAuth();

  const [stats, setStats] = useState(null);
  const [categories, setCategories] = useState([]);
  const [observatories, setObservatories] = useState([]);
  const [tags, setTags] = useState([]);
  const [pageData, setPageData] = useState({ items: [], total: 0 });

  const [filters, setFilters] = useState({ category: "", observatory_id: "", tag_id: "" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    let active = true;
    async function loadMeta() {
      try {
        const [st, cats, obs, tg] = await Promise.all([
          catalogApi.getStats(),
          catalogApi.getCategories(),
          catalogApi.getObservatories(),
          catalogApi.getTags(),
        ]);
        if (!active) return;
        setStats(st);
        setCategories(cats);
        setObservatories(obs);
        setTags(tg);
      } catch (err) {
        if (active) setError(err.message || "Failed to load observatory metadata.");
      }
    }
    loadMeta();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    async function loadObservations() {
      setLoading(true);
      setError("");
      try {
        const data = await catalogApi.getClassifications({
          limit: 24,
          category: filters.category || undefined,
          observatory_id: filters.observatory_id || undefined,
          tag_id: filters.tag_id || undefined,
        });
        if (active) setPageData(data);
      } catch (err) {
        if (active) setError(err.message || "Failed to load observations.");
      } finally {
        if (active) setLoading(false);
      }
    }
    loadObservations();
    return () => {
      active = false;
    };
  }, [filters]);

  async function openDetail(id) {
    setSelectedId(id);
    setDetail(null);
    setDetailLoading(true);
    try {
      const data = await catalogApi.getClassification(id);
      setDetail(data);
    } catch (err) {
      setError(err.message || "Could not load observation details.");
      setSelectedId(null);
    } finally {
      setDetailLoading(false);
    }
  }

  return (
    <main className="container">
      <div className="page-header">
        <div>
          <h1>Deep-Space Observatory Archive</h1>
          <p>
            Public astronomical catalog powered by FastAPI, PostgreSQL, and JWT-secured workflows.
            Browse observations, 1:N observatories &amp; peer-review notes, and M:N scientific tags.
          </p>
        </div>
        <div className="badge-row">
          {isAuthenticated ? (
            <Link to="/workbench" className="btn btn-primary">
              Open Workbench
            </Link>
          ) : (
            <Link to="/login" className="btn btn-primary">
              Sign In to Classify &amp; Manage
            </Link>
          )}
        </div>
      </div>

      {stats && (
        <section className="stats-strip" aria-label="Observatory Statistics">
          <div className="stat-tile">
            <div className="stat-label">Observations</div>
            <div className="stat-value">{stats.total}</div>
          </div>
          <div className="stat-tile">
            <div className="stat-label">Observatories</div>
            <div className="stat-value">{stats.total_observatories}</div>
          </div>
          <div className="stat-tile">
            <div className="stat-label">Scientific Tags</div>
            <div className="stat-value">{stats.total_tags}</div>
          </div>
          <div className="stat-tile">
            <div className="stat-label">Peer Notes</div>
            <div className="stat-value">{stats.total_notes}</div>
          </div>
          <div className="stat-tile">
            <div className="stat-label">Astronomers</div>
            <div className="stat-value">{stats.total_users}</div>
          </div>
        </section>
      )}

      <section className="filter-bar" aria-label="Filter observations">
        <div className="field">
          <label htmlFor="filter-cat">Category (1:N)</label>
          <select
            id="filter-cat"
            value={filters.category}
            onChange={(e) => setFilters((f) => ({ ...f, category: e.target.value }))}
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.slug} value={c.slug}>
                {c.label} ({c.classification_count})
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="filter-obs">Observatory (1:N)</label>
          <select
            id="filter-obs"
            value={filters.observatory_id}
            onChange={(e) => setFilters((f) => ({ ...f, observatory_id: e.target.value }))}
          >
            <option value="">All observatories</option>
            {observatories.map((o) => (
              <option key={o.id} value={o.id}>
                {o.code} — {o.name} ({o.classification_count})
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="filter-tag">Tag (M:N)</label>
          <select
            id="filter-tag"
            value={filters.tag_id}
            onChange={(e) => setFilters((f) => ({ ...f, tag_id: e.target.value }))}
          >
            <option value="">All tags</option>
            {tags.map((t) => (
              <option key={t.id} value={t.id}>
                #{t.slug} — {t.name} ({t.classification_count})
              </option>
            ))}
          </select>
        </div>

        {(filters.category || filters.observatory_id || filters.tag_id) && (
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => setFilters({ category: "", observatory_id: "", tag_id: "" })}
          >
            Reset
          </button>
        )}
      </section>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="page-center">
          <div className="spinner-lg" />
          <p className="muted">Loading astronomical archive...</p>
        </div>
      ) : pageData.items.length === 0 ? (
        <div className="card">
          <p className="muted">No observations match the selected filters.</p>
        </div>
      ) : (
        <section className="grid-3">
          {pageData.items.map((item) => (
            <article key={item.id} className="obs-card">
              <div className="obs-card-thumb">
                <img src={buildImageUrl(item.image_url)} alt={item.object_name || item.original_name} loading="lazy" />
                <span className="conf-pill">{(item.confidence * 100).toFixed(1)}%</span>
              </div>
              <div className="obs-card-body">
                <div className="badge-row">
                  <span className="badge">{item.category_label}</span>
                  {item.observatory && <span className="badge badge-obs">{item.observatory.code}</span>}
                </div>
                <h2 className="obs-card-title">{item.object_name || item.original_name}</h2>
                <p className="obs-card-desc">{item.description || "No scientific description recorded yet."}</p>

                {item.tags && item.tags.length > 0 && (
                  <div className="badge-row">
                    {item.tags.map((t) => (
                      <span key={t.id} className="tag-pill">
                        <span className="tag-dot" style={{ backgroundColor: t.color }} />
                        {t.name}
                      </span>
                    ))}
                  </div>
                )}

                <div className="obs-card-footer">
                  <span>
                    {item.notes_count} {item.notes_count === 1 ? "note" : "notes"}
                    {item.created_by_username ? ` · @${item.created_by_username}` : ""}
                  </span>
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => openDetail(item.id)}>
                    Inspect
                  </button>
                </div>
              </div>
            </article>
          ))}
        </section>
      )}

      {selectedId !== null && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" onClick={() => setSelectedId(null)}>
          <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <h2 className="card-title">{detail ? detail.object_name || detail.original_name : "Loading..."}</h2>
                {detail && (
                  <div className="badge-row">
                    <span className="badge">{detail.category_label}</span>
                    {detail.observatory && (
                      <span className="badge badge-obs">
                        {detail.observatory.code} — {detail.observatory.name}
                      </span>
                    )}
                    <span className="badge">Confidence {(detail.confidence * 100).toFixed(1)}%</span>
                  </div>
                )}
              </div>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setSelectedId(null)}>
                Close
              </button>
            </div>

            {detailLoading || !detail ? (
              <div className="page-center" style={{ minHeight: 160 }}>
                <div className="spinner-lg" />
              </div>
            ) : (
              <div className="form-stack">
                <p style={{ margin: 0, lineHeight: 1.55 }}>{detail.description || "No description provided."}</p>
                {detail.fun_fact && (
                  <div className="alert alert-info" style={{ marginBottom: 0 }}>
                    <strong>Astrophysics note:</strong> {detail.fun_fact}
                  </div>
                )}

                {detail.visual_features?.length > 0 && (
                  <div>
                    <div className="kv-label" style={{ marginBottom: 6 }}>
                      Visual Features
                    </div>
                    <div className="badge-row">
                      {detail.visual_features.map((feat, i) => (
                        <span key={i} className="tag-pill">
                          {feat}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {detail.tags?.length > 0 && (
                  <div>
                    <div className="kv-label" style={{ marginBottom: 6 }}>
                      Scientific Tags (M:N)
                    </div>
                    <div className="badge-row">
                      {detail.tags.map((t) => (
                        <span key={t.id} className="tag-pill">
                          <span className="tag-dot" style={{ backgroundColor: t.color }} />
                          {t.name}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                <hr className="divider" />
                <div>
                  <div className="kv-label" style={{ marginBottom: 8 }}>
                    Peer-Review Notes ({detail.notes?.length || 0})
                  </div>
                  {detail.notes?.length === 0 ? (
                    <p className="muted small">No peer-review notes yet.</p>
                  ) : (
                    <div className="item-list">
                      {detail.notes.map((n) => (
                        <div key={n.id} className="item-row">
                          <div style={{ flex: 1 }}>
                            <div className="badge-row" style={{ marginBottom: 4 }}>
                              <strong>{n.author_name}</strong>
                              <span className="badge">{n.note_type}</span>
                              {n.is_verified && <span className="badge badge-verified">Verified</span>}
                            </div>
                            <p style={{ margin: 0, fontSize: "0.86rem" }}>{n.content}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {isAuthenticated && (
                  <div style={{ display: "flex", justifyContent: "flex-end" }}>
                    <Link to="/workbench" className="btn btn-secondary btn-sm">
                      Manage in Workbench
                    </Link>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </main>
  );
}
