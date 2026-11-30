import { useCallback, useEffect, useState } from "react";
import { buildImageUrl, catalogApi } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function WorkbenchPage() {
  const { reloadMe } = useAuth();

  const [categories, setCategories] = useState([]);
  const [observatories, setObservatories] = useState([]);
  const [tags, setTags] = useState([]);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [globalError, setGlobalError] = useState("");
  const [globalSuccess, setGlobalSuccess] = useState("");

  // Create mode tab: "upload" | "manual"
  const [createTab, setCreateTab] = useState("upload");

  // Upload form
  const [file, setFile] = useState(null);
  const [uploadObsId, setUploadObsId] = useState("");
  const [uploadTagIds, setUploadTagIds] = useState([]);
  const [uploading, setUploading] = useState(false);

  // Manual observation form
  const [manualForm, setManualForm] = useState({
    category: "galaxy",
    observatory_id: "",
    object_name: "",
    confidence: "0.95",
    description: "",
    visual_features: "",
    fun_fact: "",
    tag_ids: [],
  });
  const [creatingManual, setCreatingManual] = useState(false);

  // Selected observation for editing, M:N tags, and 1:N notes
  const [selectedId, setSelectedId] = useState(null);
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [editForm, setEditForm] = useState({
    category: "",
    observatory_id: "",
    object_name: "",
    confidence: "0.95",
    description: "",
  });
  const [savingEdit, setSavingEdit] = useState(false);

  // Note form
  const [noteForm, setNoteForm] = useState({
    note_type: "verification",
    content: "",
    is_verified: false,
  });
  const [savingNote, setSavingNote] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setGlobalError("");
    try {
      const [cats, obs, tg, page] = await Promise.all([
        catalogApi.getCategories(),
        catalogApi.getObservatories(),
        catalogApi.getTags(),
        catalogApi.getClassifications({ limit: 50 }),
      ]);
      setCategories(cats);
      setObservatories(obs);
      setTags(tg);
      setItems(page.items);
    } catch (err) {
      setGlobalError(err.message || "Failed to load workbench data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const loadDetail = useCallback(async (id) => {
    setSelectedId(id);
    setDetailLoading(true);
    try {
      const detail = await catalogApi.getClassification(id);
      setSelectedDetail(detail);
      setEditForm({
        category: detail.category,
        observatory_id: detail.observatory_id ? String(detail.observatory_id) : "",
        object_name: detail.object_name || "",
        confidence: String(detail.confidence),
        description: detail.description || "",
      });
    } catch (err) {
      setGlobalError(err.message || "Could not load observation detail.");
    } finally {
      setDetailLoading(false);
    }
  }, []);

  function toggleTagInList(list, id) {
    return list.includes(id) ? list.filter((x) => x !== id) : [...list, id];
  }

  async function handleUploadSubmit(e) {
    e.preventDefault();
    setGlobalError("");
    setGlobalSuccess("");
    if (!file) {
      setGlobalError("Please select a JPEG, PNG, or WEBP image file first.");
      return;
    }

    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (uploadObsId) fd.append("observatory_id", uploadObsId);
      if (uploadTagIds.length > 0) fd.append("tag_ids", uploadTagIds.join(","));

      const created = await catalogApi.uploadClassification(fd);
      setGlobalSuccess(`Classified "${created.object_name || created.original_name}" as ${created.category_label} (${(created.confidence * 100).toFixed(1)}%).`);
      setFile(null);
      setUploadTagIds([]);
      await Promise.all([loadAll(), reloadMe()]);
      await loadDetail(created.id);
    } catch (err) {
      setGlobalError(err.message || "Image classification failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleManualSubmit(e) {
    e.preventDefault();
    setGlobalError("");
    setGlobalSuccess("");
    setCreatingManual(true);
    try {
      const features = manualForm.visual_features
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const created = await catalogApi.createClassification({
        category: manualForm.category,
        observatory_id: manualForm.observatory_id ? Number(manualForm.observatory_id) : null,
        object_name: manualForm.object_name.trim() || null,
        confidence: Number(manualForm.confidence),
        description: manualForm.description.trim() || null,
        fun_fact: manualForm.fun_fact.trim() || null,
        visual_features: features,
        tag_ids: manualForm.tag_ids,
      });
      setGlobalSuccess(`Logged observation #${created.id}: "${created.object_name || created.category_label}".`);
      setManualForm({
        category: "galaxy",
        observatory_id: "",
        object_name: "",
        confidence: "0.95",
        description: "",
        visual_features: "",
        fun_fact: "",
        tag_ids: [],
      });
      await Promise.all([loadAll(), reloadMe()]);
      await loadDetail(created.id);
    } catch (err) {
      setGlobalError(err.message || "Failed to log manual observation.");
    } finally {
      setCreatingManual(false);
    }
  }

  async function handleSaveEdit(e) {
    e.preventDefault();
    if (!selectedDetail) return;
    setGlobalError("");
    setGlobalSuccess("");
    setSavingEdit(true);
    try {
      await catalogApi.updateClassification(selectedDetail.id, {
        category: editForm.category,
        observatory_id: editForm.observatory_id ? Number(editForm.observatory_id) : null,
        object_name: editForm.object_name.trim() || null,
        confidence: Number(editForm.confidence),
        description: editForm.description.trim() || null,
      });
      setGlobalSuccess(`Observation #${selectedDetail.id} updated.`);
      await Promise.all([loadAll(), loadDetail(selectedDetail.id)]);
    } catch (err) {
      setGlobalError(err.message || "Update failed.");
    } finally {
      setSavingEdit(false);
    }
  }

  async function handleToggleDetailTag(tagId) {
    if (!selectedDetail) return;
    setGlobalError("");
    const hasTag = selectedDetail.tags.some((t) => t.id === tagId);
    try {
      if (hasTag) {
        await catalogApi.detachTag(selectedDetail.id, tagId);
      } else {
        await catalogApi.attachTag(selectedDetail.id, tagId);
      }
      await Promise.all([loadAll(), loadDetail(selectedDetail.id)]);
    } catch (err) {
      setGlobalError(err.message || "Could not update M:N tag assignment.");
    }
  }

  async function handleDeleteObservation(id) {
    setGlobalError("");
    setGlobalSuccess("");
    try {
      await catalogApi.deleteClassification(id);
      setGlobalSuccess(`Deleted observation #${id}.`);
      if (selectedId === id) {
        setSelectedId(null);
        setSelectedDetail(null);
      }
      await Promise.all([loadAll(), reloadMe()]);
    } catch (err) {
      setGlobalError(err.message || "Delete failed.");
    }
  }

  async function handleAddNote(e) {
    e.preventDefault();
    if (!selectedDetail) return;
    setGlobalError("");
    setGlobalSuccess("");
    setSavingNote(true);
    try {
      await catalogApi.createNote(selectedDetail.id, {
        note_type: noteForm.note_type,
        content: noteForm.content.trim(),
        is_verified: noteForm.is_verified,
      });
      setNoteForm({ note_type: "verification", content: "", is_verified: false });
      setGlobalSuccess("Peer-review note added.");
      await Promise.all([loadAll(), loadDetail(selectedDetail.id), reloadMe()]);
    } catch (err) {
      setGlobalError(err.message || "Could not add note.");
    } finally {
      setSavingNote(false);
    }
  }

  async function handleToggleVerifyNote(note) {
    setGlobalError("");
    try {
      await catalogApi.updateNote(note.id, { is_verified: !note.is_verified });
      await loadDetail(selectedDetail.id);
    } catch (err) {
      setGlobalError(err.message || "Could not update note.");
    }
  }

  async function handleDeleteNote(noteId) {
    setGlobalError("");
    try {
      await catalogApi.deleteNote(noteId);
      await Promise.all([loadAll(), loadDetail(selectedDetail.id), reloadMe()]);
    } catch (err) {
      setGlobalError(err.message || "Could not delete note.");
    }
  }

  return (
    <main className="container">
      <div className="page-header">
        <div>
          <h1>Observation Workbench</h1>
          <p>
            Protected JWT workspace for uploading &amp; classifying astronomical images, creating manual entries,
            updating/deleting records, managing M:N scientific tags, and authoring 1:N peer-review notes.
          </p>
        </div>
      </div>

      {globalError && <div className="alert alert-error">{globalError}</div>}
      {globalSuccess && <div className="alert alert-success">{globalSuccess}</div>}

      {/* Create Observation Card */}
      <section className="card" style={{ marginBottom: "1.4rem" }}>
        <div className="tabs" role="tablist">
          <button
            type="button"
            className={`tab-btn ${createTab === "upload" ? "active" : ""}`}
            onClick={() => setCreateTab("upload")}
          >
            AI Image Upload (POST /api/classify)
          </button>
          <button
            type="button"
            className={`tab-btn ${createTab === "manual" ? "active" : ""}`}
            onClick={() => setCreateTab("manual")}
          >
            Manual JSON Entry (POST /api/classifications)
          </button>
        </div>

        {createTab === "upload" ? (
          <form className="form-stack" onSubmit={handleUploadSubmit}>
            <div className="form-row">
              <div className="field">
                <label htmlFor="wb-file">Astronomical Image (JPEG, PNG, WEBP) *</label>
                <input
                  id="wb-file"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
              </div>
              <div className="field">
                <label htmlFor="wb-up-obs">Observatory (1:N)</label>
                <select id="wb-up-obs" value={uploadObsId} onChange={(e) => setUploadObsId(e.target.value)}>
                  <option value="">Unspecified</option>
                  {observatories.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.code} — {o.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="field">
              <label>Scientific Tags (M:N)</label>
              <div className="badge-row">
                {tags.map((t) => {
                  const selected = uploadTagIds.includes(t.id);
                  return (
                    <button
                      type="button"
                      key={t.id}
                      className={`tag-pill selectable ${selected ? "selected" : ""}`}
                      onClick={() => setUploadTagIds((prev) => toggleTagInList(prev, t.id))}
                    >
                      <span className="tag-dot" style={{ backgroundColor: t.color }} />
                      {t.name}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <button type="submit" className="btn btn-primary" disabled={uploading}>
                {uploading && <span className="spinner-sm" />}
                {uploading ? "Classifying image..." : "Upload & Classify"}
              </button>
            </div>
          </form>
        ) : (
          <form className="form-stack" onSubmit={handleManualSubmit}>
            <div className="form-row">
              <div className="field">
                <label htmlFor="man-obj">Object Name *</label>
                <input
                  id="man-obj"
                  type="text"
                  required
                  value={manualForm.object_name}
                  onChange={(e) => setManualForm((f) => ({ ...f, object_name: e.target.value }))}
                  placeholder="Sombrero Galaxy (M104)"
                />
              </div>
              <div className="field">
                <label htmlFor="man-cat">Category (1:N) *</label>
                <select
                  id="man-cat"
                  value={manualForm.category}
                  onChange={(e) => setManualForm((f) => ({ ...f, category: e.target.value }))}
                >
                  {categories.map((c) => (
                    <option key={c.slug} value={c.slug}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="man-obs">Observatory (1:N)</label>
                <select
                  id="man-obs"
                  value={manualForm.observatory_id}
                  onChange={(e) => setManualForm((f) => ({ ...f, observatory_id: e.target.value }))}
                >
                  <option value="">Unspecified</option>
                  {observatories.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.code} — {o.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="man-conf">Confidence (0–1)</label>
                <input
                  id="man-conf"
                  type="number"
                  step="0.01"
                  min="0"
                  max="1"
                  required
                  value={manualForm.confidence}
                  onChange={(e) => setManualForm((f) => ({ ...f, confidence: e.target.value }))}
                />
              </div>
            </div>

            <div className="form-row">
              <div className="field">
                <label htmlFor="man-desc">Description</label>
                <textarea
                  id="man-desc"
                  value={manualForm.description}
                  onChange={(e) => setManualForm((f) => ({ ...f, description: e.target.value }))}
                  placeholder="Prominent dust lane and luminous central bulge..."
                />
              </div>
              <div className="field">
                <label htmlFor="man-feat">Visual Features (comma-separated)</label>
                <input
                  id="man-feat"
                  type="text"
                  value={manualForm.visual_features}
                  onChange={(e) => setManualForm((f) => ({ ...f, visual_features: e.target.value }))}
                  placeholder="edge-on dust ring, bright bulge, globular halo"
                />
                <label htmlFor="man-fact" style={{ marginTop: 8 }}>
                  Fun Fact
                </label>
                <input
                  id="man-fact"
                  type="text"
                  value={manualForm.fun_fact}
                  onChange={(e) => setManualForm((f) => ({ ...f, fun_fact: e.target.value }))}
                  placeholder="Located ~31 million light-years away in Virgo."
                />
              </div>
            </div>

            <div className="field">
              <label>Scientific Tags (M:N)</label>
              <div className="badge-row">
                {tags.map((t) => {
                  const selected = manualForm.tag_ids.includes(t.id);
                  return (
                    <button
                      type="button"
                      key={t.id}
                      className={`tag-pill selectable ${selected ? "selected" : ""}`}
                      onClick={() =>
                        setManualForm((f) => ({ ...f, tag_ids: toggleTagInList(f.tag_ids, t.id) }))
                      }
                    >
                      <span className="tag-dot" style={{ backgroundColor: t.color }} />
                      {t.name}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <button type="submit" className="btn btn-primary" disabled={creatingManual}>
                {creatingManual && <span className="spinner-sm" />}
                {creatingManual ? "Saving observation..." : "Create Observation"}
              </button>
            </div>
          </form>
        )}
      </section>

      {/* Split Workspace: Observations List + Editor/Tags/Notes Inspector */}
      <div className="grid-2" style={{ alignItems: "start" }}>
        <section className="card">
          <h2 className="card-title">Catalog Observations ({items.length})</h2>
          <p className="card-subtitle">Select an observation to edit attributes, toggle M:N tags, or add peer-review notes.</p>

          {loading ? (
            <div className="page-center" style={{ minHeight: 160 }}>
              <div className="spinner-lg" />
            </div>
          ) : (
            <div className="item-list">
              {items.map((item) => (
                <div
                  key={item.id}
                  className={`item-row ${selectedId === item.id ? "selected" : ""}`}
                  style={{ cursor: "pointer" }}
                  onClick={() => loadDetail(item.id)}
                >
                  <div style={{ flex: 1 }}>
                    <div className="badge-row" style={{ marginBottom: 4 }}>
                      <strong>{item.object_name || item.original_name}</strong>
                      <span className="badge">{item.category_label}</span>
                      {item.observatory && <span className="badge badge-obs">{item.observatory.code}</span>}
                    </div>
                    <div className="small muted">
                      # {item.id} · {(item.confidence * 100).toFixed(1)}% · {item.tags.length} tags · {item.notes_count} notes
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDeleteObservation(item.id);
                    }}
                  >
                    Delete
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="card">
          {!selectedId ? (
            <div className="page-center" style={{ minHeight: 240 }}>
              <p className="muted">Select an observation on the left to edit it, manage its M:N tags, and post peer-review notes.</p>
            </div>
          ) : detailLoading || !selectedDetail ? (
            <div className="page-center" style={{ minHeight: 240 }}>
              <div className="spinner-lg" />
            </div>
          ) : (
            <div className="form-stack">
              <div style={{ display: "flex", alignItems: "center", gap: "0.85rem" }}>
                <img
                  src={buildImageUrl(selectedDetail.image_url)}
                  alt={selectedDetail.object_name || selectedDetail.original_name}
                  style={{ width: 64, height: 64, borderRadius: 10, objectFit: "cover", border: "1px solid var(--border)" }}
                />
                <div>
                  <h2 className="card-title" style={{ marginBottom: 2 }}>
                    #{selectedDetail.id} · {selectedDetail.object_name || selectedDetail.original_name}
                  </h2>
                  <div className="small muted">
                    Logged by {selectedDetail.created_by_username ? `@${selectedDetail.created_by_username}` : "catalog"}
                  </div>
                </div>
              </div>

              <form className="form-stack" onSubmit={handleSaveEdit}>
                <div className="form-row">
                  <div className="field">
                    <label htmlFor="ed-name">Object Name</label>
                    <input
                      id="ed-name"
                      type="text"
                      value={editForm.object_name}
                      onChange={(e) => setEditForm((f) => ({ ...f, object_name: e.target.value }))}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="ed-conf">Confidence</label>
                    <input
                      id="ed-conf"
                      type="number"
                      step="0.001"
                      min="0"
                      max="1"
                      value={editForm.confidence}
                      onChange={(e) => setEditForm((f) => ({ ...f, confidence: e.target.value }))}
                    />
                  </div>
                </div>

                <div className="form-row">
                  <div className="field">
                    <label htmlFor="ed-cat">Category</label>
                    <select
                      id="ed-cat"
                      value={editForm.category}
                      onChange={(e) => setEditForm((f) => ({ ...f, category: e.target.value }))}
                    >
                      {categories.map((c) => (
                        <option key={c.slug} value={c.slug}>
                          {c.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="ed-obs">Observatory</label>
                    <select
                      id="ed-obs"
                      value={editForm.observatory_id}
                      onChange={(e) => setEditForm((f) => ({ ...f, observatory_id: e.target.value }))}
                    >
                      <option value="">None</option>
                      {observatories.map((o) => (
                        <option key={o.id} value={o.id}>
                          {o.code} — {o.name}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="field">
                  <label htmlFor="ed-desc">Description</label>
                  <textarea
                    id="ed-desc"
                    value={editForm.description}
                    onChange={(e) => setEditForm((f) => ({ ...f, description: e.target.value }))}
                  />
                </div>

                <button type="submit" className="btn btn-primary btn-sm" disabled={savingEdit}>
                  {savingEdit && <span className="spinner-sm" />}
                  {savingEdit ? "Saving..." : "Save Changes (PATCH)"}
                </button>
              </form>

              <hr className="divider" />

              <div>
                <div className="kv-label" style={{ marginBottom: 8 }}>
                  Toggle Scientific Tags (M:N POST/DELETE)
                </div>
                <div className="badge-row">
                  {tags.map((t) => {
                    const attached = selectedDetail.tags.some((st) => st.id === t.id);
                    return (
                      <button
                        type="button"
                        key={t.id}
                        className={`tag-pill selectable ${attached ? "selected" : ""}`}
                        onClick={() => handleToggleDetailTag(t.id)}
                      >
                        <span className="tag-dot" style={{ backgroundColor: t.color }} />
                        {attached ? "✓ " : "+ "}
                        {t.name}
                      </button>
                    );
                  })}
                </div>
              </div>

              <hr className="divider" />

              <div>
                <div className="kv-label" style={{ marginBottom: 8 }}>
                  Peer-Review Notes (1:N — {selectedDetail.notes.length})
                </div>

                <form className="form-stack" onSubmit={handleAddNote} style={{ marginBottom: "0.9rem" }}>
                  <div className="form-row">
                    <div className="field">
                      <label htmlFor="note-type">Note Type</label>
                      <select
                        id="note-type"
                        value={noteForm.note_type}
                        onChange={(e) => setNoteForm((f) => ({ ...f, note_type: e.target.value }))}
                      >
                        <option value="verification">verification</option>
                        <option value="spectroscopy">spectroscopy</option>
                        <option value="comment">comment</option>
                        <option value="correction">correction</option>
                      </select>
                    </div>
                    <div className="field" style={{ justifyContent: "flex-end" }}>
                      <label style={{ display: "inline-flex", alignItems: "center", gap: 8, cursor: "pointer" }}>
                        <input
                          type="checkbox"
                          style={{ width: "auto" }}
                          checked={noteForm.is_verified}
                          onChange={(e) => setNoteForm((f) => ({ ...f, is_verified: e.target.checked }))}
                        />
                        Mark as Peer-Verified
                      </label>
                    </div>
                  </div>
                  <div className="field">
                    <label htmlFor="note-content">Note Content *</label>
                    <textarea
                      id="note-content"
                      required
                      minLength={3}
                      value={noteForm.content}
                      onChange={(e) => setNoteForm((f) => ({ ...f, content: e.target.value }))}
                      placeholder="Record spectral confirmation or morphological observations..."
                    />
                  </div>
                  <button type="submit" className="btn btn-secondary btn-sm" disabled={savingNote}>
                    {savingNote && <span className="spinner-sm" />}
                    {savingNote ? "Posting..." : "Post Peer-Review Note"}
                  </button>
                </form>

                <div className="item-list">
                  {selectedDetail.notes.map((n) => (
                    <div key={n.id} className="item-row">
                      <div style={{ flex: 1 }}>
                        <div className="badge-row" style={{ marginBottom: 4 }}>
                          <strong>{n.author_name}</strong>
                          <span className="badge">{n.note_type}</span>
                          {n.is_verified && <span className="badge badge-verified">Verified</span>}
                        </div>
                        <p style={{ margin: 0, fontSize: "0.85rem" }}>{n.content}</p>
                      </div>
                      <div className="badge-row">
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => handleToggleVerifyNote(n)}
                        >
                          {n.is_verified ? "Unverify" : "Verify"}
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          onClick={() => handleDeleteNote(n.id)}
                        >
                          Delete
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
