import { useEffect, useState } from 'react'
import api from '../api/client'

export default function Dashboard() {
  const [runs, setRuns] = useState([])
  const [running, setRunning] = useState(false)
  const [message, setMessage] = useState('')

  const loadRuns = async () => {
    const res = await api.get('/mrp/runs')
    setRuns(res.data)
  }

  useEffect(() => {
    loadRuns()
  }, [])

  const triggerRun = async () => {
    setRunning(true)
    setMessage('')
    try {
      const res = await api.post('/mrp/run')
      setMessage(`اجرا با موفقیت انجام شد (${res.data.duration_seconds?.toFixed(2)} ثانیه)`)
      await loadRuns()
    } catch (err) {
      setMessage(err.response?.data?.detail || 'خطا در اجرای موتور MRP')
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold">داشبورد</h1>
        <button
          onClick={triggerRun}
          disabled={running}
          className="bg-slate-800 text-white px-4 py-2 rounded-lg text-sm disabled:opacity-60"
        >
          {running ? 'در حال اجرا...' : 'اجرای موتور MRP'}
        </button>
      </div>

      {message && (
        <div className="bg-blue-50 text-blue-700 text-sm rounded-lg p-3">{message}</div>
      )}

      <div className="bg-white rounded-xl shadow-sm border p-5">
        <h2 className="font-semibold mb-3">اجراهای اخیر</h2>
        {runs.length === 0 ? (
          <p className="text-sm text-slate-400">هنوز هیچ اجرایی ثبت نشده است.</p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-500 border-b">
                <th className="text-right py-2">تاریخ</th>
                <th className="text-right py-2">وضعیت</th>
                <th className="text-right py-2">مدت (ثانیه)</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id} className="border-b last:border-0">
                  <td className="py-2">{new Date(r.started_at).toLocaleString('fa-IR')}</td>
                  <td className="py-2">
                    <span
                      className={`px-2 py-1 rounded text-xs ${
                        r.status === 'success' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
                      }`}
                    >
                      {r.status}
                    </span>
                  </td>
                  <td className="py-2">{r.duration_seconds?.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
