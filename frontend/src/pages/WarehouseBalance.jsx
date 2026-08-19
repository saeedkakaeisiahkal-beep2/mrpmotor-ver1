import { useEffect, useState } from 'react'
import api from '../api/client'

export default function WarehouseBalance() {
  const [suggestions, setSuggestions] = useState([])
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    api.get('/warehouse-balance').then((res) => {
      setSuggestions(res.data)
      setLoading(false)
    })
  }

  useEffect(() => {
    load()
  }, [])

  const createTransfer = async (s) => {
    await api.post('/warehouse-transfers', null, {
      params: {
        material_id: s.material_id,
        from_warehouse_id: s.from_warehouse_id,
        to_warehouse_id: s.to_warehouse_id,
        quantity: s.suggested_quantity,
      },
    })
    load()
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold">توازن انبارها (Warehouse Balancing)</h1>
        <p className="text-sm text-slate-500 mt-1">
          پیشنهاد انتقال بین انبارها وقتی موجودی یک ماده نامتوازن پخش شده - نیازمند حداقل ۲ انبار ثبت‌شده
        </p>
      </div>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {loading ? (
          <p className="p-5 text-slate-400">در حال بارگذاری...</p>
        ) : suggestions.length === 0 ? (
          <p className="p-5 text-slate-400">پیشنهاد انتقالی وجود ندارد (یا کمتر از ۲ انبار ثبت شده).</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">ماده</th>
                <th className="text-right py-2 px-3">مقدار پیشنهادی</th>
                <th className="text-right py-2 px-3"></th>
              </tr>
            </thead>
            <tbody>
              {suggestions.map((s, idx) => (
                <tr key={idx} className="border-t">
                  <td className="py-2 px-3">{s.material_code}</td>
                  <td className="py-2 px-3">{s.suggested_quantity?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">
                    <button onClick={() => createTransfer(s)} className="text-xs bg-slate-800 text-white px-3 py-1 rounded">
                      ثبت انتقال
                    </button>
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
