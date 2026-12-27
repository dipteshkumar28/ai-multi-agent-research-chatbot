import React, { useEffect, useState } from "react";
import { apiFetch } from "../auth";
import {
  Brain,
  FileText,
  Pencil,
  Plus,
  RefreshCw,
  Save,
  Trash2,
  Upload,
  X,
} from "lucide-react";

const MEMORY_TYPES = [
  "belief",
  "decision",
  "failed_experiment",
  "methodology",
  "preference",
  "observation",
];

const EMPTY_FORM = {
  memory_type: "observation",
  topic: "",
  content: "",
  reasoning: "",
  tags: "",
};

async function readApiResponse(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || "The request could not be completed.");
  }
  return data;
}

function formatDate(value) {
  if (!value) return "Date not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Date not recorded" : date.toLocaleString();
}

export default function MemoryDashboard({ researcherId, onResearcherIdChange }) {
  const [memories, setMemories] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [filter, setFilter] = useState("all");
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [searchMode, setSearchMode] = useState(false);
  const [retrievalMethod, setRetrievalMethod] = useState("");
  const [searching, setSearching] = useState(false);
  const [reindexing, setReindexing] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState(EMPTY_FORM);

  const workspace = (researcherId || "").trim();

  const loadData = async () => {
    if (!workspace) {
      setMemories([]);
      setDocuments([]);
      return;
    }

    setLoading(true);
    setError("");
    try {
      const [memoryResponse, documentResponse] = await Promise.all([
        apiFetch(`/api/memory/${encodeURIComponent(workspace)}?limit=100`),
        apiFetch(`/api/memory/documents/${encodeURIComponent(workspace)}?limit=100`),
      ]);
      const [memoryData, documentData] = await Promise.all([
        readApiResponse(memoryResponse),
        readApiResponse(documentResponse),
      ]);
      setMemories(memoryData.memories || []);
      setDocuments(documentData.documents || []);
      if (searchMode) {
        setSearchMode(false);
        setSearchResults([]);
        setRetrievalMethod("");
      }
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // Workspace changes are the only automatic refresh trigger.
  }, [workspace]);

  const handleSemanticSearch = async (event) => {
    event.preventDefault();
    if (!workspace || !searchQuery.trim()) {
      setSearchMode(false);
      setSearchResults([]);
      setRetrievalMethod("");
      return;
    }

    setSearching(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/api/memory/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          researcher_id: workspace,
          query: searchQuery.trim(),
          top_k: 20,
          ...(filter !== "all" ? { memory_type: filter } : {}),
        }),
      });
      const data = await readApiResponse(response);
      setSearchResults(data.memories || []);
      setRetrievalMethod(data.retrieval_method || "unknown");
      setSearchMode(true);
    } catch (searchError) {
      setError(searchError.message);
    } finally {
      setSearching(false);
    }
  };

  const clearSemanticSearch = () => {
    setSearchQuery("");
    setSearchResults([]);
    setRetrievalMethod("");
    setSearchMode(false);
  };

  const handleReindex = async () => {
    if (!workspace) return;
    setReindexing(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/api/memory/reindex", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ researcher_id: workspace, limit: 100 }),
      });
      const data = await readApiResponse(response);
      setNotice(
        `Indexed ${data.indexed} memories with ${data.model}.` +
        (data.remaining_hint ? " Run reindex again to process the next batch." : "")
      );
      await loadData();
    } catch (reindexError) {
      setError(reindexError.message);
    } finally {
      setReindexing(false);
    }
  };

  const updateForm = (setter, current, key, value) => {
    setter({ ...current, [key]: value });
  };

  const handleUpload = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    if (!workspace) {
      setError("Enter a research memory workspace before uploading a document.");
      return;
    }

    const body = new FormData();
    body.append("researcher_id", workspace);
    body.append("file", file);

    setUploading(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/api/memory/ingest", {
        method: "POST",
        body,
      });
      const data = await readApiResponse(response);
      setNotice(
        `Processed ${data.document.filename}: saved ${data.document.extracted_count} memories.`
      );
      await loadData();
    } catch (uploadError) {
      setError(uploadError.message);
    } finally {
      setUploading(false);
    }
  };

  const handleCreate = async (event) => {
    event.preventDefault();
    if (!workspace) return;

    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/api/memory", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          researcher_id: workspace,
          memory_type: form.memory_type,
          topic: form.topic,
          content: form.content,
          reasoning: form.reasoning || null,
          tags: form.tags.split(",").map((tag) => tag.trim()).filter(Boolean),
        }),
      });
      await readApiResponse(response);
      setForm(EMPTY_FORM);
      setShowCreate(false);
      setNotice("Research memory added.");
      await loadData();
    } catch (createError) {
      setError(createError.message);
    }
  };

  const startEditing = (memory) => {
    setEditingId(memory.id);
    setEditForm({
      memory_type: memory.memory_type,
      topic: memory.topic || "",
      content: memory.content || "",
      reasoning: memory.reasoning || "",
      tags: (memory.tags || []).join(", "),
    });
  };

  const handleUpdate = async (event) => {
    event.preventDefault();
    setError("");
    try {
      const response = await apiFetch(`/api/memory/item/${encodeURIComponent(editingId)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          researcher_id: workspace,
          memory_type: editForm.memory_type,
          topic: editForm.topic,
          content: editForm.content,
          reasoning: editForm.reasoning,
          tags: editForm.tags.split(",").map((tag) => tag.trim()).filter(Boolean),
        }),
      });
      await readApiResponse(response);
      setEditingId(null);
      setNotice("Research memory updated.");
      await loadData();
    } catch (updateError) {
      setError(updateError.message);
    }
  };

  const handleDeleteMemory = async (memoryId) => {
    if (!window.confirm("Delete this research memory?")) return;
    setError("");
    try {
      const response = await apiFetch(
        `/api/memory/item/${encodeURIComponent(memoryId)}?researcher_id=${encodeURIComponent(workspace)}`,
        { method: "DELETE" }
      );
      await readApiResponse(response);
      setNotice("Research memory deleted.");
      await loadData();
    } catch (deleteError) {
      setError(deleteError.message);
    }
  };

  const handleDeleteDocument = async (documentId, filename) => {
    if (!window.confirm(`Delete ${filename} and all memories extracted from it?`)) return;
    setError("");
    try {
      const response = await apiFetch(
        `/api/memory/documents/item/${encodeURIComponent(documentId)}?researcher_id=${encodeURIComponent(workspace)}`,
        { method: "DELETE" }
      );
      await readApiResponse(response);
      setNotice("Source document and its extracted memories deleted.");
      await loadData();
    } catch (deleteError) {
      setError(deleteError.message);
    }
  };

  const visibleMemories = (searchMode ? searchResults : memories).filter(
    (memory) => filter === "all" || memory.memory_type === filter
  );

  return (
    <section className="memory-dashboard">
      <div className="memory-dashboard-header">
        <div>
          <h2><Brain size={21} /> Research Memory</h2>
          <p>Upload research notes, review extracted memories, and keep important decisions searchable.</p>
        </div>
        <button className="memory-secondary-btn" type="button" onClick={loadData} disabled={loading || !workspace}>
          <RefreshCw size={15} className={loading ? "spin" : ""} />
          Refresh
        </button>
      </div>

      <div className="memory-workspace-card">
        <label htmlFor="memory-dashboard-workspace">Research memory workspace</label>
        <input
          id="memory-dashboard-workspace"
          value={researcherId || ""}
          onChange={(event) => onResearcherIdChange(event.target.value)}
          placeholder="e.g. demo-researcher"
          maxLength={120}
        />
        <span>Use the same workspace in the Research tab to let the Challenger retrieve these memories.</span>
      </div>

      {error && <div className="memory-message error">{error}</div>}
      {notice && <div className="memory-message success">{notice}</div>}

      <div className="memory-upload-card">
        <div className="memory-upload-copy">
          <FileText size={22} />
          <div>
            <strong>Import research documents</strong>
            <p>PDF, TXT or Markdown · up to 10 MB · scanned PDFs need OCR first</p>
          </div>
        </div>
        <label className={`memory-primary-btn ${uploading || !workspace ? "disabled" : ""}`}>
          <Upload size={15} />
          {uploading ? "Extracting..." : "Upload document"}
          <input
            type="file"
            accept=".pdf,.txt,.md,.markdown,application/pdf,text/plain,text/markdown"
            onChange={handleUpload}
            disabled={uploading || !workspace}
            hidden
          />
        </label>
      </div>

      <div className="memory-search-card">
        <form className="memory-semantic-search" onSubmit={handleSemanticSearch}>
          <input
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Search by meaning, e.g. lessons from validation failures..."
            aria-label="Search memories by meaning"
            disabled={!workspace || searching}
          />
          <button className="memory-primary-btn" type="submit" disabled={!workspace || !searchQuery.trim() || searching}>
            {searching ? "Searching..." : "Semantic search"}
          </button>
          {searchMode && (
            <button className="memory-secondary-btn" type="button" onClick={clearSemanticSearch}>
              Clear
            </button>
          )}
        </form>
        <div className="memory-search-meta">
          {searchMode
            ? `Showing ${searchResults.length} results · ${retrievalMethod.replaceAll("_", " ")}`
            : "Meaning-based search uses semantic similarity, keyword overlap, and memory recency."}
        </div>
      </div>

      <div className="memory-section-heading">
        <div>
          <h3>{searchMode ? "Search results" : "Stored memories"}</h3>
          <span>
            {searchMode
              ? `${searchResults.length} matching memories`
              : `${memories.length} memories · ${memories.filter((memory) => memory.embedding_status === "indexed").length} semantically indexed`}
          </span>
        </div>
        <div className="memory-section-actions">
          <select value={filter} onChange={(event) => setFilter(event.target.value)} aria-label="Filter memories by type">
            <option value="all">All types</option>
            {MEMORY_TYPES.map((type) => <option key={type} value={type}>{type.replaceAll("_", " ")}</option>)}
          </select>
          <button className="memory-secondary-btn" type="button" onClick={handleReindex} disabled={!workspace || reindexing}>
            <RefreshCw size={14} className={reindexing ? "spin" : ""} />
            {reindexing ? "Indexing..." : "Index existing"}
          </button>
          <button className="memory-secondary-btn" type="button" onClick={() => setShowCreate((value) => !value)}>
            <Plus size={15} /> Add manually
          </button>
        </div>
      </div>

      {showCreate && (
        <form className="memory-editor" onSubmit={handleCreate}>
          <div className="memory-editor-title">
            <strong>Add a research memory</strong>
            <button type="button" className="memory-icon-btn" onClick={() => setShowCreate(false)} aria-label="Close">
              <X size={16} />
            </button>
          </div>
          <div className="memory-form-grid">
            <label>Type
              <select value={form.memory_type} onChange={(event) => updateForm(setForm, form, "memory_type", event.target.value)}>
                {MEMORY_TYPES.map((type) => <option key={type} value={type}>{type.replaceAll("_", " ")}</option>)}
              </select>
            </label>
            <label>Topic
              <input value={form.topic} onChange={(event) => updateForm(setForm, form, "topic", event.target.value)} required maxLength={240} />
            </label>
          </div>
          <label>Memory
            <textarea value={form.content} onChange={(event) => updateForm(setForm, form, "content", event.target.value)} required rows={3} maxLength={8000} />
          </label>
          <label>Reasoning (optional)
            <textarea value={form.reasoning} onChange={(event) => updateForm(setForm, form, "reasoning", event.target.value)} rows={2} maxLength={4000} />
          </label>
          <label>Tags (comma separated)
            <input value={form.tags} onChange={(event) => updateForm(setForm, form, "tags", event.target.value)} placeholder="risk, validation, experiment" />
          </label>
          <div className="memory-editor-actions">
            <button type="submit" className="memory-primary-btn" disabled={!workspace}>Save memory</button>
          </div>
        </form>
      )}

      {!workspace ? (
        <div className="memory-empty-state">Enter a workspace name to view or manage its memories.</div>
      ) : loading ? (
        <div className="memory-empty-state">Loading research memories...</div>
      ) : visibleMemories.length === 0 ? (
        <div className="memory-empty-state">
          {searchMode
            ? "No memories matched that search. Try another wording."
            : "No memories found. Upload a research note or add a memory manually."}
        </div>
      ) : (
        <div className="memory-list">
          {visibleMemories.map((memory) => (
            <article className="memory-card" key={memory.id}>
              {editingId === memory.id ? (
                <form className="memory-editor compact" onSubmit={handleUpdate}>
                  <div className="memory-form-grid">
                    <label>Type
                      <select value={editForm.memory_type} onChange={(event) => updateForm(setEditForm, editForm, "memory_type", event.target.value)}>
                        {MEMORY_TYPES.map((type) => <option key={type} value={type}>{type.replaceAll("_", " ")}</option>)}
                      </select>
                    </label>
                    <label>Topic
                      <input value={editForm.topic} onChange={(event) => updateForm(setEditForm, editForm, "topic", event.target.value)} required maxLength={240} />
                    </label>
                  </div>
                  <label>Memory
                    <textarea value={editForm.content} onChange={(event) => updateForm(setEditForm, editForm, "content", event.target.value)} required rows={3} maxLength={8000} />
                  </label>
                  <label>Reasoning
                    <textarea value={editForm.reasoning} onChange={(event) => updateForm(setEditForm, editForm, "reasoning", event.target.value)} rows={2} maxLength={4000} />
                  </label>
                  <label>Tags
                    <input value={editForm.tags} onChange={(event) => updateForm(setEditForm, editForm, "tags", event.target.value)} />
                  </label>
                  <div className="memory-editor-actions">
                    <button className="memory-primary-btn" type="submit"><Save size={14} /> Save changes</button>
                    <button className="memory-secondary-btn" type="button" onClick={() => setEditingId(null)}>Cancel</button>
                  </div>
                </form>
              ) : (
                <>
                  <div className="memory-card-top">
                    <span className="memory-type-pill">{(memory.memory_type || "observation").replaceAll("_", " ")}</span>
                    <div className="memory-card-actions">
                      <button className="memory-icon-btn" type="button" onClick={() => startEditing(memory)} title="Edit memory" aria-label="Edit memory">
                        <Pencil size={15} />
                      </button>
                      <button className="memory-icon-btn danger" type="button" onClick={() => handleDeleteMemory(memory.id)} title="Delete memory" aria-label="Delete memory">
                        <Trash2 size={15} />
                      </button>
                    </div>
                  </div>
                  <h4>{memory.topic}</h4>
                  <p className="memory-card-content">{memory.content}</p>
                  {memory.reasoning && <p className="memory-reasoning"><strong>Reasoning:</strong> {memory.reasoning}</p>}
                  {memory.semantic_similarity !== null && memory.semantic_similarity !== undefined && (
                    <div className="memory-result-score">
                      Semantic similarity {(memory.semantic_similarity * 100).toFixed(1)}%
                    </div>
                  )}
                  <div className="memory-card-footer">
                    <span>{memory.source || "Manually added"}</span>
                    <span>{formatDate(memory.occurred_at || memory.created_at)}</span>
                  </div>
                  {!!memory.tags?.length && (
                    <div className="memory-tags">
                      {memory.tags.map((tag) => <span key={tag}>{tag}</span>)}
                    </div>
                  )}
                </>
              )}
            </article>
          ))}
        </div>
      )}

      <div className="memory-section-heading documents-heading">
        <div>
          <h3>Source documents</h3>
          <span>{documents.length} documents in this workspace</span>
        </div>
      </div>
      {documents.length > 0 ? (
        <div className="memory-document-list">
          {documents.map((document) => (
            <div className="memory-document-row" key={document.id}>
              <FileText size={18} />
              <div className="memory-document-info">
                <strong>{document.filename}</strong>
                <span>{document.extracted_count} memories · {formatDate(document.created_at)}</span>
              </div>
              <button
                className="memory-icon-btn danger"
                type="button"
                onClick={() => handleDeleteDocument(document.id, document.filename)}
                title="Delete document and extracted memories"
                aria-label="Delete source document"
              >
                <Trash2 size={15} />
              </button>
            </div>
          ))}
        </div>
      ) : (
        <p className="memory-document-empty">Uploaded source documents will appear here.</p>
      )}

      <p className="memory-security-note">
        Prototype note: workspace IDs are not authentication. Use synthetic or non-sensitive data until user authentication and access controls are implemented.
      </p>
    </section>
  );
}
