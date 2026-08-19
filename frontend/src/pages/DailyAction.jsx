import { useEffect, useState } from 'react'
import api from '../api/client'

const STATUS_STYLE = {
  below_ss: 'bg-red-100 text-red-700',
  below_rop: 'bg-yellow-100 text-yellow-700',
  excess: 'bg-blue-100 text-blue-700',
}

export default function DailyAction() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/daily-action').then((res) => {
      setItems(res.data)
      setLoading(false)
    })
  }, [])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold">اکشن روزانه</h1>
        <p className="text-sm text-slate-500 mt-1">فهرست موادی که همین امروز نیاز به اقدام دارند، به ترتیب اولویت</p>
      </div>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {loading ? (
          <p className="p-5 text-slate-400">در حال بارگذاری...</p>
        ) : items.length === 0 ? (
          <p className="p-5 text-slate-400">هیچ اقدام فوری‌ای لازم نیست.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">اولویت</th>
                <th className="text-right py-2 px-3">وضعیت</th>
                <th className="text-right py-2 px-3">موجودی فعلی</th>
                <th className="text-right py-2 px-3">نقطه سفارش مجدد</th>
                <th className="text-right py-2 px-3">پوشش (روز)</th>
                <th className="text-right py-2 px-3">اقدام پیشنهادی</th>
              </tr>
            </thead>
            <tbody>
              {items.map((i, idx) => (
                <tr key={idx} className="border-t">
                  <td className="py-2 px-3 font-bold">{i.priority}</td>
                  <td className="py-2 px-3">
                    <span className={`px-2 py-0.5 rounded text-xs ${STATUS_STYLE[i.status] || 'bg-slate-100'}`}>
                      {i.status}
                    </span>
                  </td>
                  <td className="py-2 px-3">{i.current_stock?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">{i.reorder_point?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">{i.coverage_days ?? '-'}</td>
                  <td className="py-2 px-3 text-slate-600">{i.recommended_action}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
