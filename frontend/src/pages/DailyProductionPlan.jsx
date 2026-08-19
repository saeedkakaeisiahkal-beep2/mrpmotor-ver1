import { useEffect, useState } from 'react'
import api from '../api/client'

const ROW_TYPES = [
  { key: 'demand', label: 'تقاضای روزانه', editable: false, color: 'text-slate-500' },
  { key: 'production', label: 'تولید روزانه', editable: true, color: 'text-slate-900 font-medium' },
  { key: 'export', label: 'تولید صادراتی', editable: false, color: 'text-blue-600' },
  { key: 'end_inventory', label: 'موجودی پایان روز', editable: false, color: 'text-slate-700' },
]

export default function DailyProductionPlan() {
  const [lines, setLines] = useState([])
  const [selectedLine, setSelectedLine] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [editing, setEditing] = useState(null)

  useEffect(() => {
    api.get('/production-lines').then((res) => setLines(res.data))
  }, [])

  const load = () => {
    setLoading(true)
    api
      .get('/daily-production-matrix', { params: selectedLine ? { production_line: selectedLine } : {} })
      .then((res) => {
        setData(res.data)
        setLoading(false)
      })
  }

  useEffect(() => {
    load()
  }, [selectedLine])

  const saveManual = async (productId, periodId, value) => {
    await api.post(`/daily-production-plan/${productId}/${periodId}`, null, {
      params: { production_qty: parseFloat(value) || 0, export_qty: 0 },
    })
    setEditing(null)
    load()
  }

  if (loading) return <p className="text-slate-400">در حال بارگذاری...</p>
  if (!data || data.products.length === 0)
    return (
      <div className="space-y-4">
        <h1 className="text-xl font-bold">برنامه تولید روزانه</h1>
        <p className="text-slate-400">
          داده‌ای وجود ندارد — ابتدا از داشبورد «اجرای موتور MRP» را بزنید تا برنامه‌ی ۳۲ روزه ساخته شود.
        </p>
      </div>
    )

  const grouped = {}
  for (const p of data.products) {
    grouped[p.production_line] = grouped[p.production_line] || []
    grouped[p.production_line].push(p)
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-xl font-bold">برنامه تولید روزانه</h1>
          <p className="text-sm text-slate-500 mt-1">
            افق ۳۲ روزه، گروه‌بندی‌شده بر اساس خط تولید - مطابق شیت «تحلیل_تولید_روزانه» فایل اصلی
          </p>
        </div>
        <select
          value={selectedLine}
          onChange={(e) => setSelectedLine(e.target.value)}
          className="border rounded-lg px-3 py-2 text-sm"
        >
          <option value="">همه خطوط تولید</option>
          {lines.map((l) => (
            <option key={l} value={l}>
              {l}
            </option>
          ))}
        </select>
      </div>

      {Object.entries(grouped).map(([lineName, products]) => (
        <div key={lineName} className="bg-white rounded-xl shadow-sm border overflow-hidden">
          <div className="bg-slate-800 text-white px-4 py-2 font-semibold text-sm">خط تولید: {lineName}</div>
          <div className="overflow-x-auto">
            <table className="text-sm border-collapse">
              <thead>
                <tr className="bg-slate-50">
                  <th className="sticky right-0 bg-slate-50 text-right py-2 px-3 border-l min-w-[220px]">محصول</th>
                  <th className="text-right py-2 px-2 border-l min-w-[100px]">ردیف</th>
                  {data.periods.map((p) => (
                    <th key={p.id} className="text-center py-2 px-2 min-w-[70px] text-xs text-slate-400 font-normal">
                      روز {p.sequence.toLocaleString('fa-IR')}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {products.map((product) => (
                  <ProductRows
                    key={product.product_id}
                    product={product}
                    periods={data.periods}
                    editing={editing}
                    setEditing={setEditing}
                    saveManual={saveManual}
                  />
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
    </div>
  )
}

function ProductRows({ product, periods, editing, setEditing, saveManual }) {
  return (
    <>
      {ROW_TYPES.map((rowType, rowIdx) => (
        <tr key={rowType.key} className={rowIdx === 0 ? 'border-t-2 border-slate-200' : 'border-t border-slate-100'}>
          {rowIdx === 0 ? (
            <td rowSpan={4} className="sticky right-0 bg-white align-top py-2 px-3 border-l">
              <div className="font-medium">{product.product_code}</div>
              <div className="text-xs text-slate-400">{product.product_name}</div>
            </td>
          ) : null}
          <td className={`py-1 px-2 border-l text-xs ${rowType.color}`}>{rowType.label}</td>
          {product.days.map((day, idx) => {
            const period = periods[idx]
            const value = day[rowType.key]
            const isEditingCell = rowType.editable && editing?.productId === product.product_id && editing?.periodId === period.id

            return (
              <td key={period.id} className={`text-center py-1 px-1 ${rowType.color}`}>
                {isEditingCell ? (
                  <input
                    type="number"
                    autoFocus
                    defaultValue={value}
                    onBlur={(e) => saveManual(product.product_id, period.id, e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && e.target.blur()}
                    className="w-16 border rounded px-1 py-0.5 text-xs text-center"
                  />
                ) : rowType.editable ? (
                  <button
                    onClick={() => setEditing({ productId: product.product_id, periodId: period.id })}
                    className={`w-full px-1 py-0.5 rounded hover:bg-slate-100 ${day.is_manual ? 'bg-blue-50' : ''}`}
                  >
                    {Math.round(value).toLocaleString('fa-IR')}
                  </button>
                ) : (
                  <span className={value < 0 ? 'text-red-600 font-medium' : ''}>
                    {Math.round(value).toLocaleString('fa-IR')}
                  </span>
                )}
              </td>
            )
          })}
        </tr>
      ))}
    </>
  )
}
