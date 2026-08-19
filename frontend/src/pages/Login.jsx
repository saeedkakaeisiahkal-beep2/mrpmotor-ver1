import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export default function Login() {
  const { login, registerOrganization } = useAuth()
  const navigate = useNavigate()
  const [mode, setMode] = useState('login') // login | register
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const [orgName, setOrgName] = useState('')
  const [orgSlug, setOrgSlug] = useState('')
  const [adminName, setAdminName] = useState('')

  const handleLogin = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(email, password)
      navigate('/')
    } catch (err) {
      setError(err.response?.data?.detail || 'خطا در ورود')
    } finally {
      setLoading(false)
    }
  }

  const handleRegister = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await registerOrganization({
        organization_name: orgName,
        organization_slug: orgSlug,
        admin_email: email,
        admin_password: password,
        admin_full_name: adminName,
      })
      navigate('/')
    } catch (err) {
      setError(err.response?.data?.detail || 'خطا در ثبت‌نام سازمان')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 font-vazir">
      <div className="bg-white rounded-2xl shadow-lg p-8 w-full max-w-md">
        <h1 className="text-2xl font-bold text-center mb-2">موتور MRP</h1>
        <p className="text-center text-slate-500 mb-6">برنامه‌ریزی نیازمندی مواد چند-سازمانی</p>

        <div className="flex mb-6 rounded-lg overflow-hidden border">
          <button
            className={`flex-1 py-2 ${mode === 'login' ? 'bg-slate-800 text-white' : 'bg-white text-slate-700'}`}
            onClick={() => setMode('login')}
          >
            ورود
          </button>
          <button
            className={`flex-1 py-2 ${mode === 'register' ? 'bg-slate-800 text-white' : 'bg-white text-slate-700'}`}
            onClick={() => setMode('register')}
          >
            ثبت‌نام سازمان جدید
          </button>
        </div>

        {error && (
          <div className="bg-red-50 text-red-700 text-sm rounded-lg p-3 mb-4">{error}</div>
        )}

        {mode === 'login' ? (
          <form onSubmit={handleLogin} className="space-y-4">
            <Input label="ایمیل" type="email" value={email} onChange={setEmail} required />
            <Input label="رمز عبور" type="password" value={password} onChange={setPassword} required />
            <SubmitButton loading={loading} text="ورود" />
          </form>
        ) : (
          <form onSubmit={handleRegister} className="space-y-4">
            <Input label="نام سازمان" value={orgName} onChange={setOrgName} required />
            <Input
              label="شناسه سازمان (لاتین، یکتا)"
              value={orgSlug}
              onChange={(v) => setOrgSlug(v.toLowerCase().replace(/[^a-z0-9-]/g, ''))}
              required
              dir="ltr"
            />
            <Input label="نام مدیر" value={adminName} onChange={setAdminName} />
            <Input label="ایمیل مدیر" type="email" value={email} onChange={setEmail} required />
            <Input label="رمز عبور" type="password" value={password} onChange={setPassword} required />
            <SubmitButton loading={loading} text="ساخت سازمان و ورود" />
          </form>
        )}
      </div>
    </div>
  )
}

function Input({ label, type = 'text', value, onChange, required, dir }) {
  return (
    <label className="block">
      <span className="block text-sm text-slate-600 mb-1">{label}</span>
      <input
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        required={required}
        dir={dir}
        className="w-full border rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-slate-400"
      />
    </label>
  )
}

function SubmitButton({ loading, text }) {
  return (
    <button
      type="submit"
      disabled={loading}
      className="w-full bg-slate-800 text-white rounded-lg py-2 font-medium hover:bg-slate-700 disabled:opacity-60"
    >
      {loading ? '...' : text}
    </button>
  )
}
