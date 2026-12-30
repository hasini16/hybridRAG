import { useEffect, useState, type ChangeEvent } from "react";
import { deleteDocument, fetchDocuments, uploadDocument } from "../api/client";
import type { DocumentSummary } from "../types";

export function DocumentsPage() {
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [roles, setRoles] = useState("user,admin");
  const [uploading, setUploading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setDocs(await fetchDocuments());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load documents");
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setStatusMsg(null);
    setError(null);
    try {
      const resp = await uploadDocument(file, roles);
      setStatusMsg(resp.message);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleDelete(id: string) {
    try {
      await deleteDocument(id);
      setDocs((prev) => prev.filter((d) => d.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white">Documents Manager</h2>
        <p className="text-xs text-slate-400">
          Upload PDF, Markdown, HTML, or TXT files with SHA-256 deduplication and document-level ACLs.
        </p>
      </div>

      <div className="rounded-xl border border-dashed border-slate-700 bg-slate-900/60 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <label className="text-xs text-slate-300 block">Allowed ACL Roles (comma-separated)</label>
          <input
            value={roles}
            onChange={(e) => setRoles(e.target.value)}
            className="rounded-lg bg-slate-950 border border-slate-700 px-3 py-1.5 text-xs text-white w-56"
            placeholder="user,admin"
          />
        </div>
        <label className="cursor-pointer px-4 py-2.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm text-center">
          {uploading ? "Indexing..." : "Upload Document"}
          <input
            type="file"
            accept=".pdf,.md,.markdown,.txt,.html,.htm"
            className="hidden"
            onChange={handleFileChange}
            disabled={uploading}
          />
        </label>
      </div>

      {statusMsg ? (
        <div className="text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 rounded-lg p-3">
          {statusMsg}
        </div>
      ) : null}
      {error ? (
        <div className="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/30 rounded-lg p-3">
          {error}
        </div>
      ) : null}

      <div className="rounded-xl border border-slate-800 bg-slate-900 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-950/60 text-slate-400 border-b border-slate-800">
            <tr>
              <th className="px-4 py-3">Title</th>
              <th className="px-4 py-3">ACL Roles</th>
              <th className="px-4 py-3">Chunks</th>
              <th className="px-4 py-3">SHA-256</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {docs.map((doc) => (
              <tr key={doc.id} className="hover:bg-slate-800/40">
                <td className="px-4 py-3 font-medium text-white">{doc.title}</td>
                <td className="px-4 py-3 text-slate-300">{doc.allowed_roles.join(", ")}</td>
                <td className="px-4 py-3 font-mono text-slate-300">{doc.chunk_count}</td>
                <td className="px-4 py-3 font-mono text-slate-500">
                  {doc.content_hash.slice(0, 12)}…
                </td>
                <td className="px-4 py-3">
                  <span className="px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300">
                    {doc.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-right">
                  <button
                    onClick={() => handleDelete(doc.id)}
                    className="text-rose-400 hover:text-rose-300"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {docs.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                  No documents indexed yet. Upload one above to begin querying.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}
