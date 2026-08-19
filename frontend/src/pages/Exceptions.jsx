import { useEffect, useState } from 'react'
import api from '../api/client'

const SEVERITY_STYLE = {
  critical: 'bg-red-100 text-red-700',
  warning: 'bg-yellow-100 text-yellow-700',
  info: 'bg-blue-100 text-blue-700',
}

export default function Exceptions() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/mrp/exceptions').then((res) => {
      setItems(res.data)
      setLoading(false)
    })
  }, [])

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">پیام‌های استثنا ({items.length})</h1>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {loading ? (
          <p className="p-5 text-slate-400">در حال بارگذاری...</p>
        ) : items.length === 0 ? (
          <p className="p-5 text-slate-400">هیچ استثنایی ثبت نشده — یا هنوز MRP اجرا نشده است.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">شدت</th>
                <th className="text-right py-2 px-3">دسته</th>
                <th className="text-right py-2 px-3">پیام</th>
                <th className="text-right py-2 px-3">تاریخ</th>
              </tr>
            </thead>
            <tbody>
              {items.map((e) => (
                <tr key={e.id} className="border-t">
                  <td className="py-2 px-3">
                    <span className={`px-2 py-0.5 rounded text-xs ${SEVERITY_STYLE[e.severity]}`}>
                      {e.severity}
                    </span>
                  </td>
                  <td className="py-2 px-3">{e.category}</td>
                  <td className="py-2 px-3">{e.message}</td>
                  <td className="py-2 px-3 text-slate-400">
                    {new Date(e.created_at).toLocaleDateString('fa-IR')}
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
