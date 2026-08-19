import { useEffect, useState } from 'react'
import api from '../api/client'

export default function ExecutiveDashboard() {
  const [data, setData] = useState(null)

  useEffect(() => {
    api.get('/kpi/executive-summary').then((res) => setData(res.data))
  }, [])

  if (!data) return <p className="text-slate-400">در حال بارگذاری...</p>

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold">داشبورد اجرایی (Executive View)</h1>
        <p className="text-sm text-slate-500 mt-1">خلاصه KPI های کل سازمان - استاندارد FMCG</p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <KpiCard label="گردش موجودی" value={data.inventory_turnover?.inventory_turnover} />
        <KpiCard label="دقت پیش‌بینی" value={data.forecast_accuracy?.forecast_accuracy_percent} suffix="٪" />
        <KpiCard label="Schedule Adherence" value={data.schedule_adherence?.schedule_adherence_percent} suffix="٪" />
        <KpiCard label="Fill Rate" value={data.fill_rate?.fill_rate_percent} suffix="٪" />
        <KpiCard label="OTIF" value={data.otif?.otif_percent} suffix="٪" />
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-5">
        <h2 className="font-semibold mb-3">MRP Exception Aging</h2>
        <div className="flex gap-4 flex-wrap">
          {Object.entries(data.exception_aging || {}).map(([code, count]) => (
            <div key={code} className="bg-slate-50 rounded-lg px-4 py-2">
              <div className="text-xs text-slate-400">{code}</div>
              <div className="text-lg font-bold">{count}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-5">
        <h2 className="font-semibold mb-3">ماتریس ABC × XYZ</h2>
        <div className="grid grid-cols-3 sm:grid-cols-9 gap-2">
          {['A', 'B', 'C'].flatMap((a) =>
            ['X', 'Y', 'Z'].map((x) => (
              <div key={a + x} className="bg-slate-50 rounded-lg p-3 text-center">
                <div className="text-xs text-slate-400">{a}{x}</div>
                <div className="text-lg font-bold">{data.abc_xyz_matrix?.[a + x] || 0}</div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}

function KpiCard({ label, value, suffix = '' }) {
  return (
    <div className="bg-white border rounded-xl p-4">
      <div className="text-xs text-slate-400">{label}</div>
      <div className="text-2xl font-bold mt-1">
        {value != null ? `${value.toLocaleString('fa-IR')}${suffix}` : '—'}
      </div>
    </div>
  )
}
