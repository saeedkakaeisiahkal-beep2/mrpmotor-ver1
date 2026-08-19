import { useEffect, useState } from 'react'
import api from '../api/client'

export default function Classification() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/classification').then((res) => {
      setItems(res.data)
      setLoading(false)
    })
  }, [])

  const grouped = items.reduce((acc, i) => {
    acc[i.combined_class] = (acc[i.combined_class] || 0) + 1
    return acc
  }, {})

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">طبقه‌بندی ABC/XYZ</h1>

      <div className="grid grid-cols-3 sm:grid-cols-9 gap-2">
        {['A', 'B', 'C'].flatMap((a) =>
          ['X', 'Y', 'Z'].map((x) => (
            <div key={a + x} className="bg-white border rounded-lg p-3 text-center">
              <div className="text-xs text-slate-400">{a}{x}</div>
              <div className="text-lg font-bold">{grouped[a + x] || 0}</div>
            </div>
          ))
        )}
      </div>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {loading ? (
          <p className="p-5 text-slate-400">در حال بارگذاری...</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">کلاس</th>
                <th className="text-right py-2 px-3">ارزش مصرف سالانه</th>
                <th className="text-right py-2 px-3">درصد تجمعی</th>
                <th className="text-right py-2 px-3">ضریب تغییرات (CV)</th>
              </tr>
            </thead>
            <tbody>
              {items.slice(0, 100).map((i, idx) => (
                <tr key={idx} className="border-t">
                  <td className="py-2 px-3 font-medium">{i.combined_class}</td>
                  <td className="py-2 px-3">{i.annual_usage_value?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">{i.cumulative_percentage}٪</td>
                  <td className="py-2 px-3">{i.coefficient_of_variation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
