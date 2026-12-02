import { ShieldCheck, ShieldAlert, AlertTriangle, HelpCircle, Clock, CheckCircle2, FileText, XCircle } from 'lucide-react';
import { getCategoryLabel } from '../utils/format';

export function RiskBadge({ label, score }) {
  if (!label) {
    return (
      <span
        title="Cold start: fewer than 3 paid invoices for this client"
        className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200"
      >
        <HelpCircle className="w-3 h-3" />
        Not enough history
      </span>
    );
  }

  const config = {
    low: {
      bg: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      icon: <ShieldCheck className="w-3.5 h-3.5" />,
      text: 'Low Risk',
    },
    medium: {
      bg: 'bg-amber-50 text-amber-700 border-amber-200',
      icon: <AlertTriangle className="w-3.5 h-3.5" />,
      text: 'Medium Risk',
    },
    high: {
      bg: 'bg-rose-50 text-rose-700 border-rose-200',
      icon: <ShieldAlert className="w-3.5 h-3.5" />,
      text: 'High Risk',
    },
  };

  const c = config[label] || config.low;
  const pct = score != null ? ` (${Math.round(score * 100)}%)` : '';

  return (
    <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${c.bg}`}>
      {c.icon}
      {c.text}{pct}
    </span>
  );
}

export function InvoiceStatusBadge({ status }) {
  const config = {
    draft: 'bg-slate-100 text-slate-700 border-slate-200',
    sent: 'bg-sky-50 text-sky-700 border-sky-200',
    paid: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    overdue: 'bg-rose-50 text-rose-700 border-rose-200',
  };

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize border ${config[status] || config.draft}`}
    >
      {status}
    </span>
  );
}

export function ReceiptStatusBadge({ status }) {
  const config = {
    uploaded: {
      cls: 'bg-indigo-50 text-indigo-700 border-indigo-200',
      icon: <Clock className="w-3 h-3 animate-spin" />,
      label: 'Queued',
    },
    processing: {
      cls: 'bg-indigo-50 text-indigo-700 border-indigo-200',
      icon: <Clock className="w-3 h-3 animate-spin" />,
      label: 'Processing OCR',
    },
    needs_review: {
      cls: 'bg-amber-50 text-amber-700 border-amber-200',
      icon: <FileText className="w-3 h-3" />,
      label: 'Needs Review',
    },
    done: {
      cls: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      icon: <CheckCircle2 className="w-3 h-3" />,
      label: 'Saved',
    },
    failed: {
      cls: 'bg-rose-50 text-rose-700 border-rose-200',
      icon: <XCircle className="w-3 h-3" />,
      label: 'Failed',
    },
  };

  const c = config[status] || config.uploaded;

  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${c.cls}`}>
      {c.icon}
      {c.label}
    </span>
  );
}

export function CategoryBadge({ category }) {
  const colors = {
    software: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    equipment: 'bg-violet-50 text-violet-700 border-violet-200',
    travel: 'bg-sky-50 text-sky-700 border-sky-200',
    food: 'bg-orange-50 text-orange-700 border-orange-200',
    utilities: 'bg-teal-50 text-teal-700 border-teal-200',
    marketing: 'bg-pink-50 text-pink-700 border-pink-200',
    office_supplies: 'bg-amber-50 text-amber-700 border-amber-200',
    other: 'bg-slate-100 text-slate-700 border-slate-200',
  };

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${colors[category] || colors.other}`}
    >
      {getCategoryLabel(category)}
    </span>
  );
}
