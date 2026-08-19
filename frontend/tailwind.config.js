/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        vazir: ['Vazirmatn', 'sans-serif'],
      },
      colors: {
        coverage: {
          ok: '#22c55e',
          shortage: '#ef4444',
          excess: '#f59e0b',
          empty: '#e5e7eb',
        },
      },
    },
  },
  plugins: [],
}
