import { useEffect, useState, useRef } from 'react';
import {
  UploadCloud,
  ScanLine,
  CheckCircle2,
  Loader2,
  AlertCircle,
  FileImage,
  Sparkles,
} from 'lucide-react';
import { receiptsAPI, expensesAPI } from '../api/endpoints';
import { BACKEND_ORIGIN } from '../api/client';
import { usePolling } from '../hooks/usePolling';
import { useToast } from '../components/Toast';
import { EXPENSE_CATEGORIES, formatDateTime } from '../utils/format';
import { ReceiptStatusBadge } from '../components/Badges';

const todayISO = () => new Date().toISOString().slice(0, 10);

export default function ReceiptsPage() {
  const { addToast } = useToast();
  const fileInputRef = useRef(null);

  const [receipts, setReceipts] = useState([]);
  const [activeReceipt, setActiveReceipt] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [savingExpense, setSavingExpense] = useState(false);
  const [dragActive, setDragActive] = useState(false);

  const [reviewForm, setReviewForm] = useState({
    title: '',
    vendor: '',
    expense_date: todayISO(),
    amount: '',
    category: 'other',
    description: '',
  });

  const populateReviewForm = (receipt) => {
    const ext = receipt?.extracted_json || {};
    const vendor = ext.vendor || '';
    setReviewForm({
      title: vendor ? `${vendor} Receipt` : `Receipt #${receipt.id}`,
      vendor,
      expense_date: ext.date || todayISO(),
      amount: ext.amount != null ? String(ext.amount) : '',
      category: ext.suggested_category || 'other',
      description: '',
    });
  };

  const loadReceipts = async () => {
    try {
      const res = await receiptsAPI.list();
      const list = Array.isArray(res.data) ? res.data : res.data.results || [];
      setReceipts(list);
    } catch {
      addToast('Failed to load receipts', 'error');
    }
  };

  useEffect(() => {
    loadReceipts();
  }, []);

  const isPolling =
    activeReceipt &&
    (activeReceipt.status === 'uploaded' || activeReceipt.status === 'processing');

  usePolling(
    async () => {
      if (!activeReceipt) return;
      try {
        const res = await receiptsAPI.get(activeReceipt.id);
        const updated = res.data;
        setActiveReceipt(updated);
        setReceipts((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));

        if (updated.status === 'needs_review') {
          populateReviewForm(updated);
          addToast('OCR complete! Please review and confirm the extracted fields.', 'success');
        } else if (updated.status === 'failed') {
          addToast(`OCR failed: ${updated.error || 'Unknown error'}`, 'error');
        }
      } catch {
        // ignore transient poll error
      }
    },
    2000,
    !!isPolling
  );

  const handleFileUpload = async (file) => {
    if (!file) return;
    setUploading(true);
    try {
      const res = await receiptsAPI.upload(file);
      const created = res.data;
      setReceipts((prev) => [created, ...prev]);
      setActiveReceipt(created);
      if (created.status === 'needs_review') {
        populateReviewForm(created);
        addToast('OCR complete! Please review and confirm the extracted fields.', 'success');
      } else if (created.status === 'failed') {
        addToast(`OCR failed: ${created.error || 'Unknown error'}`, 'error');
      } else {
        addToast('Receipt uploaded! Running async OCR...', 'info');
      }
    } catch (err) {
      addToast(err.response?.data?.error || 'Upload failed', 'error');
    } finally {
      setUploading(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) handleFileUpload(file);
  };

  const handleConfirmExpense = async (e) => {
    e.preventDefault();
    if (!activeReceipt) return;
    setSavingExpense(true);
    try {
      const suggested = activeReceipt.extracted_json?.suggested_category;
      const confidence = activeReceipt.extracted_json?.confidence ?? null;

      await expensesAPI.create({
        title: reviewForm.title,
        vendor: reviewForm.vendor,
        expense_date: reviewForm.expense_date,
        amount: reviewForm.amount,
        category: reviewForm.category,
        description: reviewForm.description,
        source: 'ocr',
        receipt: activeReceipt.id,
        category_confidence: confidence,
        user_corrected: suggested ? reviewForm.category !== suggested : false,
      });

      addToast('Expense confirmed & saved!', 'success');
      setActiveReceipt((prev) => (prev ? { ...prev, status: 'done' } : null));
      loadReceipts();
    } catch (err) {
      const msg = err.response?.data
        ? JSON.stringify(err.response.data)
        : 'Could not save expense';
      addToast(msg, 'error');
    } finally {
      setSavingExpense(false);
    }
  };

  const selectReceipt = (r) => {
    setActiveReceipt(r);
    if (r.status === 'needs_review' || r.status === 'done') {
      populateReviewForm(r);
    }
  };

  const getFileUrl = (filePath) => {
    if (!filePath) return '';
    if (filePath.startsWith('http')) return filePath;
    return `${BACKEND_ORIGIN}${filePath}`;
  };

  return (
    <div className="space-y-6">
      {/* Upload Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-all ${
          dragActive
            ? 'border-indigo-500 bg-indigo-50/70'
            : 'border-slate-300 bg-white hover:border-indigo-400 hover:bg-slate-50/50'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp,application/pdf"
          className="hidden"
          onChange={(e) => handleFileUpload(e.target.files?.[0])}
        />
        <div className="w-12 h-12 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto mb-3">
          {uploading ? (
            <Loader2 className="w-6 h-6 animate-spin" />
          ) : (
            <UploadCloud className="w-6 h-6" />
          )}
        </div>
        <h3 className="font-display font-bold text-base text-slate-900">
          {uploading ? 'Uploading receipt...' : 'Drop a receipt here or click to upload'}
        </h3>
        <p className="text-xs text-slate-500 mt-1">
          Supports JPEG, PNG, WebP, or PDF (max 10 MB). Processed asynchronously via Celery + Tesseract OCR.
        </p>
      </div>

      {/* Main Split: Review Panel + Recent Receipts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Active Receipt Review */}
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 shadow-2xs overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ScanLine className="w-4 h-4 text-indigo-600" />
              <h3 className="font-display font-bold text-base text-slate-900">
                {activeReceipt ? `Receipt #${activeReceipt.id}` : 'OCR Review & Confirm'}
              </h3>
            </div>
            {activeReceipt && <ReceiptStatusBadge status={activeReceipt.status} />}
          </div>

          {!activeReceipt ? (
            <div className="p-12 text-center text-sm text-slate-500">
              Upload a receipt above or select one from the history list to review extracted fields.
            </div>
          ) : isPolling ? (
            <div className="p-12 text-center space-y-3">
              <Loader2 className="w-8 h-8 text-indigo-600 animate-spin mx-auto" />
              <h4 className="font-display font-semibold text-slate-900">
                Extracting vendor, date, and amount...
              </h4>
              <p className="text-xs text-slate-500">
                Polling every 2 seconds until Celery worker finishes OCR &amp; categorization.
              </p>
            </div>
          ) : activeReceipt.status === 'failed' ? (
            <div className="p-8 text-center space-y-2">
              <AlertCircle className="w-8 h-8 text-rose-500 mx-auto" />
              <h4 className="font-semibold text-rose-900">OCR Processing Failed</h4>
              <p className="text-xs text-rose-600">{activeReceipt.error || 'Please try another image.'}</p>
            </div>
          ) : (
            <div className="p-5 grid grid-cols-1 md:grid-cols-2 gap-6">
              {/* Image Preview + Raw Text */}
              <div className="space-y-3">
                <div className="rounded-xl border border-slate-200 bg-slate-50 overflow-hidden flex items-center justify-center min-h-[240px] max-h-[360px]">
                  {activeReceipt.file?.toLowerCase().endsWith('.pdf') ? (
                    <a
                      href={getFileUrl(activeReceipt.file)}
                      target="_blank"
                      rel="noreferrer"
                      className="text-sm font-semibold text-indigo-600 underline p-6"
                    >
                      Open PDF Receipt
                    </a>
                  ) : (
                    <img
                      src={getFileUrl(activeReceipt.file)}
                      alt={`Receipt ${activeReceipt.id}`}
                      className="max-h-[360px] object-contain"
                    />
                  )}
                </div>

                {activeReceipt.raw_text && (
                  <details className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                    <summary className="font-semibold text-slate-700 cursor-pointer">
                      View Raw OCR Text
                    </summary>
                    <pre className="mt-2 whitespace-pre-wrap text-slate-600 font-mono-num text-[11px] max-h-40 overflow-y-auto">
                      {activeReceipt.raw_text}
                    </pre>
                  </details>
                )}
              </div>

              {/* Editable Review Form */}
              <form onSubmit={handleConfirmExpense} className="space-y-3.5">
                {activeReceipt.extracted_json?.confidence != null && (
                  <div className="flex items-center justify-between px-3 py-2 rounded-xl bg-indigo-50 border border-indigo-100 text-xs">
                    <span className="flex items-center gap-1.5 font-semibold text-indigo-800">
                      <Sparkles className="w-3.5 h-3.5" />
                      OCR Confidence
                    </span>
                    <span className="font-mono-num font-bold text-indigo-900">
                      {Math.round(activeReceipt.extracted_json.confidence * 100)}%
                    </span>
                  </div>
                )}

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Expense Title *
                  </label>
                  <input
                    required
                    value={reviewForm.title}
                    onChange={(e) => setReviewForm({ ...reviewForm, title: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Amount *
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      required
                      value={reviewForm.amount}
                      onChange={(e) => setReviewForm({ ...reviewForm, amount: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm font-mono-num focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Date *
                    </label>
                    <input
                      type="date"
                      required
                      value={reviewForm.expense_date}
                      onChange={(e) =>
                        setReviewForm({ ...reviewForm, expense_date: e.target.value })
                      }
                      className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Vendor</label>
                  <input
                    value={reviewForm.vendor}
                    onChange={(e) => setReviewForm({ ...reviewForm, vendor: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Category (AI Suggested)
                  </label>
                  <select
                    value={reviewForm.category}
                    onChange={(e) => setReviewForm({ ...reviewForm, category: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  >
                    {EXPENSE_CATEGORIES.map((c) => (
                      <option key={c.value} value={c.value}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </div>

                <button
                  type="submit"
                  disabled={savingExpense || activeReceipt.status === 'done'}
                  className="w-full py-2.5 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-sm font-semibold flex items-center justify-center gap-2 transition-colors cursor-pointer"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  {activeReceipt.status === 'done'
                    ? 'Already Saved as Expense'
                    : savingExpense
                    ? 'Saving...'
                    : 'Confirm & Save Expense'}
                </button>
              </form>
            </div>
          )}
        </div>

        {/* Receipt History */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-2xs overflow-hidden flex flex-col">
          <div className="px-5 py-4 border-b border-slate-100">
            <h3 className="font-display font-bold text-base text-slate-900">Recent Uploads</h3>
            <p className="text-xs text-slate-500">Click any receipt to inspect or review</p>
          </div>
          <div className="divide-y divide-slate-100 overflow-y-auto max-h-[460px]">
            {receipts.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-400">No receipts uploaded yet.</div>
            ) : (
              receipts.map((r) => (
                <button
                  key={r.id}
                  onClick={() => selectReceipt(r)}
                  className={`w-full text-left p-4 flex items-center justify-between gap-3 hover:bg-slate-50 transition-colors cursor-pointer ${
                    activeReceipt?.id === r.id ? 'bg-indigo-50/60' : ''
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="p-2 rounded-lg bg-slate-100 text-slate-500 shrink-0">
                      <FileImage className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-slate-900 truncate">
                        {r.extracted_json?.vendor || `Receipt #${r.id}`}
                      </p>
                      <p className="text-[11px] text-slate-400">{formatDateTime(r.created_at)}</p>
                    </div>
                  </div>
                  <ReceiptStatusBadge status={r.status} />
                </button>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
