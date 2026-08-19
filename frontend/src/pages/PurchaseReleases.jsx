import { useEffect, useState } from 'react'
import api from '../api/client'

export default function PurchaseReleases() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    const res = await api.get('/purchase-releases')
    setItems(res.data)
    setLoading(false)
  }

  useEffect(() => {
    load()
  }, [])

  const approve = async (id) => {
    await api.post(`/purchase-releases/${id}/approve`)
    load()
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">رهاسازی سفارش خرید ({items.length})</h1>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {loading ? (
          <p className="p-5 text-slate-400">در حال بارگذاری...</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">تاریخ رهاسازی</th>
                <th className="text-right py-2 px-3">تاریخ نیاز</th>
                <th className="text-right py-2 px-3">مقدار پیشنهادی</th>
                <th className="text-right py-2 px-3">وضعیت</th>
                <th className="text-right py-2 px-3"></th>
              </tr>
            </thead>
            <tbody>
              {items.slice(0, 200).map((i) => (
                <tr key={i.id} className="border-t">
                  <td className="py-2 px-3">{i.release_date}</td>
                  <td className="py-2 px-3">{i.due_date}</td>
                  <td className="py-2 px-3">{i.recommended_quantity?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-xs ${
                        i.status === 'approved' ? 'bg-green-100 text-green-700' : 'bg-slate-100 text-slate-600'
                      }`}
                    >
                      {i.status}
                    </span>
                  </td>
                  <td className="py-2 px-3">
                    {i.status === 'pending' && (
                      <button
                        onClick={() => approve(i.id)}
                        className="text-xs bg-slate-800 text-white px-3 py-1 rounded"
                      >
                        تأیید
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
