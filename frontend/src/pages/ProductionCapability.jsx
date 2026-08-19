import { useEffect, useState } from 'react'
import api from '../api/client'

export default function ProductionCapability() {
  const [items, setItems] = useState([])
  const [constraints, setConstraints] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      api.get('/production-capability'),
      api.get('/production-constraints', { params: { status_filter: 'constrained' } }),
    ]).then(([cap, cons]) => {
      setItems(cap.data)
      setConstraints(cons.data)
      setLoading(false)
    })
  }, [])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold">قابلیت تولید (اتصال موجودی ↔ برنامه‌ریزی تولید)</h1>
        <p className="text-sm text-slate-500 mt-1">
          سقف تولید فعلی هر محصول بر اساس موجودی مواد و شناسایی ماده گلوگاه
        </p>
      </div>

      {constraints.length > 0 && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4">
          <h2 className="font-semibold text-red-700 mb-2">
            {constraints.length} محصول با محدودیت تولید پیش‌بینی‌شده
          </h2>
          <p className="text-sm text-red-600">
            این محصولات در یکی از دوره‌های آینده به خاطر کمبود یک ماده متوقف خواهند شد.
          </p>
        </div>
      )}

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {loading ? (
          <p className="p-5 text-slate-400">در حال بارگذاری...</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">سقف تولید</th>
                <th className="text-right py-2 px-3">ماده گلوگاه</th>
                <th className="text-right py-2 px-3">موجودی گلوگاه</th>
                <th className="text-right py-2 px-3">موجودی ایمنی گلوگاه</th>
              </tr>
            </thead>
            <tbody>
              {items
                .slice()
                .sort((a, b) => a.producible_quantity - b.producible_quantity)
                .slice(0, 100)
                .map((i, idx) => (
                  <tr key={idx} className="border-t">
                    <td className="py-2 px-3">
                      <span
                        className={`font-medium ${
                          i.producible_quantity <= 0 ? 'text-red-600' : 'text-slate-800'
                        }`}
                      >
                        {i.producible_quantity?.toLocaleString('fa-IR')}
                      </span>
                    </td>
                    <td className="py-2 px-3 text-slate-500">{i.bottleneck_material_id?.slice(0, 8)}</td>
                    <td className="py-2 px-3">{i.bottleneck_available?.toLocaleString('fa-IR')}</td>
                    <td className="py-2 px-3">{i.bottleneck_safety_stock?.toLocaleString('fa-IR')}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
