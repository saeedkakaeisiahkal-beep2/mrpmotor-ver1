const STATUS_COLOR = {
  ok: 'bg-coverage-ok',
  shortage: 'bg-coverage-shortage',
  excess: 'bg-coverage-excess',
}

/**
 * ویجت «ضربان پوشش» - نوار رنگی ۳۶ ماهه که وضعیت پوشش موجودی هر ماده را
 * در طول افق برنامه‌ریزی نشان می‌دهد: سبز=کافی، قرمز=کمبود، زرد=مازاد.
 */
export default function CoveragePulse({ periods }) {
  if (!periods || periods.length === 0) {
    return <div className="text-sm text-slate-400">داده‌ای برای نمایش وجود ندارد — ابتدا موتور MRP را اجرا کنید</div>
  }

  return (
    <div>
      <div className="flex gap-[2px] h-10 rounded overflow-hidden border border-slate-200">
        {periods.map((p, idx) => (
          <div
            key={p.period_id || idx}
            title={`دوره ${idx + 1}: پیش‌بینی=${p.projected_on_hand} | خالص نیاز=${p.net_requirement}`}
            className={`flex-1 ${STATUS_COLOR[p.status] || 'bg-coverage-empty'} hover:opacity-75 transition-opacity`}
          />
        ))}
      </div>
      <div className="flex justify-between text-xs text-slate-400 mt-1">
        <span>ماه ۱</span>
        <span>ماه {periods.length}</span>
      </div>
      <div className="flex gap-4 mt-3 text-xs">
        <Legend color="bg-coverage-ok" label="پوشش کافی" />
        <Legend color="bg-coverage-shortage" label="کمبود" />
        <Legend color="bg-coverage-excess" label="مازاد" />
      </div>
    </div>
  )
}

function Legend({ color, label }) {
  return (
    <div className="flex items-center gap-1">
      <span className={`w-3 h-3 rounded ${color}`} />
      <span className="text-slate-600">{label}</span>
    </div>
  )
}
