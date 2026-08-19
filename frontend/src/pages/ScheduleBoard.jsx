import { useEffect, useState, useRef } from 'react'
import api from '../api/client'

export default function ScheduleBoard() {
  const [workCenters, setWorkCenters] = useState([])
  const [selected, setSelected] = useState('')
  const [board, setBoard] = useState([])
  const dragIndex = useRef(null)
  const [dragOverIndex, setDragOverIndex] = useState(null)

  useEffect(() => {
    api.get('/work-centers').then((res) => setWorkCenters(res.data))
  }, [])

  const load = () => {
    if (!selected) return
    api.get(`/production-schedule-board/${selected}`).then((res) => setBoard(res.data))
  }

  useEffect(() => {
    load()
  }, [selected])

  const persistOrder = async (newBoard) => {
    // به هر ردیف یک sequence_position صحیح (بر اساس موقعیت جدید) می‌دهیم و به بک‌اند می‌فرستیم
    await Promise.all(
      newBoard.map((item, idx) =>
        api.post(`/work-orders/${item.work_order_id}/resequence`, null, { params: { new_position: idx + 1 } })
      )
    )
    load()
  }

  const handleDragStart = (idx) => {
    dragIndex.current = idx
  }

  const handleDragOver = (e, idx) => {
    e.preventDefault()
    setDragOverIndex(idx)
  }

  const handleDrop = (idx) => {
    const from = dragIndex.current
    if (from === null || from === idx) {
      setDragOverIndex(null)
      return
    }
    const newBoard = [...board]
    const [moved] = newBoard.splice(from, 1)
    newBoard.splice(idx, 0, moved)
    setBoard(newBoard)
    dragIndex.current = null
    setDragOverIndex(null)
    persistOrder(newBoard)
  }

  const maxQty = Math.max(1, ...board.map((b) => b.quantity))

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold">تخته زمان‌بندی تولید (Production Schedule Board)</h1>
        <p className="text-sm text-slate-500 mt-1">
          کارت هر Work Order را بگیرید و بکشید تا ترتیب روی خط تولید تغییر کند
        </p>
      </div>

      <select
        value={selected}
        onChange={(e) => setSelected(e.target.value)}
        className="border rounded-lg px-3 py-2 text-sm w-full max-w-md"
      >
        <option value="">انتخاب خط تولید</option>
        {workCenters.map((w) => (
          <option key={w.id} value={w.id}>
            {w.code} - {w.name}
          </option>
        ))}
      </select>

      {board.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm border p-5 space-y-2">
          {board.map((b, idx) => (
            <div
              key={b.work_order_id}
              draggable
              onDragStart={() => handleDragStart(idx)}
              onDragOver={(e) => handleDragOver(e, idx)}
              onDrop={() => handleDrop(idx)}
              onDragEnd={() => setDragOverIndex(null)}
              className={`flex items-center gap-3 p-2 rounded-lg cursor-move transition-colors ${
                dragOverIndex === idx ? 'bg-blue-50 ring-2 ring-blue-300' : ''
              }`}
            >
              <div className="text-slate-300 select-none text-lg">⠿</div>
              <div className="w-24 text-xs text-slate-500">{b.status}</div>
              {b.changeover_before_minutes > 0 && (
                <div className="text-xs text-amber-600 bg-amber-50 px-2 py-1 rounded whitespace-nowrap">
                  تعویض: {b.changeover_before_minutes} دقیقه
                </div>
              )}
              <div className="flex-1 bg-slate-100 rounded h-8 relative overflow-hidden">
                <div
                  className="bg-slate-700 h-full rounded flex items-center px-2 text-white text-xs pointer-events-none"
                  style={{ width: `${(b.quantity / maxQty) * 100}%` }}
                >
                  {b.quantity?.toLocaleString('fa-IR')}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
