/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    "./app.py",
    "./routes/**/*.py",
    "./templates/**/*.html",
    "./static/js/**/*.js"
  ],
  safelist: [
    'text-slate-700',
    'text-slate-300',
    'text-slate-900',
    'text-slate-100',
    'bg-slate-50',
    'bg-slate-800',
    'bg-slate-900',
    'bg-white',
    'border-slate-200',
    'border-slate-700',
    'hover:text-slate-900',
    'hover:text-slate-100',
    'dark:text-slate-300',
    'dark:text-slate-100',
    'dark:bg-slate-800',
    'dark:bg-slate-900',
    'dark:border-slate-700',
    'dark:hover:text-slate-100'
  ],
  theme: {
    extend: {},
  },
  plugins: [],
}