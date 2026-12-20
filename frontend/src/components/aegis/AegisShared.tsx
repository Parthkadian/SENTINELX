import type { RiskLevel } from '@/api/aegis';
import { clsx } from 'clsx';

export function RiskBadge({ risk }: { risk: RiskLevel | string }) {
  const level = String(risk).toUpperCase();
  const styles: Record<string, string> = {
    CRITICAL: 'bg-red-500/15 text-red-400 border-red-500/40',
    HIGH: 'bg-orange-500/15 text-orange-400 border-orange-500/40',
    MEDIUM: 'bg-amber-500/15 text-amber-400 border-amber-500/40',
    LOW: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/40',
  };
  return (
    <span
      className={clsx(
        'inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border tracking-wide',
        styles[level] ?? 'bg-sky-500/15 text-sky-400 border-sky-500/40',
      )}
    >
      {level}
    </span>
  );
}

const UNSW_DEFAULTS: Record<string, string | number> = {
  dur: 0.12,
  proto: 'tcp',
  service: 'http',
  state: 'FIN',
  spkts: 10,
  dpkts: 8,
  sbytes: 1240,
  dbytes: 2480,
  rate: 145.5,
  sttl: 62,
  dttl: 252,
  sload: 74500.0,
  dload: 148000.0,
  sloss: 2,
  dloss: 1,
  sinpkt: 12.4,
  dinpkt: 14.1,
  sjit: 18.2,
  djit: 21.5,
  swin: 255,
  dwin: 255,
  stcpb: 1048576,
  dtcpb: 2097152,
  tcprtt: 0.045,
  synack: 0.022,
  ackdat: 0.023,
  smean: 124,
  dmean: 310,
  trans_depth: 1,
  response_body_len: 450,
  ct_srv_src: 3,
  ct_state_ttl: 1,
  ct_dst_ltm: 2,
  ct_src_dport_ltm: 1,
  ct_dst_sport_ltm: 1,
  ct_dst_src_ltm: 2,
  is_ftp_login: 0,
  ct_ftp_cmd: 0,
  ct_flw_http_mthd: 1,
  ct_src_ltm: 3,
  ct_srv_dst: 3,
  is_sm_ips_ports: 0,
};

export function buildSampleFlow(featureNames: string[]): Record<string, string | number> {
  const out: Record<string, string | number> = {};
  const cols = featureNames.length > 0 ? featureNames : ['dur', 'proto', 'service', 'state', 'spkts', 'dpkts', 'sbytes', 'dbytes', 'rate', 'sttl'];
  for (const col of cols) {
    out[col] = col in UNSW_DEFAULTS ? UNSW_DEFAULTS[col] : 0.25;
  }
  return out;
}
