import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../api/client'

export default function Materials() {
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [q, setQ] = useState('')
  const [loading, setLoading] = useState(false)

  const load = async (query) => {
    setLoading(true)
    try {
      const res = await api.get('/materials', { params: { q: query, limit: 50 } })
      setItems(res.data.items)
      setTotal(res.data.total)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load('')
  }, [])

  const handleSearch = (e) => {
    e.preventDefault()
    load(q)
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">مواد ({total})</h1>

      <form onSubmit={handleSearch} className="flex gap-2">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="جستجو بر اساس کد یا نام..."
          className="flex-1 border rounded-lg px-3 py-2 text-sm"
        />
        <button className="bg-slate-800 text-white px-4 py-2 rounded-lg text-sm">جستجو</button>
      </form>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50">
            <tr className="text-slate-500">
              <th className="text-right py-2 px-3">کد</th>
              <th className="text-right py-2 px-3">نام</th>
              <th className="text-right py-2 px-3">واحد</th>
              <th className="text-right py-2 px-3">لیدتایم</th>
              <th className="text-right py-2 px-3">ABC/XYZ</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={5} className="text-center py-6 text-slate-400">در حال بارگذاری...</td>
              </tr>
            ) : (
              items.map((m) => (
                <tr key={m.id} className="border-t hover:bg-slate-50">
                  <td className="py-2 px-3">
                    <Link to={`/materials/${m.id}`} className="text-blue-600 hover:underline">
                      {m.code}
                    </Link>
                  </td>
                  <td className="py-2 px-3">{m.name}</td>
                  <td className="py-2 px-3">{m.unit}</td>
                  <td className="py-2 px-3">{m.lead_time_days} روز</td>
                  <td className="py-2 px-3">
                    {m.abc_class && m.xyz_class ? (
                      <span className="px-2 py-0.5 rounded bg-slate-100 text-xs">
                        {m.abc_class}{m.xyz_class}
                      </span>
                    ) : (
                      '-'
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
