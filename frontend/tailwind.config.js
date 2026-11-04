/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: {
          50: '#f6f7f9',
          100: '#eceef2',
          200: '#d5dae2',
          300: '#b0bac8',
          400: '#8494a9',
          500: '#66768d',
          600: '#515f74',
          700: '#424d5f',
          800: '#394250',
          900: '#333a45',
          950: '#22262d',
        },
        brand: {
          50: '#effaf7',
          100: '#d7f2ea',
          200: '#b0e5d7',
          300: '#7dd1bf',
          400: '#47b5a1',
          500: '#2c9a87',
          600: '#207b6d',
          700: '#1d6359',
          800: '#1b4f48',
          900: '#19423d',
          950: '#082623',
        },
        accent: {
          50: '#fff8ed',
          100: '#ffefd4',
          200: '#ffdba8',
          300: '#ffc171',
          400: '#ff9d38',
          500: '#fd8012',
          600: '#ee6408',
          700: '#c54c09',
          800: '#9c3c10',
          900: '#7e3310',
        },
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        display: ['"DM Sans"', 'Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(34, 38, 45, 0.06), 0 8px 24px -12px rgba(34, 38, 45, 0.12)',
        lift: '0 18px 50px -24px rgba(8, 38, 35, 0.35)',
      },
      keyframes: {
        'fade-in': {
          from: { opacity: '0', transform: 'translateY(4px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
        'slide-in': {
          from: { transform: 'translateX(100%)' },
          to: { transform: 'translateX(0)' },
        },
      },
      animation: {
        'fade-in': 'fade-in 180ms ease-out',
        'slide-in': 'slide-in 220ms ease-out',
      },
    },
  },
  plugins: [],
}
