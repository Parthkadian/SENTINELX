import { useEffect } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import { Navbar } from './Navbar';
import { useActivityLogger } from '@/hooks/useActivityLogger';

export function Layout() {
  const location = useLocation();
  const logger = useActivityLogger();

  useEffect(() => {
    logger.pageNavigated(location.pathname);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.pathname]);

  return (
    <div className="relative flex h-screen overflow-hidden aegis-shell-bg text-[#e6f1f5]">
      {/* Atmospheric Top Maritime Night Backdrop (blends smoothly into #041016) */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-[360px] z-0 overflow-hidden"
      >
        <img
          src="/aegis-backdrop.jpg"
          alt=""
          className="w-full h-full object-cover object-top opacity-45"
        />
        <div
          className="absolute inset-0"
          style={{
            background:
              'linear-gradient(180deg, rgba(4,16,22,0.18) 0%, rgba(4,16,22,0.62) 55%, #041016 100%)',
          }}
        />
      </div>

      {/* Subtle Stylized Bottom Wave Accents */}
      <svg
        aria-hidden="true"
        viewBox="0 0 1440 160"
        preserveAspectRatio="none"
        className="pointer-events-none absolute bottom-0 inset-x-0 h-28 w-full z-0 opacity-30"
      >
        <path
          d="M0,120 C240,60 460,150 740,105 C1010,62 1220,130 1440,85 L1440,160 L0,160 Z"
          fill="url(#aegisBottomWave1)"
        />
        <path
          d="M0,140 C320,95 620,160 920,120 C1180,85 1330,135 1440,115 L1440,160 L0,160 Z"
          fill="url(#aegisBottomWave2)"
        />
        <defs>
          <linearGradient id="aegisBottomWave1" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#167d8c" stopOpacity="0.45" />
            <stop offset="50%" stopColor="#0a3342" stopOpacity="0.25" />
            <stop offset="100%" stopColor="#2ec4d6" stopOpacity="0.40" />
          </linearGradient>
          <linearGradient id="aegisBottomWave2" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#2ec4d6" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#d4b28c" stopOpacity="0.25" />
          </linearGradient>
        </defs>
      </svg>

      {/* Floating Glass Sidebar */}
      <Sidebar />

      {/* Main Content Area */}
      <div className="relative z-10 flex flex-col flex-1 min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto px-6 pb-8 pt-2">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
