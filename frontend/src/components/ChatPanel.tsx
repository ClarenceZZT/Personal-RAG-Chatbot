import { useEffect, useRef, useState } from "react";
import { Send, Loader2 } from "lucide-react";
import { streamChat } from "../api/client";
import type { ChatMessage } from "../types";
import MessageBubble from "./MessageBubble";
import ImageUpload from "./ImageUpload";

interface Props {
  selectedKb: string | null;
  modelProvider: string;
  modelName: string;
}

export default function ChatPanel({
  selectedKb,
  modelProvider,
  modelName,
}: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [image, setImage] = useState<string | null>(null);
  const [streaming, setStreaming] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async () => {
    const text = input.trim();
    if (!text && !image) return;
    if (streaming) return;

    // Add user message
    const userMsg: ChatMessage = {
      role: "user",
      content: text,
      image: image ?? undefined,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setImage(null);

    // Add empty assistant message placeholder
    const assistantMsg: ChatMessage = { role: "assistant", content: "" };
    setMessages((prev) => [...prev, assistantMsg]);

    setStreaming(true);
    try {
      const gen = streamChat({
        message: text,
        image: image ?? undefined,
        kb_name: selectedKb ?? undefined,
        model_provider: modelProvider,
        model_name: modelName,
      });

      for await (const token of gen) {
        setMessages((prev) => {
          const updated = [...prev];
          const last = updated[updated.length - 1];
          if (last.role === "assistant") {
            updated[updated.length - 1] = {
              ...last,
              content: last.content + token,
            };
          }
          return updated;
        });
      }
    } catch (e: any) {
      setMessages((prev) => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last.role === "assistant") {
          updated[updated.length - 1] = {
            ...last,
            content: `错误: ${e.message}`,
          };
        }
        return updated;
      });
    } finally {
      setStreaming(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="chat-panel">
      {/* Header */}
      <div className="chat-header">
        <h2>AI 助手</h2>
        <div className="chat-header-info">
          <span className="badge">{modelProvider}/{modelName}</span>
          {selectedKb && <span className="badge badge-kb">知识库: {selectedKb}</span>}
        </div>
      </div>

      {/* Messages */}
      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="chat-empty">
            <p>你好！我是你的 AI 助手。</p>
            <p>你可以向我提问，或者先在左侧创建知识库并上传文档。</p>
          </div>
        )}
        {messages.map((msg, i) => (
          <MessageBubble key={i} message={msg} />
        ))}
        {streaming && (
          <div className="streaming-indicator">
            <Loader2 size={14} className="spin" />
            <span>正在生成...</span>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input area */}
      <div className="chat-input-area">
        <ImageUpload image={image} onImageChange={setImage} />
        <textarea
          className="chat-input"
          placeholder="输入你的问题..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          rows={1}
        />
        <button
          className="btn btn-send"
          onClick={handleSend}
          disabled={streaming || (!input.trim() && !image)}
        >
          <Send size={18} />
        </button>
      </div>
    </div>
  );
}
