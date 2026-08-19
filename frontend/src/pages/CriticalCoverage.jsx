import { useEffect, useState } from 'react'
import api from '../api/client'

export default function CriticalCoverage() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/critical-daily-coverage/summary').then((res) => {
      setItems(res.data)
      setLoading(false)
    })
  }, [])

  const sorted = items.slice().sort((a, b) => (a.day_stockout ?? 999) - (b.day_stockout ?? 999))

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold">پوشش روزانه کالاهای بحرانی</h1>
        <p className="text-sm text-slate-500 mt-1">
          پیش‌بینی روز به روز (افق ۳۲ روزه) برای موادی که در وضعیت بحرانی هستند
        </p>
      </div>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {loading ? (
          <p className="p-5 text-slate-400">در حال بارگذاری...</p>
        ) : items.length === 0 ? (
          <p className="p-5 text-slate-400">ماده بحرانی‌ای شناسایی نشد.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">روز افت زیر موجودی ایمنی</th>
                <th className="text-right py-2 px-3">روز اتمام موجودی (Stockout)</th>
              </tr>
            </thead>
            <tbody>
              {sorted.slice(0, 100).map((i, idx) => (
                <tr key={idx} className="border-t">
                  <td className="py-2 px-3">
                    {i.day_below_ss ? (
                      <span className="px-2 py-0.5 rounded text-xs bg-yellow-100 text-yellow-700">
                        روز {i.day_below_ss.toLocaleString('fa-IR')}
                      </span>
                    ) : (
                      '—'
                    )}
                  </td>
                  <td className="py-2 px-3">
                    {i.day_stockout ? (
                      <span className="px-2 py-0.5 rounded text-xs bg-red-100 text-red-700">
                        روز {i.day_stockout.toLocaleString('fa-IR')}
                      </span>
                    ) : (
                      '—'
                    )}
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
