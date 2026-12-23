import { useRef, useState } from "react";
import { uploadChapterPdf } from "../services/api";

export default function UploadPanel({ activeTopic, onUploadSuccess, onResetTopic }) {
  const fileInputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState("");
  const [showCustomImages, setShowCustomImages] = useState(false);
  const [metadataFile, setMetadataFile] = useState(null);
  const [imageFiles, setImageFiles] = useState([]);

  async function processFile(file) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Please select a valid .pdf chapter file.");
      return;
    }

    setError("");
    setIsUploading(true);
    try {
      const result = await uploadChapterPdf({
        pdfFile: file,
        metadataFile,
        imageFiles,
      });
      onUploadSuccess(result);
    } catch (err) {
      setError(err.message || "Upload failed. Please try again.");
    } finally {
      setIsUploading(false);
    }
  }

  function handleDrop(e) {
    e.preventDefault();
    setIsDragging(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) {
      processFile(dropped);
    }
  }

  return (
    <section className="panel upload-panel" aria-label="Chapter PDF Upload">
      <div className="panel-header">
        <h2>1. Chapter Material</h2>
        {activeTopic && (
          <button
            type="button"
            className="btn-secondary"
            onClick={() => {
              setError("");
              setMetadataFile(null);
              setImageFiles([]);
              onResetTopic();
            }}
          >
            New Chapter
          </button>
        )}
      </div>

      {!activeTopic ? (
        <>
          <div
            className={`dropzone ${isDragging ? "dropzone-active" : ""} ${
              isUploading ? "dropzone-disabled" : ""
            }`}
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              className="sr-only"
              onChange={(e) => {
                const selected = e.target.files?.[0];
                if (selected) processFile(selected);
                e.target.value = "";
              }}
              disabled={isUploading}
            />
            <div className="dropzone-icon" aria-hidden="true">
              PDF
            </div>
            <p className="dropzone-title">
              {isUploading ? "Processing chapter & generating embeddings..." : "Drag & drop your chapter PDF here"}
            </p>
            <p className="dropzone-sub">
              Text is extracted page-by-page, chunked, and embedded locally.
            </p>
            <button
              type="button"
              className="btn-primary"
              disabled={isUploading}
              onClick={() => fileInputRef.current?.click()}
            >
              {isUploading ? "Uploading..." : "Choose Chapter PDF"}
            </button>
          </div>

          <div className="optional-assets">
            <button
              type="button"
              className="link-toggle"
              onClick={() => setShowCustomImages((v) => !v)}
            >
              {showCustomImages ? "Hide" : "Optional:"} Attach custom diagrams &amp; metadata JSON
            </button>
            {showCustomImages && (
              <div className="optional-fields">
                <label className="file-field">
                  <span>Image Metadata (image_metadata.json)</span>
                  <input
                    type="file"
                    accept=".json,application/json"
                    onChange={(e) => setMetadataFile(e.target.files?.[0] || null)}
                  />
                </label>
                <label className="file-field">
                  <span>Diagram Images (PNG, JPG, SVG)</span>
                  <input
                    type="file"
                    accept="image/*"
                    multiple
                    onChange={(e) => setImageFiles(Array.from(e.target.files || []))}
                  />
                </label>
              </div>
            )}
          </div>
        </>
      ) : (
        <div className="topic-summary" role="status">
          <div className="status-badge">Ready for Questions</div>
          <div className="summary-row">
            <span className="summary-label">File:</span>
            <span className="summary-value">{activeTopic.filename}</span>
          </div>
          <div className="summary-stats">
            <div className="stat-box">
              <strong>{activeTopic.total_pages}</strong>
              <span>Pages</span>
            </div>
            <div className="stat-box">
              <strong>{activeTopic.total_chunks}</strong>
              <span>Chunks</span>
            </div>
          </div>
          <div className="topic-id-pill">Topic ID: {activeTopic.topicId}</div>
        </div>
      )}

      {error && (
        <div className="alert-error" role="alert">
          {error}
        </div>
      )}
    </section>
  );
}
