import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import ProtectedRoute from './components/ProtectedRoute'
import Layout from './components/Layout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Materials from './pages/Materials'
import MaterialDetail from './pages/MaterialDetail'
import Exceptions from './pages/Exceptions'
import Classification from './pages/Classification'
import PurchaseReleases from './pages/PurchaseReleases'
import Reschedule from './pages/Reschedule'
import ProductionCapability from './pages/ProductionCapability'
import DailyAction from './pages/DailyAction'
import InventoryStatus from './pages/InventoryStatus'
import CriticalCoverage from './pages/CriticalCoverage'
import Settings from './pages/Settings'
import DailyProductionPlan from './pages/DailyProductionPlan'
import ConsumptionDeviation from './pages/ConsumptionDeviation'
import ExecutiveDashboard from './pages/ExecutiveDashboard'
import WorkOrders from './pages/WorkOrders'
import Procurement from './pages/Procurement'
import CycleCount from './pages/CycleCount'
import Notifications from './pages/Notifications'
import ScheduleBoard from './pages/ScheduleBoard'
import WarehouseBalance from './pages/WarehouseBalance'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <Layout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Dashboard />} />
            <Route path="materials" element={<Materials />} />
            <Route path="materials/:id" element={<MaterialDetail />} />
            <Route path="exceptions" element={<Exceptions />} />
            <Route path="classification" element={<Classification />} />
            <Route path="purchase-releases" element={<PurchaseReleases />} />
            <Route path="reschedule" element={<Reschedule />} />
            <Route path="production-capability" element={<ProductionCapability />} />
            <Route path="daily-action" element={<DailyAction />} />
            <Route path="inventory-status" element={<InventoryStatus />} />
            <Route path="critical-coverage" element={<CriticalCoverage />} />
            <Route path="settings" element={<Settings />} />
            <Route path="daily-production" element={<DailyProductionPlan />} />
            <Route path="consumption-deviation" element={<ConsumptionDeviation />} />
            <Route path="executive-dashboard" element={<ExecutiveDashboard />} />
            <Route path="work-orders" element={<WorkOrders />} />
            <Route path="procurement" element={<Procurement />} />
            <Route path="cycle-count" element={<CycleCount />} />
            <Route path="notifications" element={<Notifications />} />
            <Route path="schedule-board" element={<ScheduleBoard />} />
            <Route path="warehouse-balance" element={<WarehouseBalance />} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
