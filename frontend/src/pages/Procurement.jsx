import { useEffect, useState } from 'react'
import api from '../api/client'

export default function Procurement() {
  const [releases, setReleases] = useState([])
  const [purchaseOrders, setPurchaseOrders] = useState([])

  const load = () => {
    api.get('/purchase-releases', { params: { status_filter: 'pending' } }).then((res) => setReleases(res.data))
    api.get('/purchase-orders').then((res) => setPurchaseOrders(res.data))
  }

  useEffect(() => {
    load()
  }, [])

  const createPR = async (releaseId) => {
    const pr = await api.post(`/purchase-requisitions/from-release/${releaseId}`)
    await api.post(`/purchase-requisitions/${pr.data.id}/approve`)
    const supplier = prompt('نام تأمین‌کننده؟') || 'نامشخص'
    const date = prompt('تاریخ تحویل موردانتظار (YYYY-MM-DD)؟')
    if (date) {
      await api.post(`/purchase-requisitions/${pr.data.id}/convert-to-po`, null, {
        params: { supplier_name: supplier, expected_receipt_date: date },
      })
    }
    load()
  }

  const receivePO = async (poId) => {
    const qty = parseFloat(prompt('مقدار دریافت‌شده؟') || '0')
    if (qty > 0) {
      await api.post(`/purchase-orders/${poId}/receive`, null, { params: { received_quantity: qty } })
      load()
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold">خرید (PR → PO → دریافت)</h1>

      <div className="bg-white rounded-xl shadow-sm border p-5">
        <h2 className="font-semibold mb-3">رهاسازی‌های در انتظار تبدیل به PR</h2>
        {releases.length === 0 ? (
          <p className="text-sm text-slate-400">موردی نیست.</p>
        ) : (
          <table className="w-full text-sm">
            <tbody>
              {releases.slice(0, 20).map((r) => (
                <tr key={r.id} className="border-t">
                  <td className="py-2">{r.due_date}</td>
                  <td className="py-2">{r.recommended_quantity?.toLocaleString('fa-IR')}</td>
                  <td className="py-2">
                    <button onClick={() => createPR(r.id)} className="text-xs bg-slate-800 text-white px-3 py-1 rounded">
                      تبدیل به PR و PO
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-5">
        <h2 className="font-semibold mb-3">سفارشات خرید باز</h2>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-slate-400 border-b">
              <th className="text-right py-2">تأمین‌کننده</th>
              <th className="text-right py-2">مقدار</th>
              <th className="text-right py-2">تحویل موردانتظار</th>
              <th className="text-right py-2">وضعیت</th>
              <th className="text-right py-2">OTIF</th>
              <th className="text-right py-2"></th>
            </tr>
          </thead>
          <tbody>
            {purchaseOrders.map((p) => (
              <tr key={p.id} className="border-b">
                <td className="py-2">{p.supplier_name}</td>
                <td className="py-2">{p.quantity?.toLocaleString('fa-IR')}</td>
                <td className="py-2">{p.expected_receipt_date}</td>
                <td className="py-2">{p.status}</td>
                <td className="py-2">{p.otif_flag === null ? '-' : p.otif_flag ? '✅' : '❌'}</td>
                <td className="py-2">
                  {p.status === 'open' && (
                    <button onClick={() => receivePO(p.id)} className="text-xs bg-slate-800 text-white px-3 py-1 rounded">
                      ثبت دریافت
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
