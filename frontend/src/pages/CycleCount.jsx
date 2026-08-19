import { useEffect, useState } from 'react'
import api from '../api/client'

export default function CycleCount() {
  const [items, setItems] = useState([])

  const load = () => {
    api.get('/cycle-counts', { params: { pending_only: true } }).then((res) => setItems(res.data))
  }

  useEffect(() => {
    load()
  }, [])

  const generate = async () => {
    await api.post('/cycle-counts/generate-due')
    load()
  }

  const submit = async (id) => {
    const qty = parseFloat(prompt('مقدار شمارش‌شده فیزیکی؟') || '')
    if (!isNaN(qty)) {
      await api.post(`/cycle-counts/${id}/submit`, null, { params: { counted_qty: qty } })
      load()
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold">شمارش دوره‌ای موجودی (Cycle Count)</h1>
        <button onClick={generate} className="bg-slate-800 text-white px-4 py-2 rounded-lg text-sm">
          تولید شمارش‌های موعد‌رسیده
        </button>
      </div>
      <p className="text-sm text-slate-500">تناوب بر اساس کلاس ABC: A ماهانه، B فصلی، C سالانه</p>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {items.length === 0 ? (
          <p className="p-5 text-slate-400">شمارش در انتظاری نیست.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">تاریخ</th>
                <th className="text-right py-2 px-3">موجودی سیستمی</th>
                <th className="text-right py-2 px-3">انحراف</th>
                <th className="text-right py-2 px-3"></th>
              </tr>
            </thead>
            <tbody>
              {items.slice(0, 100).map((c) => (
                <tr key={c.id} className="border-t">
                  <td className="py-2 px-3">{c.count_date}</td>
                  <td className="py-2 px-3">{c.system_qty?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">{c.variance_percent != null ? `${c.variance_percent}٪` : '-'}</td>
                  <td className="py-2 px-3">
                    <button onClick={() => submit(c.id)} className="text-xs bg-slate-800 text-white px-3 py-1 rounded">
                      ثبت شمارش
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
