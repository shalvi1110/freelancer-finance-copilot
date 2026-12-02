import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  IndianRupee,
  TrendingUp,
  Clock,
  Receipt,
  AlertTriangle,
  ArrowUpRight,
  ScanLine,
  FilePlus2,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import { insightsAPI, invoicesAPI } from '../api/endpoints';
import { useAuth } from '../hooks/useAuth';
import { formatCurrency, formatDate, getCategoryLabel } from '../utils/format';
import { RiskBadge, InvoiceStatusBadge } from '../components/Badges';

const PIE_COLORS = ['#6366f1', '#10b981', '#0ea5e9', '#f59e0b', '#ec4899', '#8b5cf6', '#14b8a6', '#64748b'];

export default function DashboardPage() {
  const { user } = useAuth();
  const currency = user?.currency || 'INR';

  const [summary, setSummary] = useState(null);
  const [monthly, setMonthly] = useState([]);
  const [byCategory, setByCategory] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [forecast, setForecast] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadDashboard = async () => {
      setLoading(true);
      try {
        const [sumRes, monRes, catRes, invRes] = await Promise.all([
          insightsAPI.dashboardSummary(),
          insightsAPI.dashboardMonthly(),
          insightsAPI.dashboardByCategory(),
          invoicesAPI.list(),
        ]);
        setSummary(sumRes.data);
        const monthlyCombined =
          monRes.data?.monthly && monRes.data.monthly.length > 0
            ? monRes.data.monthly
            : (monRes.data?.expenses || []).map((e) => ({
                month: e.month,
                expenses: e.total,
                collected: 0,
              }));
        setMonthly(monthlyCombined);
        setByCategory(
          (catRes.data || []).map((c) => ({
            ...c,
            name: getCategoryLabel(c.category),
          }))
        );
        const invList = Array.isArray(invRes.data) ? invRes.data : invRes.data.results || [];
        setInvoices(invList);
      } catch (err) {
        console.error('Dashboard load error:', err);
      }

      try {
        const fcRes = await insightsAPI.forecastLatest();
        setForecast(fcRes.data);
      } catch {
        // 404 when no forecast generated yet is expected
        setForecast(null);
      } finally {
        setLoading(false);
      }
    };

    loadDashboard();
  }, []);

  if (loading) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 bg-white rounded-2xl border border-slate-200" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 h-80 bg-white rounded-2xl border border-slate-200" />
          <div className="h-80 bg-white rounded-2xl border border-slate-200" />
        </div>
      </div>
    );
  }

  const pendingInvoices = invoices
    .filter((inv) => inv.status !== 'paid')
    .slice(0, 5);

  return (
    <div className="space-y-6">
      {/* Shortfall Warning Banner */}
      {forecast?.shortfall_expected && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="p-2 rounded-xl bg-rose-100 text-rose-600 shrink-0">
              <AlertTriangle className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-display font-bold text-sm text-rose-900">
                Cash Shortfall Predicted
              </h3>
              <p className="text-sm text-rose-700 mt-0.5">
                Projected minimum balance of{' '}
                <span className="font-mono-num font-semibold">
                  {formatCurrency(forecast.min_balance, currency)}
                </span>{' '}
                on {formatDate(forecast.min_balance_date)}.
              </p>
            </div>
          </div>
          <Link
            to="/forecast"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold shrink-0 transition-colors"
          >
            View Forecast <ArrowUpRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      )}

      {/* Quick Actions Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-display font-bold text-xl text-slate-900">
            Welcome back{user?.business_name ? `, ${user.business_name}` : ''}
          </h2>
          <p className="text-sm text-slate-500">
            Here&apos;s your real-time cash, invoice risk, and expense overview.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to="/receipts"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 text-sm font-semibold shadow-2xs transition-colors"
          >
            <ScanLine className="w-4 h-4 text-indigo-600" />
            Scan Receipt
          </Link>
          <Link
            to="/invoices"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold shadow-2xs transition-colors"
          >
            <FilePlus2 className="w-4 h-4" />
            New Invoice
          </Link>
        </div>
      </div>

      {/* 4 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Total Billed
            </span>
            <div className="p-2 rounded-xl bg-indigo-50 text-indigo-600">
              <IndianRupee className="w-4 h-4" />
            </div>
          </div>
          <p className="font-mono-num text-2xl font-bold text-slate-900 mt-3">
            {formatCurrency(summary?.total_billed, currency)}
          </p>
          <p className="text-xs text-slate-500 mt-1">Across all invoices</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Total Collected
            </span>
            <div className="p-2 rounded-xl bg-emerald-50 text-emerald-600">
              <TrendingUp className="w-4 h-4" />
            </div>
          </div>
          <p className="font-mono-num text-2xl font-bold text-emerald-600 mt-3">
            {formatCurrency(summary?.total_collected, currency)}
          </p>
          <p className="text-xs text-slate-500 mt-1">Payments received</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Outstanding
            </span>
            <div className="p-2 rounded-xl bg-amber-50 text-amber-600">
              <Clock className="w-4 h-4" />
            </div>
          </div>
          <p className="font-mono-num text-2xl font-bold text-slate-900 mt-3">
            {formatCurrency(summary?.outstanding, currency)}
          </p>
          <p className="text-xs mt-1">
            {summary?.overdue_invoices > 0 ? (
              <span className="text-rose-600 font-semibold">
                {summary.overdue_invoices} overdue invoice{summary.overdue_invoices > 1 ? 's' : ''}
              </span>
            ) : (
              <span className="text-slate-500">No overdue invoices</span>
            )}
          </p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Total Expenses
            </span>
            <div className="p-2 rounded-xl bg-rose-50 text-rose-600">
              <Receipt className="w-4 h-4" />
            </div>
          </div>
          <p className="font-mono-num text-2xl font-bold text-slate-900 mt-3">
            {formatCurrency(summary?.total_expenses, currency)}
          </p>
          <p className="text-xs text-slate-500 mt-1">Tracked &amp; OCR scanned</p>
        </div>
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Monthly Expenses Bar Chart */}
        <div className="lg:col-span-2 bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-display font-bold text-base text-slate-900">
                Monthly Cash Flow
              </h3>
              <p className="text-xs text-slate-500">Collected revenue vs expenses by month</p>
            </div>
            <Link to="/expenses" className="text-xs font-semibold text-indigo-600 hover:text-indigo-700">
              View all →
            </Link>
          </div>
          {monthly.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400">
              No financial data yet. Record an invoice payment or expense to see monthly trends.
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={monthly} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 12, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    formatter={(val) => formatCurrency(val, currency)}
                    contentStyle={{
                      borderRadius: '12px',
                      border: '1px solid #e2e8f0',
                      boxShadow: '0 4px 12px rgba(0,0,0,0.08)',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar dataKey="collected" name="Collected" fill="#10b981" radius={[6, 6, 0, 0]} maxBarSize={36} />
                  <Bar dataKey="expenses" name="Expenses" fill="#6366f1" radius={[6, 6, 0, 0]} maxBarSize={36} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Category Breakdown Donut */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs">
          <div className="mb-4">
            <h3 className="font-display font-bold text-base text-slate-900">
              By Category
            </h3>
            <p className="text-xs text-slate-500">Expense distribution</p>
          </div>
          {byCategory.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400 text-center px-4">
              No categorized expenses yet.
            </div>
          ) : (
            <>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={byCategory}
                      dataKey="total"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={48}
                      outerRadius={76}
                      paddingAngle={3}
                    >
                      {byCategory.map((entry, idx) => (
                        <Cell key={entry.category} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(val) => formatCurrency(val, currency)} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-1.5 mt-2 max-h-28 overflow-y-auto">
                {byCategory.map((item, idx) => (
                  <div key={item.category} className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2">
                      <span
                        className="w-2.5 h-2.5 rounded-full shrink-0"
                        style={{ backgroundColor: PIE_COLORS[idx % PIE_COLORS.length] }}
                      />
                      <span className="text-slate-700 font-medium">{item.name}</span>
                    </div>
                    <span className="font-mono-num text-slate-900 font-semibold">
                      {formatCurrency(item.total, currency)}
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {/* Pending Invoices & AI Risk */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-2xs overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h3 className="font-display font-bold text-base text-slate-900">
              Pending Invoices &amp; Late-Payment Risk
            </h3>
            <p className="text-xs text-slate-500">
              ML risk predictions and expected payment dates
            </p>
          </div>
          <Link to="/invoices" className="text-xs font-semibold text-indigo-600 hover:text-indigo-700">
            Manage invoices →
          </Link>
        </div>

        {pendingInvoices.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No pending invoices. Create your first invoice to see AI payment risk scoring!
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-5 py-3 font-semibold">Invoice #</th>
                  <th className="px-5 py-3 font-semibold">Due Date</th>
                  <th className="px-5 py-3 font-semibold">Balance Due</th>
                  <th className="px-5 py-3 font-semibold">Status</th>
                  <th className="px-5 py-3 font-semibold">AI Risk</th>
                  <th className="px-5 py-3 font-semibold">Predicted Pay</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pendingInvoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="px-5 py-3.5 font-semibold text-slate-900">
                      {inv.invoice_number}
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">{formatDate(inv.due_date)}</td>
                    <td className="px-5 py-3.5 font-mono-num font-semibold text-slate-900">
                      {formatCurrency(inv.balance_due, currency)}
                    </td>
                    <td className="px-5 py-3.5">
                      <InvoiceStatusBadge status={inv.status} />
                    </td>
                    <td className="px-5 py-3.5">
                      <RiskBadge label={inv.risk_label} score={inv.risk_score} />
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">
                      {inv.predicted_pay_date ? formatDate(inv.predicted_pay_date) : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
