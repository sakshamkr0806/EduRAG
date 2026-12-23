import { useEffect, useRef, useState } from "react";
import { askTutor, getImageUrl } from "../services/api";

function DiagramCard({ image }) {
  const [imgFailed, setImgFailed] = useState(false);
  if (!image) return null;

  const src = getImageUrl(image.url || `/static/images/default/${image.filename}`);

  return (
    <div className="diagram-card">
      <div className="diagram-header">
        <span className="diagram-badge">Related Diagram</span>
        {typeof image.similarity === "number" && (
          <span className="diagram-score">Match: {(image.similarity * 100).toFixed(0)}%</span>
        )}
      </div>
      {!imgFailed ? (
        <div className="diagram-image-wrap">
          <img
            src={src}
            alt={image.title || "Educational diagram"}
            onError={() => setImgFailed(true)}
          />
        </div>
      ) : (
        <div className="diagram-missing">
          Diagram preview unavailable ({image.filename}).
        </div>
      )}
      <div className="diagram-caption">
        <h4>{image.title}</h4>
        <p>{image.description}</p>
      </div>
    </div>
  );
}

export default function ChatPanel({ activeTopic, messages, setMessages }) {
  const [question, setQuestion] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  async function handleSend(e) {
    if (e) e.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || !activeTopic || isLoading) return;

    setError("");
    const userMsg = {
      id: `user_${Date.now()}`,
      role: "user",
      text: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setQuestion("");
    setIsLoading(true);

    try {
      const response = await askTutor({
        topicId: activeTopic.topicId,
        question: trimmed,
      });

      const assistantMsg = {
        id: `ai_${Date.now()}`,
        role: "assistant",
        text: response.answer,
        sources: response.sources || [],
        image: response.image || null,
        llmMode: response.llm_mode,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      setError(err.message || "Failed to generate an answer.");
    } finally {
      setIsLoading(false);
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  const isDisabled = !activeTopic;

  return (
    <section className="panel chat-panel" aria-label="AI Tutor Chat">
      <div className="panel-header">
        <h2>2. Ask the AI Tutor</h2>
        {activeTopic && (
          <span className="chat-subtitle">Grounded in {activeTopic.filename}</span>
        )}
      </div>

      <div className="chat-messages">
        {!activeTopic ? (
          <div className="empty-state">
            <p className="empty-title">Upload a chapter PDF to start learning</p>
            <p className="empty-sub">
              Once your PDF is processed, you can ask questions and receive grounded answers with
              page citations and relevant diagrams.
            </p>
          </div>
        ) : messages.length === 0 ? (
          <div className="empty-state">
            <p className="empty-title">Chapter indexed and ready!</p>
            <p className="empty-sub">
              Try asking a question like: &ldquo;How does a vibrating bell produce sound?&rdquo; or
              &ldquo;How does the human ear detect sound?&rdquo;
            </p>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`message-row ${msg.role === "user" ? "message-row-user" : "message-row-ai"}`}
            >
              <div className={`message-bubble ${msg.role === "user" ? "bubble-user" : "bubble-ai"}`}>
                <div className="message-role">
                  {msg.role === "user" ? "You" : "AI Tutor"}
                  {msg.llmMode === "extractive_fallback" && (
                    <span className="mode-badge">Extractive RAG</span>
                  )}
                </div>
                <div className="message-text">{msg.text}</div>

                {msg.role === "assistant" && msg.sources && msg.sources.length > 0 && (
                  <div className="sources-row">
                    <span className="sources-label">Sources:</span>
                    {Array.from(new Set(msg.sources.map((s) => s.page)))
                      .sort((a, b) => a - b)
                      .map((page) => (
                        <span key={page} className="source-chip">
                          Page {page}
                        </span>
                      ))}
                  </div>
                )}

                {msg.role === "assistant" && msg.image && <DiagramCard image={msg.image} />}
              </div>
            </div>
          ))
        )}

        {isLoading && (
          <div className="message-row message-row-ai">
            <div className="message-bubble bubble-ai loading-bubble">
              <span className="spinner" aria-hidden="true" />
              <span>Searching chapter &amp; preparing grounded explanation...</span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {error && (
        <div className="alert-error" role="alert">
          {error}
        </div>
      )}

      <form className="chat-input-form" onSubmit={handleSend}>
        <textarea
          rows={2}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={
            isDisabled
              ? "Upload a chapter PDF first to enable chat..."
              : "Ask a question about the uploaded chapter... (Press Enter to send)"
          }
          disabled={isDisabled || isLoading}
          aria-label="Question input"
        />
        <button
          type="submit"
          className="btn-primary send-btn"
          disabled={isDisabled || isLoading || !question.trim()}
        >
          {isLoading ? "Thinking..." : "Send"}
        </button>
      </form>
    </section>
  );
}
