import api from './client';

export const authAPI = {
  login: (credentials) => api.post('/token/', credentials),
  register: (data) => api.post('/auth/register/', data),
  me: () => api.get('/auth/me/'),
  updateMe: (data) => api.patch('/auth/me/', data),
};

export const clientsAPI = {
  list: () => api.get('/clients/'),
  create: (data) => api.post('/clients/', data),
  update: (id, data) => api.patch(`/clients/${id}/`, data),
  remove: (id) => api.delete(`/clients/${id}/`),
};

export const invoicesAPI = {
  list: () => api.get('/invoices/'),
  get: (id) => api.get(`/invoices/${id}/`),
  create: (data) => api.post('/invoices/', data),
  update: (id, data) => api.put(`/invoices/${id}/`, data),
  patch: (id, data) => api.patch(`/invoices/${id}/`, data),
  remove: (id) => api.delete(`/invoices/${id}/`),
  markPaid: (id, paid_date) =>
    api.post(`/invoices/${id}/mark-paid/`, paid_date ? { paid_date } : {}),
};

export const paymentsAPI = {
  list: () => api.get('/payments/'),
  create: (data) => api.post('/payments/', data),
};

export const expensesAPI = {
  list: () => api.get('/expenses/'),
  create: (data) => api.post('/expenses/', data),
  update: (id, data) => api.patch(`/expenses/${id}/`, data),
  remove: (id) => api.delete(`/expenses/${id}/`),
  exportCsv: () => api.get('/expenses/export/csv/', { responseType: 'blob' }),
};

export const receiptsAPI = {
  list: () => api.get('/receipts/'),
  get: (id) => api.get(`/receipts/${id}/`),
  upload: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/receipts/upload/', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
};

export const insightsAPI = {
  dashboardSummary: () => api.get('/dashboard/summary/'),
  dashboardMonthly: () => api.get('/dashboard/monthly/'),
  dashboardByCategory: () => api.get('/dashboard/by-category/'),
  forecastLatest: () => api.get('/forecast/'),
  forecastRefresh: (horizon_days = 60) =>
    api.post('/forecast/refresh/', { horizon_days }),
  alerts: () => api.get('/alerts/'),
  markAlertRead: (id) => api.post(`/alerts/${id}/read/`),
};
