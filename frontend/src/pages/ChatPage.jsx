import { useEffect, useRef, useState } from 'react';
import { Send, Sparkles, ShieldCheck, Code2, Bot, User } from 'lucide-react';
import { chatAPI } from '../api/endpoints';
import { useAuth } from '../hooks/useAuth';

const SUGGESTED_QUESTIONS = [
  'How much did I spend on software this year?',
  'How many overdue invoices do I have?',
  'What is my total invoiced amount?',
  'How much have I collected this year?',
  'List my paid invoices',
  'List my travel expenses',
];

export default function ChatPage() {
  const { user } = useAuth();
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content:
        'Hi! Ask me anything about your invoices, expenses, or payments. I convert your question into a strict whitelist-validated filter and run a user-scoped query — no raw SQL, no data leakage.',
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const sendQuestion = async (q) => {
    const question = (q ?? input).trim();
    if (!question || loading) return;

    setMessages((prev) => [...prev, { role: 'user', content: question }]);
    if (!q) setInput('');
    setLoading(true);

    try {
      const res = await chatAPI.ask(question);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: res.data.answer,
          structuredFilter: res.data.structured_filter,
        },
      ]);
    } catch (err) {
      const errMsg =
        err.response?.data?.answer ||
        err.response?.data?.error ||
        'Sorry, I could not process that question.';
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: errMsg,
          isError: true,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto h-[calc(100vh-8.5rem)] flex flex-col bg-white rounded-2xl border border-slate-200 shadow-2xs overflow-hidden">
      {/* Header */}
      <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/70">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-indigo-600 text-white flex items-center justify-center">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <h2 className="font-display font-bold text-sm text-slate-900">
              AI Finance Copilot
            </h2>
            <p className="text-[11px] text-slate-500 flex items-center gap-1">
              <ShieldCheck className="w-3 h-3 text-emerald-600" />
              Whitelist-validated JSON filter • User-scoped ORM
            </p>
          </div>
        </div>
        <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-600">
          {user?.plan === 'pro' ? 'Pro • Unlimited' : 'Free • 20/month'}
        </span>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`flex items-start gap-3 ${
              msg.role === 'user' ? 'flex-row-reverse' : ''
            }`}
          >
            <div
              className={`w-8 h-8 rounded-xl flex items-center justify-center shrink-0 ${
                msg.role === 'user'
                  ? 'bg-slate-900 text-white'
                  : 'bg-indigo-50 text-indigo-600 border border-indigo-100'
              }`}
            >
              {msg.role === 'user' ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
            </div>

            <div
              className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                msg.role === 'user'
                  ? 'bg-indigo-600 text-white'
                  : msg.isError
                  ? 'bg-rose-50 text-rose-800 border border-rose-200'
                  : 'bg-slate-100 text-slate-800'
              }`}
            >
              <p className="whitespace-pre-wrap">{msg.content}</p>

              {msg.structuredFilter && (
                <details className="mt-2.5 pt-2 border-t border-slate-200/70 text-xs">
                  <summary className="inline-flex items-center gap-1 font-semibold text-indigo-700 cursor-pointer">
                    <Code2 className="w-3.5 h-3.5" />
                    Verified Filter JSON
                  </summary>
                  <pre className="mt-1.5 p-2.5 rounded-lg bg-slate-900 text-emerald-300 font-mono-num text-[11px] overflow-x-auto">
                    {JSON.stringify(msg.structuredFilter, null, 2)}
                  </pre>
                </details>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-2 text-xs text-slate-500 pl-11">
            <span className="w-2 h-2 rounded-full bg-indigo-500 animate-bounce" />
            Translating question into safe query...
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Suggested prompts */}
      <div className="px-5 py-2.5 border-t border-slate-100 bg-slate-50/50 flex flex-wrap gap-2">
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            onClick={() => sendQuestion(q)}
            disabled={loading}
            className="text-xs px-3 py-1.5 rounded-full bg-white border border-slate-200 hover:border-indigo-300 hover:text-indigo-700 text-slate-600 transition-colors cursor-pointer"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion();
        }}
        className="p-4 border-t border-slate-200 bg-white flex items-center gap-2.5"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about your expenses, invoices, or payments..."
          className="flex-1 px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white text-sm font-semibold flex items-center gap-1.5 transition-colors cursor-pointer"
        >
          <Send className="w-4 h-4" />
          Ask
        </button>
      </form>
    </div>
  );
}
