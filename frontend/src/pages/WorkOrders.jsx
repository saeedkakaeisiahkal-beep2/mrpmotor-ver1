import { useEffect, useState } from 'react'
import api from '../api/client'

const STATUS_STYLE = {
  released: 'bg-blue-100 text-blue-700',
  in_progress: 'bg-yellow-100 text-yellow-700',
  completed: 'bg-green-100 text-green-700',
  closed: 'bg-slate-100 text-slate-600',
}

export default function WorkOrders() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    api.get('/work-orders').then((res) => {
      setItems(res.data)
      setLoading(false)
    })
  }

  useEffect(() => {
    load()
  }, [])

  const advance = async (id, current) => {
    const next = { released: 'in_progress', in_progress: 'completed', completed: 'closed' }[current]
    if (!next) return
    await api.post(`/work-orders/${id}/status`, null, { params: { new_status: next } })
    load()
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">دستورات تولید (Work Orders)</h1>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {loading ? (
          <p className="p-5 text-slate-400">در حال بارگذاری...</p>
        ) : items.length === 0 ? (
          <p className="p-5 text-slate-400">هنوز Work Order ای ساخته نشده.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">مقدار</th>
                <th className="text-right py-2 px-3">وضعیت</th>
                <th className="text-right py-2 px-3"></th>
              </tr>
            </thead>
            <tbody>
              {items.map((w) => (
                <tr key={w.id} className="border-t">
                  <td className="py-2 px-3">{w.quantity?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">
                    <span className={`px-2 py-0.5 rounded text-xs ${STATUS_STYLE[w.status]}`}>{w.status}</span>
                  </td>
                  <td className="py-2 px-3">
                    {w.status !== 'closed' && (
                      <button
                        onClick={() => advance(w.id, w.status)}
                        className="text-xs bg-slate-800 text-white px-3 py-1 rounded"
                      >
                        مرحله بعد
                      </button>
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
