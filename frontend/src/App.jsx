import { useEffect, useState } from "react";
import UploadPanel from "./components/UploadPanel";
import ChatPanel from "./components/ChatPanel";
import { checkHealth } from "./services/api";

export default function App() {
  const [activeTopic, setActiveTopic] = useState(null);
  const [messages, setMessages] = useState([]);
  const [health, setHealth] = useState(null);
  const [backendError, setBackendError] = useState("");

  useEffect(() => {
    checkHealth()
      .then((data) => {
        setHealth(data);
        setBackendError("");
      })
      .catch(() => {
        setBackendError(
          "Cannot reach the backend API. Make sure FastAPI is running on http://localhost:8000."
        );
      });
  }, []);

  function handleUploadSuccess(topicResult) {
    setActiveTopic(topicResult);
    setMessages([]);
  }

  function handleResetTopic() {
    setActiveTopic(null);
    setMessages([]);
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <h1>EduRAG — AI Tutor With Diagram Retrieval</h1>
          <p>Upload a textbook chapter PDF and ask questions grounded in your material.</p>
        </div>
        {health && (
          <div className="health-pill" title={`Embedding model: ${health.embedding_model}`}>
            <span className="dot-online" />
            <span>
              {health.gemini_configured ? `Gemini (${health.gemini_model})` : "Extractive RAG Mode"}
            </span>
          </div>
        )}
      </header>

      {backendError && (
        <div className="banner-warning" role="alert">
          {backendError}
        </div>
      )}

      <main className="main-grid">
        <UploadPanel
          activeTopic={activeTopic}
          onUploadSuccess={handleUploadSuccess}
          onResetTopic={handleResetTopic}
        />
        <ChatPanel activeTopic={activeTopic} messages={messages} setMessages={setMessages} />
      </main>
    </div>
  );
}
