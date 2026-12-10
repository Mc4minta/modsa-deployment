import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLanguage } from "../i18n/LanguageContext";
import { mockPortalApi, type IndexedDocument, type ReindexResult } from "../mock/portalApi";
import AdminShell from "./AdminShell";

export default function AdminDocumentsPage() {
  const { t } = useLanguage();
  const [docs, setDocs] = useState<IndexedDocument[] | null>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [result, setResult] = useState<ReindexResult | null>(null);
  const [message, setMessage] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let active = true;
    mockPortalApi.listDocuments().then((list) => active && setDocs(list));
    return () => {
      active = false;
    };
  }, []);

  const handleUpload = async (event: FormEvent) => {
    event.preventDefault();
    const file = fileRef.current?.files?.[0];
    if (!file) {
      setMessage(t("docChooseFile"));
      return;
    }
    setUploading(true);
    setMessage("");
    const added = await mockPortalApi.uploadDocument({ name: file.name });
    setDocs((current) => [added, ...(current ?? [])]);
    setMessage(`${t("docUploaded")}: ${added.name}`);
    if (fileRef.current) fileRef.current.value = "";
    setUploading(false);
  };

  const handleReindex = async () => {
    setResult(null);
    setProgress(0);
    const outcome = await mockPortalApi.reindex(setProgress);
    setDocs(await mockPortalApi.listDocuments());
    setResult(outcome);
    setProgress(null);
  };

  return (
    <AdminShell titleKey="adminDocuments">
      <h2>{t("adminDocuments")}</h2>

      <form className="upload-form" onSubmit={handleUpload}>
        <label htmlFor="doc-file">{t("docUploadLabel")}</label>
        <input id="doc-file" ref={fileRef} type="file" accept=".pdf,.md,.txt,.json" />
        <button type="submit" className="btn-secondary" disabled={uploading}>
          {uploading ? t("loading") : t("docUpload")}
        </button>
      </form>
      <p className="muted-text" role="status">
        {message}
      </p>

      <div className="reindex-row">
        <button type="button" className="btn-primary" onClick={handleReindex} disabled={progress !== null}>
          {t("docReindex")}
        </button>
        {progress !== null && (
          <progress value={progress} max={100} aria-label={t("docReindexing")}>
            {progress}%
          </progress>
        )}
        {result && (
          <span role="status">
            {t("docReindexDone")}: {result.documents} / {result.chunks}
          </span>
        )}
      </div>

      {!docs ? (
        <p role="status">{t("loading")}</p>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">{t("colDocument")}</th>
                <th scope="col">{t("colCategory")}</th>
                <th scope="col">{t("colChunks")}</th>
                <th scope="col">{t("colUpdated")}</th>
                <th scope="col">{t("colStatus")}</th>
              </tr>
            </thead>
            <tbody>
              {docs.map((doc) => (
                <tr key={doc.id}>
                  <td>{doc.name}</td>
                  <td>{doc.category}</td>
                  <td>{doc.chunks}</td>
                  <td>{doc.updated}</td>
                  <td>{doc.status === "indexed" ? t("statusIndexed") : t("statusPending")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AdminShell>
  );
}
