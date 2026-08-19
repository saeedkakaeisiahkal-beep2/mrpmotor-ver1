import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

const navItems = [
  { to: '/', label: 'داشبورد', end: true },
  { to: '/executive-dashboard', label: '📊 داشبورد اجرایی (KPI)' },
  { to: '/daily-action', label: 'اکشن روزانه' },
  { to: '/inventory-status', label: 'سلامت موجودی' },
  { to: '/materials', label: 'مواد' },
  { to: '/production-capability', label: 'قابلیت تولید' },
  { to: '/critical-coverage', label: 'پوشش بحرانی روزانه' },
  { to: '/daily-production', label: 'برنامه تولید روزانه' },
  { to: '/work-orders', label: 'دستورات تولید (WO)' },
  { to: '/schedule-board', label: 'تخته زمان‌بندی تولید' },
  { to: '/warehouse-balance', label: 'توازن انبارها' },
  { to: '/notifications', label: '🔔 اعلان‌ها' },
  { to: '/exceptions', label: 'استثناها' },
  { to: '/classification', label: 'طبقه‌بندی ABC/XYZ' },
  { to: '/purchase-releases', label: 'رهاسازی سفارش خرید' },
  { to: '/procurement', label: 'خرید (PR→PO)' },
  { to: '/cycle-count', label: 'شمارش دوره‌ای' },
  { to: '/reschedule', label: 'Reschedule' },
  { to: '/consumption-deviation', label: 'انحراف مصرف' },
  { to: '/settings', label: '⚙ تنظیمات و Import' },
]

export default function Layout() {
  const { user, logout } = useAuth()

  return (
    <div className="min-h-screen flex font-vazir bg-slate-50" dir="rtl">
      <aside className="w-64 bg-slate-900 text-slate-100 flex flex-col">
        <div className="p-5 border-b border-slate-700">
          <div className="font-bold text-lg">موتور MRP</div>
          <div className="text-xs text-slate-400 mt-1">{user?.organization_name}</div>
        </div>
        <nav className="flex-1 p-3 space-y-1">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `block px-3 py-2 rounded-lg text-sm ${
                  isActive ? 'bg-slate-700 text-white' : 'text-slate-300 hover:bg-slate-800'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="p-3 border-t border-slate-700">
          <div className="text-xs text-slate-400 mb-2">{user?.email}</div>
          <button
            onClick={logout}
            className="w-full text-sm bg-slate-800 hover:bg-slate-700 rounded-lg py-2"
          >
            خروج
          </button>
        </div>
      </aside>
      <main className="flex-1 p-6 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}
