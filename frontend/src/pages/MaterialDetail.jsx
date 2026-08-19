import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import api from '../api/client'
import CoveragePulse from '../components/CoveragePulse'

export default function MaterialDetail() {
  const { id } = useParams()
  const [material, setMaterial] = useState(null)
  const [pegging, setPegging] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get(`/materials/${id}`).then((res) => {
      setMaterial(res.data)
      setLoading(false)
    })
    api.get(`/pegging/${id}`).then((res) => setPegging(res.data))
  }, [id])

  if (loading) return <p className="text-slate-400">در حال بارگذاری...</p>
  if (!material) return <p className="text-red-500">ماده یافت نشد</p>

  const pulsePeriods = (material.coverage_pulse || []).map((p) => ({
    period_id: p.period_id,
    status: p.status,
    projected_on_hand: p.projected_on_hand,
    net_requirement: p.net_requirement,
  }))

  return (
    <div className="space-y-6">
      <Link to="/materials" className="text-sm text-blue-600 hover:underline">
        ← بازگشت به فهرست مواد
      </Link>

      <div className="bg-white rounded-xl shadow-sm border p-5">
        <h1 className="text-xl font-bold">
          {material.name} <span className="text-slate-400 text-base">({material.code})</span>
        </h1>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-4 text-sm">
          <Info label="واحد" value={material.unit} />
          <Info label="لیدتایم" value={`${material.lead_time_days} روز`} />
          <Info label="موجودی جاری" value={material.current_on_hand} />
          <Info label="موجودی ایمنی" value={material.safety_stock} />
          <Info label="کلاس ABC" value={material.abc_class || '-'} />
          <Info label="کلاس XYZ" value={material.xyz_class || '-'} />
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-5">
        <h2 className="font-semibold mb-3">ضربان پوشش (۳۶ ماهه)</h2>
        <CoveragePulse periods={pulsePeriods} />
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-5">
        <h2 className="font-semibold mb-3">ردیابی منشا تقاضا (Pegging)</h2>
        {pegging.length === 0 ? (
          <p className="text-sm text-slate-400">این ماده هنوز در هیچ BOM فعالی مصرف نشده یا MRP اجرا نشده است.</p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-400 border-b">
                <th className="text-right py-2">سطح BOM</th>
                <th className="text-right py-2">مقدار نیاز</th>
              </tr>
            </thead>
            <tbody>
              {pegging.slice(0, 30).map((p, idx) => (
                <tr key={idx} className="border-b last:border-0">
                  <td className="py-2">{p.bom_level}</td>
                  <td className="py-2">{p.quantity_required?.toLocaleString('fa-IR')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}

function Info({ label, value }) {
  return (
    <div>
      <div className="text-slate-400 text-xs">{label}</div>
      <div className="font-medium">{value}</div>
    </div>
  )
}
