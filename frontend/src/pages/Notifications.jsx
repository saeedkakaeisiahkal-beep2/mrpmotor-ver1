import { useEffect, useState } from 'react'
import api from '../api/client'

const SEVERITY_STYLE = {
  critical: 'bg-red-100 text-red-700',
  warning: 'bg-yellow-100 text-yellow-700',
  info: 'bg-blue-100 text-blue-700',
}

export default function Notifications() {
  const [items, setItems] = useState([])

  const load = () => {
    api.get('/notifications').then((res) => setItems(res.data))
  }

  useEffect(() => {
    load()
  }, [])

  const markRead = async (id) => {
    await api.post(`/notifications/${id}/mark-read`)
    load()
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">اعلان‌ها ({items.filter((i) => !i.is_read).length} خوانده‌نشده)</h1>

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {items.length === 0 ? (
          <p className="p-5 text-slate-400">اعلانی ثبت نشده.</p>
        ) : (
          <table className="w-full text-sm">
            <tbody>
              {items.map((n) => (
                <tr key={n.id} className={`border-t ${n.is_read ? 'opacity-50' : ''}`}>
                  <td className="py-2 px-3">
                    <span className={`px-2 py-0.5 rounded text-xs ${SEVERITY_STYLE[n.severity]}`}>{n.category}</span>
                  </td>
                  <td className="py-2 px-3">{n.message}</td>
                  <td className="py-2 px-3">
                    {!n.is_read && (
                      <button onClick={() => markRead(n.id)} className="text-xs text-blue-600">
                        خوانده شد
                      </button>
                    )}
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
