import { NavLink } from 'react-router-dom';
import { clsx } from 'clsx';
import {
  LayoutDashboard,
  Database,
  BrainCircuit,
  BarChart3,
  Lightbulb,
  Target,
  FlaskConical,
  ShieldCheck,
  Microscope,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  Layers,
  LineChart,
  FileText,
  TrendingUp,
} from 'lucide-react';
import { useAppStore } from '@/store/appStore';

type NavItem = {
  to: string;
  label: string;
  icon: React.ElementType;
  exact?: boolean;
};

const SOC_ITEMS: NavItem[] = [
  { to: '/',             label: 'Overview',      icon: LayoutDashboard, exact: true },
  { to: '/detection',    label: 'Detection',     icon: Target },
  { to: '/intelligence', label: 'Intelligence',  icon: Sparkles },
  { to: '/batch',        label: 'Batch Scan',    icon: Layers },
  { to: '/analytics',    label: 'Analytics',     icon: LineChart },
  { to: '/evaluation',   label: 'Models',        icon: BarChart3 },
  { to: '/experiments',  label: 'Experiments',   icon: FlaskConical },
  { to: '/reports',      label: 'Reports',       icon: FileText },
];

const PIPELINE_ITEMS: NavItem[] = [
  { to: '/dataset',        label: 'Datasets',     icon: Database },
  { to: '/training',       label: 'Train Model',  icon: BrainCircuit },
  { to: '/explainability', label: 'XAI Explorer', icon: Lightbulb },
  { to: '/lab',            label: 'Intel Lab',    icon: Microscope },
  { to: '/validation',     label: 'Validation',   icon: ShieldCheck },
];

export function Sidebar() {
  const { sidebarCollapsed, toggleSidebar } = useAppStore();

  const renderGroup = (title: string, items: NavItem[]) => (
    <div className="space-y-1">
      {!sidebarCollapsed && (
        <p className="px-3 pt-2 pb-1 text-[10px] font-semibold text-[#648896] uppercase tracking-[0.14em]">
          {title}
        </p>
      )}
      {items.map(({ to, label, icon: Icon, exact }) => (
        <NavLink
          key={to}
          to={to}
          end={exact}
          className={({ isActive }) =>
            clsx(
              'flex items-center gap-3 px-3 py-2.5 rounded-xl text-[13px] transition-all duration-200',
              isActive
                ? 'bg-gradient-to-r from-[#2ba9bb] to-[#1a7384] text-white font-semibold shadow-lg shadow-cyan-900/40 border border-cyan-300/25'
                : 'text-[#9ab7c3] hover:text-white hover:bg-[#113342]/60',
            )
          }
          title={sidebarCollapsed ? label : undefined}
        >
          <Icon size={17} className="shrink-0" />
          {!sidebarCollapsed && <span className="truncate flex-1">{label}</span>}
        </NavLink>
      ))}
    </div>
  );

  return (
    <aside
      className={clsx(
        'relative z-20 flex flex-col aegis-glass-sidebar rounded-2xl my-3 ml-3 transition-all duration-300 ease-in-out overflow-hidden shrink-0',
        sidebarCollapsed ? 'w-[68px]' : 'w-[210px]',
      )}
    >
      {/* Top Brand Mark matching reference icon */}
      <div className="flex items-center h-16 px-3.5 border-b border-teal-400/15 shrink-0">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#2ec4d6]/25 to-[#124d5c]/40 border border-cyan-400/35 flex items-center justify-center shrink-0 shadow-inner">
            <TrendingUp size={18} className="text-[#4ee1f2]" />
          </div>
          {!sidebarCollapsed && (
            <div className="leading-tight">
              <span className="font-serif font-semibold text-white text-base tracking-wide block">
                SENTINELX
              </span>
              <span className="text-[10px] text-[#7ca4b3] uppercase tracking-widest block">
                Security SOC
              </span>
            </div>
          )}
        </div>
        <button
          onClick={toggleSidebar}
          className="ml-auto text-[#7ca4b3] hover:text-white transition-colors p-1 rounded-lg hover:bg-white/5"
          title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {sidebarCollapsed ? <ChevronRight size={15} /> : <ChevronLeft size={15} />}
        </button>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 py-3 px-2.5 overflow-y-auto space-y-3">
        {renderGroup('Command', SOC_ITEMS)}
        <div className="border-t border-teal-400/10 pt-1">
          {renderGroup('Pipeline', PIPELINE_ITEMS)}
        </div>
      </nav>

      {/* Footer Version */}
      {!sidebarCollapsed && (
        <div className="px-4 py-3 text-[11px] text-[#6d92a0] border-t border-teal-400/15 flex items-center justify-between">
          <span>SENTINELX Platform</span>
          <span className="font-mono text-[#8eb9c8]">v{import.meta.env.VITE_APP_VERSION ?? '2.0.0'}</span>
        </div>
      )}
    </aside>
  );
}
