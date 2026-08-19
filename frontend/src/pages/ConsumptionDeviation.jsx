import { useEffect, useState } from 'react'
import api from '../api/client'

export default function ConsumptionDeviation() {
  const [selectedPeriod, setSelectedPeriod] = useState('')
  const [materials, setMaterials] = useState([])
  const [report, setReport] = useState([])
  const [form, setForm] = useState({ material_id: '', actual_quantity: '' })
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    api.get('/materials', { params: { limit: 200 } }).then((res) => setMaterials(res.data.items))
  }, [])

  useEffect(() => {
    if (!selectedPeriod) return
    setLoading(true)
    api.get(`/consumption-deviation/${selectedPeriod}`).then((res) => {
      setReport(res.data)
      setLoading(false)
    })
  }, [selectedPeriod])

  const submitActual = async (e) => {
    e.preventDefault()
    if (!form.material_id || !selectedPeriod) return
    await api.post('/actual-consumption', null, {
      params: {
        material_id: form.material_id,
        period_id: selectedPeriod,
        actual_quantity: parseFloat(form.actual_quantity) || 0,
      },
    })
    const res = await api.get(`/consumption-deviation/${selectedPeriod}`)
    setReport(res.data)
    setForm({ material_id: '', actual_quantity: '' })
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold">انحراف مصرف برنامه‌ای</h1>
        <p className="text-sm text-slate-500 mt-1">
          مقایسه مصرف واقعی (ورود دستی کارشناس) با مصرف برنامه‌ای محاسبه‌شده از BOM
        </p>
      </div>

      <input
        placeholder="شناسه دوره (Period ID) را وارد کنید"
        value={selectedPeriod}
        onChange={(e) => setSelectedPeriod(e.target.value)}
        className="border rounded-lg px-3 py-2 text-sm w-full max-w-md"
        dir="ltr"
      />

      {selectedPeriod && (
        <form onSubmit={submitActual} className="bg-white rounded-xl shadow-sm border p-5 space-y-3">
          <h2 className="font-semibold">ثبت مصرف واقعی</h2>
          <select
            value={form.material_id}
            onChange={(e) => setForm({ ...form, material_id: e.target.value })}
            className="border rounded-lg px-3 py-2 text-sm w-full"
            required
          >
            <option value="">— انتخاب ماده —</option>
            {materials.map((m) => (
              <option key={m.id} value={m.id}>
                {m.code} - {m.name}
              </option>
            ))}
          </select>
          <input
            type="number"
            placeholder="مقدار مصرف واقعی"
            value={form.actual_quantity}
            onChange={(e) => setForm({ ...form, actual_quantity: e.target.value })}
            className="border rounded-lg px-3 py-2 text-sm w-full"
            required
          />
          <button className="bg-slate-800 text-white px-4 py-2 rounded-lg text-sm">ثبت</button>
        </form>
      )}

      {loading && <p className="text-slate-400">در حال بارگذاری...</p>}

      {report.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr className="text-slate-500">
                <th className="text-right py-2 px-3">ماده</th>
                <th className="text-right py-2 px-3">برنامه‌ای</th>
                <th className="text-right py-2 px-3">واقعی</th>
                <th className="text-right py-2 px-3">انحراف</th>
                <th className="text-right py-2 px-3">درصد</th>
                <th className="text-right py-2 px-3">وضعیت</th>
              </tr>
            </thead>
            <tbody>
              {report.map((r) => (
                <tr key={r.material_id} className="border-t">
                  <td className="py-2 px-3">
                    {r.material_code} - {r.material_name}
                  </td>
                  <td className="py-2 px-3">{r.planned_quantity?.toLocaleString('fa-IR')}</td>
                  <td className="py-2 px-3">{r.actual_quantity?.toLocaleString('fa-IR')}</td>
                  <td className={`py-2 px-3 ${r.deviation_quantity < 0 ? 'text-blue-600' : 'text-red-600'}`}>
                    {r.deviation_quantity?.toLocaleString('fa-IR')}
                  </td>
                  <td className="py-2 px-3">{r.deviation_percentage ?? '-'}٪</td>
                  <td className="py-2 px-3">{r.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
