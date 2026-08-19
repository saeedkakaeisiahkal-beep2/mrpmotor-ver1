import { useState, useEffect } from 'react'
import api from '../api/client'

export default function Settings() {
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [webhookUrl, setWebhookUrl] = useState('')
  const [webhookStatus, setWebhookStatus] = useState('')

  useEffect(() => {
    api.get('/settings/notification-webhook').then((res) => setWebhookUrl(res.data.webhook_url || ''))
  }, [])

  const saveWebhook = async (e) => {
    e.preventDefault()
    await api.post('/settings/notification-webhook', null, { params: { webhook_url: webhookUrl } })
    setWebhookStatus('ذخیره شد')
  }

  const testWebhook = async () => {
    setWebhookStatus('در حال تست...')
    const res = await api.post('/settings/notification-webhook/test')
    setWebhookStatus(res.data.success ? 'موفق ✅' : `ناموفق: ${res.data.reason || 'خطای اتصال'}`)
  }

  const handleUpload = async (e) => {
    e.preventDefault()
    if (!file) return
    setUploading(true)
    setError('')
    setResult(null)
    try {
      const form = new FormData()
      form.append('file', file)
      const res = await api.post('/import/excel', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 300000,
      })
      setResult(res.data.summary)
    } catch (err) {
      setError(err.response?.data?.detail || 'خطا در پردازش فایل')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h1 className="text-xl font-bold">تنظیمات و ورود اطلاعات</h1>
        <p className="text-sm text-slate-500 mt-1">
          فایل اکسل شرکت خود را بارگذاری کنید تا مواد، محصولات، BOM، MPS، موجودی و پارامترها
          به‌طور خودکار وارد سیستم شوند.
        </p>
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-5">
        <h2 className="font-semibold mb-4">بارگذاری فایل اکسل</h2>

        <form onSubmit={handleUpload} className="space-y-4">
          <input
            type="file"
            accept=".xlsx,.xlsm"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="block w-full text-sm border rounded-lg p-2"
          />
          <button
            type="submit"
            disabled={!file || uploading}
            className="bg-slate-800 text-white px-4 py-2 rounded-lg text-sm disabled:opacity-60"
          >
            {uploading ? 'در حال پردازش (ممکن است چند ثانیه طول بکشد)...' : 'بارگذاری و Import'}
          </button>
        </form>

        {error && <div className="bg-red-50 text-red-700 text-sm rounded-lg p-3 mt-4">{error}</div>}

        {result && (
          <div className="bg-green-50 text-green-700 text-sm rounded-lg p-4 mt-4 space-y-1">
            <div className="font-semibold mb-2">Import با موفقیت انجام شد:</div>
            <div>مواد: {result.materials?.toLocaleString('fa-IR')}</div>
            <div>محصولات: {result.products?.toLocaleString('fa-IR')}</div>
            <div>خطوط BOM: {result.bom_lines?.toLocaleString('fa-IR')}</div>
            <div>رکوردهای MPS: {result.mps_entries?.toLocaleString('fa-IR')}</div>
            <div>کلاس‌های سطح سرویس: {result.service_level_classes?.toLocaleString('fa-IR')}</div>
          </div>
        )}
      </div>

      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-800">
        پس از Import، برای مشاهده‌ی نتایج به داشبورد بروید و «اجرای موتور MRP» را بزنید تا
        تمام ماژول‌ها (طبقه‌بندی، Pegging، رهاسازی خرید، قابلیت تولید، پوشش روزانه) محاسبه شوند.
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-5">
        <h2 className="font-semibold mb-2">اعلان‌های خارجی (Slack / Teams / Webhook)</h2>
        <p className="text-xs text-slate-500 mb-4">
          آدرس Webhook خود (مثلاً Slack Incoming Webhook) را وارد کنید تا هشدارهای بحرانی
          پس از هر اجرای MRP به‌طور خودکار ارسال شوند.
        </p>
        <form onSubmit={saveWebhook} className="flex gap-2">
          <input
            value={webhookUrl}
            onChange={(e) => setWebhookUrl(e.target.value)}
            placeholder="https://hooks.slack.com/services/..."
            className="flex-1 border rounded-lg px-3 py-2 text-sm"
            dir="ltr"
          />
          <button className="bg-slate-800 text-white px-4 py-2 rounded-lg text-sm">ذخیره</button>
          <button type="button" onClick={testWebhook} className="border px-4 py-2 rounded-lg text-sm">
            تست اتصال
          </button>
        </form>
        {webhookStatus && <p className="text-sm mt-2 text-slate-600">{webhookStatus}</p>}
      </div>
    </div>
  )
}
