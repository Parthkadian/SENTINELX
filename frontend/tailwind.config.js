/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        soc: {
          bg: '#041016',
          panel: '#081b24',
          card: '#0b222d',
          border: '#194354',
          accent: '#2ec4d6',
          accentDark: '#167d8c',
          sand: '#d4b28c',
          amber: '#d48c54',
          success: '#34d399',
          danger: '#f87171',
          warning: '#e6a868',
          text: '#e6f1f5',
          muted: '#84a5b2',
        }
      },
      fontFamily: {
        serif: ['Playfair Display', 'Cormorant Garamond', 'Georgia', 'serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'monospace'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      animation: {
        'pulse-glow': 'pulse-glow 2.5s ease-in-out infinite',
        'slide-up': 'slide-up 0.3s ease-out',
      },
      keyframes: {
        'pulse-glow': {
          '0%, 100%': { boxShadow: '0 0 8px rgba(46, 196, 214, 0.22)' },
          '50%': { boxShadow: '0 0 22px rgba(46, 196, 214, 0.45)' },
        },
        'slide-up': {
          '0%': { transform: 'translateY(10px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        }
      }
    },
  },
  plugins: [],
}
