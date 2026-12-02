import { useEffect, useState } from 'react';
import { RefreshCw, AlertTriangle, CheckCircle2, TrendingUp, Calendar } from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  BarChart,
  Bar,
} from 'recharts';
import { insightsAPI } from '../api/endpoints';
import { useAuth } from '../hooks/useAuth';
import { useToast } from '../components/Toast';
import { formatCurrency, formatDate, formatDateTime } from '../utils/format';

export default function ForecastPage() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const currency = user?.currency || 'INR';

  const [forecast, setForecast] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [horizon, setHorizon] = useState(60);

  const loadForecast = async () => {
    try {
      const res = await insightsAPI.forecastLatest();
      setForecast(res.data);
      if (res.data?.horizon_days) {
        setHorizon(res.data.horizon_days);
      }
    } catch {
      setForecast(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadForecast();
  }, []);

  const handleRefresh = async (targetHorizon = horizon) => {
    setRefreshing(true);
    try {
      const res = await insightsAPI.forecastRefresh(targetHorizon);
      if (res.data && res.data.data) {
        setForecast(res.data);
      } else {
        await loadForecast();
      }
      addToast('Forecast updated!', 'success');
    } catch {
      addToast('Failed to trigger forecast refresh', 'error');
    } finally {
      setRefreshing(false);
    }
  };

  const chartData = (forecast?.data || []).map((d) => ({
    ...d,
    shortDate: d.date?.slice(5) || d.date,
    balance: Number(d.balance ?? 0),
    inflow: Number(d.inflow ?? 0),
    outflow: Number(d.outflow ?? 0),
  }));

  const totalInflow = chartData.reduce((sum, d) => sum + d.inflow, 0);
  const totalOutflow = chartData.reduce((sum, d) => sum + d.outflow, 0);
  const netFlow = totalInflow - totalOutflow;

  return (
    <div className="space-y-6">
      {/* Header Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
        <div>
          <h2 className="font-display font-bold text-lg text-slate-900">
            Cash-Flow Projection
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Combines unpaid invoices (on predicted pay dates) with trailing 3-month daily spend and current/upcoming expenses.
            {forecast?.generated_at && (
              <span className="ml-1 text-slate-400">
                • Last updated {formatDateTime(forecast.generated_at)}
              </span>
            )}
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <select
            value={horizon}
            onChange={(e) => {
              const nextHorizon = Number(e.target.value);
              setHorizon(nextHorizon);
              handleRefresh(nextHorizon);
            }}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value={30}>30 Days</option>
            <option value={60}>60 Days</option>
            <option value={90}>90 Days</option>
          </select>

          <button
            onClick={() => handleRefresh(horizon)}
            disabled={refreshing}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white text-sm font-semibold shadow-2xs transition-colors cursor-pointer"
          >
            <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
            {refreshing ? 'Generating...' : 'Refresh Forecast'}
          </button>
        </div>
      </div>

      {loading ? (
        <div className="h-80 bg-white rounded-2xl border border-slate-200 animate-pulse" />
      ) : !forecast ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center space-y-3">
          <TrendingUp className="w-10 h-10 text-slate-300 mx-auto" />
          <h3 className="font-display font-bold text-slate-900">No forecast generated yet</h3>
          <p className="text-sm text-slate-500 max-w-md mx-auto">
            Click &ldquo;Refresh Forecast&rdquo; above to project your daily cash balance over the next {horizon} days.
          </p>
        </div>
      ) : (
        <>
          {/* Summary Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div
              className={`p-5 rounded-2xl border shadow-2xs ${
                forecast.shortfall_expected
                  ? 'bg-rose-50 border-rose-200'
                  : 'bg-emerald-50 border-emerald-200'
              }`}
            >
              <div className="flex items-center gap-2">
                {forecast.shortfall_expected ? (
                  <AlertTriangle className="w-5 h-5 text-rose-600" />
                ) : (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                )}
                <span
                  className={`text-xs font-bold uppercase tracking-wider ${
                    forecast.shortfall_expected ? 'text-rose-700' : 'text-emerald-700'
                  }`}
                >
                  Shortfall Status
                </span>
              </div>
              <p
                className={`font-display font-bold text-xl mt-2 ${
                  forecast.shortfall_expected ? 'text-rose-900' : 'text-emerald-900'
                }`}
              >
                {forecast.shortfall_expected ? 'Shortfall Expected' : 'Healthy Cash Flow'}
              </p>
              <p
                className={`text-xs mt-1 ${
                  forecast.shortfall_expected ? 'text-rose-700' : 'text-emerald-700'
                }`}
              >
                {forecast.shortfall_expected
                  ? 'Projected balance dips below zero during this window.'
                  : 'Balance stays positive across the forecast horizon.'}
              </p>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Lowest Projected Balance
              </span>
              <p
                className={`font-mono-num text-2xl font-bold mt-2 ${
                  Number(forecast.min_balance) < 0 ? 'text-rose-600' : 'text-slate-900'
                }`}
              >
                {formatCurrency(forecast.min_balance, currency)}
              </p>
              <p className="text-xs text-slate-500 mt-1">
                Starting from opening balance {formatCurrency(user?.opening_balance, currency)}
              </p>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Lowest Balance Date
                </span>
                <Calendar className="w-4 h-4 text-slate-400" />
              </div>
              <p className="font-display font-bold text-2xl text-slate-900 mt-2">
                {formatDate(forecast.min_balance_date)}
              </p>
              <p className="text-xs text-slate-500 mt-1">
                {forecast.horizon_days}-day projection window
              </p>
            </div>
          </div>

          {/* Projected Balance Area Chart */}
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
            <h3 className="font-display font-bold text-base text-slate-900 mb-1">
              Projected Daily Cash Balance
            </h3>
            <p className="text-xs text-slate-500 mb-4">
              Dashed line marks zero balance threshold
            </p>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="balGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#6366f1" stopOpacity={0.28} />
                      <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="shortDate" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    formatter={(val) => formatCurrency(val, currency)}
                    labelFormatter={(label) => `Date: ${label}`}
                    contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0' }}
                  />
                  <ReferenceLine y={0} stroke="#ef4444" strokeDasharray="4 4" />
                  <Area
                    type="monotone"
                    dataKey="balance"
                    name="Projected Balance"
                    stroke="#6366f1"
                    strokeWidth={2.5}
                    fill="url(#balGrad)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Daily Inflow vs Outflow */}
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
              <div>
                <h3 className="font-display font-bold text-base text-slate-900 mb-1">
                  Projected Inflows vs Outflows
                </h3>
                <p className="text-xs text-slate-500">
                  Expected unpaid invoice inflows vs daily baseline &amp; scheduled expenses
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 font-semibold font-mono-num">
                  Inflow: {formatCurrency(totalInflow, currency)}
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-rose-50 text-rose-700 font-semibold font-mono-num">
                  Outflow: {formatCurrency(totalOutflow, currency)}
                </span>
                <span
                  className={`px-2.5 py-1 rounded-lg font-semibold font-mono-num ${
                    netFlow >= 0 ? 'bg-slate-100 text-slate-800' : 'bg-amber-50 text-amber-800'
                  }`}
                >
                  Net: {formatCurrency(netFlow, currency)}
                </span>
              </div>
            </div>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="shortDate" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    formatter={(val) => formatCurrency(val, currency)}
                    contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0' }}
                  />
                  <Bar dataKey="inflow" name="Inflow" fill="#10b981" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="outflow" name="Outflow" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
