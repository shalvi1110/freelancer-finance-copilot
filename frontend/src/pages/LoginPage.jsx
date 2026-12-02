import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Sparkles, ArrowRight, ShieldCheck, TrendingUp, ScanLine, Bell } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useToast } from '../components/Toast';

export default function LoginPage() {
  const { login } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await login(username, password);
      addToast('Welcome back!', 'success');
      navigate('/');
    } catch (err) {
      if (!err.response) {
        setError('Cannot connect to backend server (http://localhost:8000). Please make sure Django is running.');
      } else {
        const msg =
          err.response?.data?.detail ||
          'Invalid username or password. Please try again.';
        setError(msg);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Left Brand Panel */}
      <div className="hidden lg:flex lg:w-1/2 bg-slate-900 text-white p-12 flex-col justify-between relative overflow-hidden">
        <div className="absolute -top-24 -right-24 w-96 h-96 bg-indigo-600/20 rounded-full blur-3xl" />
        <div className="absolute -bottom-24 -left-24 w-96 h-96 bg-emerald-500/15 rounded-full blur-3xl" />

        <div className="relative z-10 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-emerald-500 flex items-center justify-center shadow-lg">
            <Sparkles className="w-5 h-5 text-white" />
          </div>
          <span className="font-display font-bold text-xl tracking-tight">FinCopilot</span>
        </div>

        <div className="relative z-10 max-w-md space-y-6">
          <h2 className="font-display font-extrabold text-4xl leading-tight tracking-tight">
            Existing tools record your money;{' '}
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-400 to-emerald-400">
              mine predicts what&apos;s next.
            </span>
          </h2>
          <p className="text-slate-300 text-base leading-relaxed">
            Built for Indian freelancers and small agencies to track invoices, scan receipts with OCR, spot late-paying clients, and forecast 60-day cash flow.
          </p>

          <div className="grid grid-cols-2 gap-4 pt-2">
            <div className="p-3.5 rounded-xl bg-slate-800/70 border border-slate-700/60">
              <ScanLine className="w-5 h-5 text-indigo-400 mb-2" />
              <p className="text-sm font-semibold">Async Receipt OCR</p>
              <p className="text-xs text-slate-400 mt-0.5">Auto-extract &amp; categorize expenses</p>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-800/70 border border-slate-700/60">
              <ShieldCheck className="w-5 h-5 text-emerald-400 mb-2" />
              <p className="text-sm font-semibold">Late-Pay Risk</p>
              <p className="text-xs text-slate-400 mt-0.5">ML scoring on every invoice</p>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-800/70 border border-slate-700/60">
              <TrendingUp className="w-5 h-5 text-sky-400 mb-2" />
              <p className="text-sm font-semibold">60-Day Forecast</p>
              <p className="text-xs text-slate-400 mt-0.5">Early cash shortfall alerts</p>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-800/70 border border-slate-700/60">
              <Bell className="w-5 h-5 text-amber-400 mb-2" />
              <p className="text-sm font-semibold">Smart Alerts</p>
              <p className="text-xs text-slate-400 mt-0.5">Instant due &amp; shortfall warnings</p>
            </div>
          </div>
        </div>

        <p className="relative z-10 text-xs text-slate-500">
          Freelancer Finance Copilot • Django REST + React + Celery + scikit-learn
        </p>
      </div>

      {/* Right Login Form */}
      <div className="flex-1 flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md space-y-8">
          <div className="lg:hidden flex items-center gap-2.5 mb-4">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 to-emerald-500 flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-display font-bold text-xl text-slate-900">FinCopilot</span>
          </div>

          <div>
            <h1 className="font-display font-bold text-2xl sm:text-3xl text-slate-900">
              Sign in to your account
            </h1>
            <p className="text-sm text-slate-500 mt-1.5">
              Enter your credentials to access your financial copilot.
            </p>
          </div>

          {error && (
            <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-sm text-rose-700 font-medium">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">
                Username
              </label>
              <input
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="e.g. rahul_studio"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-shadow"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">
                Password
              </label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 bg-white text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-shadow"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white font-semibold text-sm flex items-center justify-center gap-2 shadow-sm transition-colors cursor-pointer"
            >
              {loading ? 'Signing in...' : 'Sign in'}
              {!loading && <ArrowRight className="w-4 h-4" />}
            </button>
          </form>

          <p className="text-center text-sm text-slate-600">
            Don&apos;t have an account?{' '}
            <Link to="/register" className="font-semibold text-indigo-600 hover:text-indigo-700">
              Create one free
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
