import { useEffect, useState } from 'react'
import api from '../api/client'

export default function InventoryStatus() {
  const [items, setItems] = useState([])
  const [filter, setFilter] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/inventory-status', { params: filter ? { status_filter: filter } : {} }).then((res) => {
      setItems(res.data)
      setLoading(false)
    })
  }, [filter])

  const counts = items.reduce((acc, i) => {
    acc[i.status] = (acc[i.status] || 0) + 1
    return acc
  }, {})

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">داشبورد سلامت موجودی</h1>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {['healthy', 'below_rop', 'below_ss', 'excess'].map((s) => (
          <button
            key={s}
            onClick={() => setFilter(filter === s ? '' : s)}
            className={`bg-white border rounded-lg p-3 text-center ${filter === s ? 'ring-2 ring-slate-800' : ''}`}
          >
            <div className="text-xs text-slate-400">{s}</div>
            <div className="text-lg font-bold">{counts[s] || 0}</div>
          </button>
        ))}
      </div>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {loading ? (
          <p className="p-5 text-slate-400">در حال بارگذاری...</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">موجودی فعلی</th>
                <th className="text-right py-2 px-3">SS</th>
                <th className="text-right py-2 px-3">ROP</th>
                <th className="text-right py-2 px-3">سطح سفارش‌تا</th>
                <th className="text-right py-2 px-3">پوشش (روز)</th>
                <th className="text-right py-2 px-3">ارزش موجودی</th>
                <th className="text-right py-2 px-3">وضعیت</th>
              </tr>
            </thead>
            <tbody>
              {items.slice(0, 200).map((i, idx) => (
                <tr key={idx} className="border-t">
                  <td className="py-2 px-3">{i.current_stock?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">{i.safety_stock?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">{i.reorder_point?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">{i.order_up_to_level?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">{i.coverage_days ?? '-'}</td>
                  <td className="py-2 px-3">{i.inventory_value?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">{i.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
