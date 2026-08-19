import { useEffect, useState } from 'react'
import api from '../api/client'

const ACTION_LABEL = {
  expedite: 'جلوانداختن',
  postpone: 'عقب‌انداختن',
  cancel: 'لغو',
}

export default function Reschedule() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/reschedule-recommendations').then((res) => {
      setItems(res.data)
      setLoading(false)
    })
  }, [])

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">توصیه Reschedule سفارشات باز ({items.length})</h1>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {loading ? (
          <p className="p-5 text-slate-400">در حال بارگذاری...</p>
        ) : items.length === 0 ? (
          <p className="p-5 text-slate-400">هیچ توصیه‌ای وجود ندارد.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">تاریخ فعلی</th>
                <th className="text-right py-2 px-3">تاریخ پیشنهادی</th>
                <th className="text-right py-2 px-3">اقدام</th>
                <th className="text-right py-2 px-3">اختلاف (روز)</th>
                <th className="text-right py-2 px-3">دلیل</th>
              </tr>
            </thead>
            <tbody>
              {items.map((i) => (
                <tr key={i.id} className="border-t">
                  <td className="py-2 px-3">{i.current_due_date}</td>
                  <td className="py-2 px-3">{i.recommended_due_date}</td>
                  <td className="py-2 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-xs ${
                        i.action === 'expedite' ? 'bg-red-100 text-red-700' : 'bg-yellow-100 text-yellow-700'
                      }`}
                    >
                      {ACTION_LABEL[i.action] || i.action}
                    </span>
                  </td>
                  <td className="py-2 px-3">{i.days_delta}</td>
                  <td className="py-2 px-3 text-slate-500">{i.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
