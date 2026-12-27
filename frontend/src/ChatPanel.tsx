import React, { useState, useRef, useEffect } from 'react';
import { api } from './api';
import './chat.css';

interface ChatPanelProps {
  token: string;
}

interface Message {
  id: string;
  sender: 'user' | 'orion';
  text: string;
}

/** Shows **bold** text. Everything else stays plain text, so a message can never inject HTML. */
const formatText = (text: string) =>
  text.split(/\*\*(.+?)\*\*/g).map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part));

export const ChatPanel: React.FC<ChatPanelProps> = ({ token }) => {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([
    { id: 'msg-0', sender: 'orion', text: "Hello. I am ORION, the rig's assistant. Ask me about a machine, the robots, or the rig's status." }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const endOfMessagesRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endOfMessagesRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isOpen]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMsg: Message = { id: Date.now().toString(), sender: 'user', text: input };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setIsLoading(true);

    let reply: string;
    try {
      reply = (await api<{ reply: string }>('/api/chat', token, { message: userMsg.text })).reply;
    } catch (err) {
      reply = err instanceof TypeError ? 'Network error. Cannot reach ORION.' : (err as Error).message;
    }
    setMessages(prev => [...prev, { id: crypto.randomUUID?.() ?? String(Math.random()), sender: 'orion', text: reply }]);
    setIsLoading(false);
  };

  const toggleChat = () => setIsOpen(!isOpen);

  return (
    <>
      {/* Floating Chat Button */}
      <button className="chat-toggle-btn" onClick={toggleChat}>
        <span className="chat-icon">💬</span>
        Ask ORION
      </button>

      {/* Sliding Chat Panel */}
      <div className={`chat-panel ${isOpen ? 'open' : ''}`}>
        <div className="chat-header">
          <h3>ORION Supervisor</h3>
          <button className="chat-close" aria-label="Close chat" onClick={toggleChat}>×</button>
        </div>
        
        <div className="chat-messages">
          {messages.map(m => (
            <div key={m.id} className={`chat-message ${m.sender}`}>
              <div className="chat-bubble">
                <span className="chat-text">{formatText(m.text)}</span>
              </div>
            </div>
          ))}
          {isLoading && (
            <div className="chat-message orion">
              <div className="chat-bubble typing">
                <span>.</span><span>.</span><span>.</span>
              </div>
            </div>
          )}
          <div ref={endOfMessagesRef} />
        </div>

        <form className="chat-input-area" onSubmit={handleSend}>
          <input 
            type="text" 
            placeholder="Ask about V-101, robots..."
            aria-label="Message to ORION"
            value={input}
            onChange={e => setInput(e.target.value)}
            disabled={isLoading}
          />
          <button type="submit" disabled={isLoading || !input.trim()}>Send</button>
        </form>
      </div>
    </>
  );
};
