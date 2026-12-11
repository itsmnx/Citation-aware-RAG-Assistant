import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { FileText, Trash2, Upload } from "lucide-react";
import PageHeader from "../components/PageHeader.jsx";
import { Empty, ErrorNotice, Loading } from "../components/Feedback.jsx";
import { useApi } from "../hooks/useApi.js";
import { api } from "../services/api.js";

function formatSize(bytes) {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export default function PdfLibrary() {
  const documents = useApi(api.documents);
  const fileInput = useRef(null);
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState(null);
  const [error, setError] = useState(null);
  const [confirmId, setConfirmId] = useState(null);

  const upload = async (event) => {
    event.preventDefault();
    if (!file) return;
    setUploading(true);
    setError(null);
    setMessage(null);
    try {
      const result = await api.uploadDocument(file, title.trim());
      const doc = result.document;
      setMessage(result.created
        ? `Added “${doc.title}”: ${doc.page_count} pages split into ${doc.chunk_count} passages.`
        : `“${doc.title}” is already in your library.`);
      setFile(null);
      setTitle("");
      if (fileInput.current) fileInput.current.value = "";
      documents.reload();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setUploading(false);
    }
  };

  const remove = async (id) => {
    if (confirmId !== id) {
      setConfirmId(id);
      return;
    }
    setConfirmId(null);
    setError(null);
    try {
      await api.deleteDocument(id);
      documents.reload();
    } catch (requestError) {
      setError(requestError.message);
    }
  };

  const list = documents.data?.documents || [];

  return (
    <>
      <PageHeader title="PDF Library"
        subtitle="Upload papers as PDFs. Their full text is split into page-numbered passages and searched with your abstracts.">
        <Link to="/assistant" className="btn">Ask about your PDFs</Link>
      </PageHeader>

      <form onSubmit={upload} className="card space-y-3 p-4">
        <div className="flex flex-wrap items-center gap-3">
          <input ref={fileInput} type="file" accept="application/pdf,.pdf" aria-label="PDF file"
            className="text-sm file:mr-3 file:rounded-md file:border file:border-line file:bg-panel file:px-3 file:py-1.5 file:text-sm"
            onChange={(event) => setFile(event.target.files?.[0] || null)} />
          <input className="input max-w-sm flex-1" value={title} maxLength={500} placeholder="Title (optional; read from the PDF otherwise)"
            aria-label="Document title" onChange={(event) => setTitle(event.target.value)} />
          <button type="submit" className="btn btn-primary" disabled={!file || uploading}>
            <Upload size={16} /> {uploading ? "Processing…" : "Upload"}
          </button>
        </div>
        <p className="text-xs text-muted">
          Text PDFs only, up to 25 MB and 300 pages. Scanned PDFs (images) cannot be read: OCR is not implemented.
          Large PDFs take a while because each passage is embedded once when it is added.
        </p>
      </form>

      {message && <p className="mt-4 card p-3 text-sm" role="status">{message}</p>}
      {error && <div className="mt-4"><ErrorNotice message={error} /></div>}

      <h2 className="label mt-8 mb-3">Your documents</h2>
      {documents.loading && <Loading />}
      {documents.error && <ErrorNotice message={documents.error} onRetry={documents.reload} />}
      {documents.data && list.length === 0 && <Empty>No PDFs yet. Upload one above.</Empty>}
      {list.length > 0 && (
        <ul className="space-y-3">
          {list.map((doc) => (
            <li key={doc.id} className="card flex items-start gap-3 p-4">
              <FileText size={18} className="mt-0.5 shrink-0 text-muted" />
              <div className="min-w-0 flex-1">
                <h3 className="font-medium leading-snug">{doc.title}</h3>
                <p className="mt-1 text-xs text-muted">
                  {doc.filename} · {doc.page_count} pages · {doc.chunk_count} passages · {formatSize(doc.size_bytes)}
                  {doc.authors?.length > 0 && ` · ${doc.authors.join(", ")}`}
                </p>
                <span className="mt-2 inline-block rounded-full border border-accent/40 px-2 py-0.5 text-xs text-accent">Full text</span>
              </div>
              <button type="button" className="btn shrink-0 text-xs" onClick={() => remove(doc.id)}
                aria-label={`Delete ${doc.title}`}>
                <Trash2 size={14} /> {confirmId === doc.id ? "Click again to delete" : "Delete"}
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
