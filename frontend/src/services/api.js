const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "http://localhost:8000";

export function getImageUrl(relativeOrAbsoluteUrl) {
  if (!relativeOrAbsoluteUrl) return "";
  if (relativeOrAbsoluteUrl.startsWith("http://") || relativeOrAbsoluteUrl.startsWith("https://")) {
    return relativeOrAbsoluteUrl;
  }
  return `${API_BASE_URL}${relativeOrAbsoluteUrl}`;
}

export async function checkHealth() {
  const res = await fetch(`${API_BASE_URL}/health`);
  if (!res.ok) {
    throw new Error("Backend health check failed.");
  }
  return res.json();
}

export async function uploadChapterPdf({ pdfFile, metadataFile = null, imageFiles = [] }) {
  const formData = new FormData();
  formData.append("file", pdfFile);

  if (metadataFile) {
    formData.append("image_metadata", metadataFile);
  }
  for (const img of imageFiles) {
    formData.append("images", img);
  }

  const res = await fetch(`${API_BASE_URL}/upload`, {
    method: "POST",
    body: formData,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Failed to upload and process PDF.");
  }
  return data;
}

export async function askTutor({ topicId, question }) {
  const res = await fetch(`${API_BASE_URL}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ topicId, question }),
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Failed to get response from AI Tutor.");
  }
  return data;
}

export async function fetchTopicImages(topicId) {
  const res = await fetch(`${API_BASE_URL}/images/${encodeURIComponent(topicId)}`);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Failed to load topic images.");
  }
  return data;
}
