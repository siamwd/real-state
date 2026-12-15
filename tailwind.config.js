/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./templates/**/*.html', './static/js/**/*.js', './**/views.py', './**/forms.py', './portal/crud.py', './**/models.py', './core/templatetags/*.py'],
  theme: {
    extend: {
      colors: {
        ink: { DEFAULT: '#0f1a16', 2: '#1b2a24', 3: '#2b3d35' },
        forest: { DEFAULT: '#1d3b32', light: '#2f5a4c' },
        cream: { DEFAULT: '#f7f3ec', 2: '#efe8db' },
        sand: '#e3d8c4',
        brass: { DEFAULT: '#a8743a', light: '#c99a5b', pale: '#f1e2cb' },
      },
      fontFamily: {
        display: ['Fraunces', 'Georgia', 'Cambria', 'serif'],
        sans: ['Inter', '"Hind Siliguri"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        soft: '0 1px 2px rgba(15,26,22,.04), 0 8px 24px -8px rgba(15,26,22,.12)',
        lift: '0 2px 4px rgba(15,26,22,.04), 0 24px 48px -16px rgba(15,26,22,.28)',
      },
      keyframes: {
        kenburns: { '0%': { transform: 'scale(1.02)' }, '100%': { transform: 'scale(1.12)' } },
        marquee: { '0%': { transform: 'translateX(0)' }, '100%': { transform: 'translateX(-50%)' } },
        rise: { '0%': { opacity: 0, transform: 'translateY(24px)' }, '100%': { opacity: 1, transform: 'none' } },
      },
      animation: { kenburns: 'kenburns 14s ease-out forwards', marquee: 'marquee 40s linear infinite', rise: 'rise .9s cubic-bezier(.2,.7,.2,1) both' },
    },
  },
  plugins: [],
};
