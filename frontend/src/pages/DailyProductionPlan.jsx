import { useEffect, useState } from 'react'
import api from '../api/client'

export default function DailyProductionPlan() {
  const [products, setProducts] = useState([])
  const [selectedProduct, setSelectedProduct] = useState('')
  const [periods, setPeriods] = useState([])
  const [plan, setPlan] = useState([])
  const [loading, setLoading] = useState(false)
  const [editing, setEditing] = useState(null) // { daily_period_id, value }

  useEffect(() => {
    api.get('/materials/products/list', { params: { limit: 200 } }).then((res) => setProducts(res.data.items))
    api.get('/daily-periods').then((res) => setPeriods(res.data))
  }, [])

  useEffect(() => {
    if (!selectedProduct) return
    setLoading(true)
    api.get(`/daily-production-plan/${selectedProduct}`).then((res) => {
      setPlan(res.data)
      setLoading(false)
    })
  }, [selectedProduct])

  const periodById = Object.fromEntries(periods.map((p) => [p.id, p]))

  const saveManual = async (dailyPeriodId, productionQty) => {
    await api.post(
      `/daily-production-plan/${selectedProduct}/${dailyPeriodId}`,
      null,
      { params: { production_qty: productionQty, export_qty: 0 } }
    )
    const res = await api.get(`/daily-production-plan/${selectedProduct}`)
    setPlan(res.data)
    setEditing(null)
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold">برنامه تولید روزانه</h1>
        <p className="text-sm text-slate-500 mt-1">
          افق ۳۲ روزه - می‌توانید مقدار تولید روزانه را دستی وارد کنید (پیش‌فرض: تولید = تقاضا)
        </p>
      </div>

      <select
        value={selectedProduct}
        onChange={(e) => setSelectedProduct(e.target.value)}
        className="border rounded-lg px-3 py-2 text-sm w-full max-w-md"
      >
        <option value="">— انتخاب محصول —</option>
        {products.map((p) => (
          <option key={p.id} value={p.id}>
            {p.code} - {p.name}
          </option>
        ))}
      </select>

      {loading && <p className="text-slate-400">در حال بارگذاری...</p>}

      {!loading && selectedProduct && plan.length === 0 && (
        <p className="text-slate-400">این محصول در ماه جاری برنامه تولید (MPS) ندارد.</p>
      )}

      {plan.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm border overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">روز</th>
                <th className="text-right py-2 px-3">تقاضا</th>
                <th className="text-right py-2 px-3">تولید</th>
                <th className="text-right py-2 px-3">موجودی پایان روز</th>
                <th className="text-right py-2 px-3"></th>
              </tr>
            </thead>
            <tbody>
              {plan.map((row) => (
                <tr key={row.daily_period_id} className="border-t">
                  <td className="py-2 px-3">{periodById[row.daily_period_id]?.sequence}</td>
                  <td className="py-2 px-3">{row.planned_demand?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">
                    {editing?.daily_period_id === row.daily_period_id ? (
                      <input
                        type="number"
                        autoFocus
                        defaultValue={row.planned_production ?? row.planned_demand}
                        onBlur={(e) => saveManual(row.daily_period_id, parseFloat(e.target.value) || 0)}
                        onKeyDown={(e) => e.key === 'Enter' && e.target.blur()}
                        className="border rounded px-2 py-1 w-24 text-sm"
                      />
                    ) : (
                      <button
                        onClick={() => setEditing({ daily_period_id: row.daily_period_id })}
                        className={`px-2 py-1 rounded ${
                          row.is_manual_override ? 'bg-blue-50 text-blue-700' : 'text-slate-600 hover:bg-slate-50'
                        }`}
                      >
                        {(row.planned_production ?? row.planned_demand)?.toLocaleString('fa-IR')}
                      </button>
                    )}
                  </td>
                  <td
                    className={`py-2 px-3 ${row.end_of_day_inventory < 0 ? 'text-red-600 font-medium' : ''}`}
                  >
                    {row.end_of_day_inventory?.toLocaleString('fa-IR')}
                  </td>
                  <td className="py-2 px-3">
                    {row.is_manual_override && <span className="text-xs text-blue-600">دستی</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
