import React from 'react';
import { ShieldCheck, AlertTriangle, AlertOctagon } from 'lucide-react';

export default function HealthGauge({ score = 100, cpuPercent = 0, ramPercent = 0, diskPercent = 0 }) {
  // Compute individual subsystem health scores
  const cpuHealth = Math.max(0, Math.round(100 - cpuPercent));
  const ramHealth = Math.max(0, Math.round(100 - ramPercent));
  const diskHealth = Math.max(0, Math.round(100 - diskPercent));

  // Determine status color theme
  let statusColor = "text-emerald-400";
  let strokeColor = "#10B981";
  let statusBadge = "Optimal Health";
  let StatusIcon = ShieldCheck;

  if (score < 60) {
    statusColor = "text-rose-400";
    strokeColor = "#F43F5E";
    statusBadge = "Critical Degradation";
    StatusIcon = AlertOctagon;
  } else if (score < 80) {
    statusColor = "text-amber-400";
    strokeColor = "#F59E0B";
    statusBadge = "Moderate Pressure";
    StatusIcon = AlertTriangle;
  }

  // SVG Circular progress math
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (score / 100) * circumference;

  return (
    <div className="bg-[#111827] border border-slate-800 rounded-2xl p-6 shadow-xl flex flex-col justify-between">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-sm font-semibold tracking-wider text-slate-400 uppercase">OS Health Index</h3>
          <p className="text-xs text-slate-500">Deterministic System Stability</p>
        </div>
        <div className={`flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-slate-900 border border-slate-800 ${statusColor}`}>
          <StatusIcon className="w-3.5 h-3.5" />
          <span>{statusBadge}</span>
        </div>
      </div>

      <div className="flex items-center justify-around my-2">
        {/* Circular Gauge */}
        <div className="relative flex items-center justify-center">
          <svg className="w-36 h-36 transform -rotate-90">
            <circle
              cx="72"
              cy="72"
              r={radius}
              stroke="#1F2937"
              strokeWidth="10"
              fill="transparent"
            />
            <circle
              cx="72"
              cy="72"
              r={radius}
              stroke={strokeColor}
              strokeWidth="10"
              strokeDasharray={circumference}
              strokeDashoffset={strokeDashoffset}
              strokeLinecap="round"
              fill="transparent"
              className="transition-all duration-1000 ease-out"
            />
          </svg>
          <div className="absolute flex flex-col items-center">
            <span className={`text-4xl font-extrabold tracking-tight ${statusColor}`}>{score}</span>
            <span className="text-[10px] uppercase font-bold text-slate-500 tracking-widest">/ 100</span>
          </div>
        </div>

        {/* Subsystem Health Progress Bars */}
        <div className="flex flex-col gap-2.5 w-48 text-xs">
          <div>
            <div className="flex justify-between text-slate-400 mb-1">
              <span>CPU Health</span>
              <span className="font-mono text-slate-200">{cpuHealth}%</span>
            </div>
            <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
              <div className="bg-cyan-400 h-1.5 rounded-full transition-all duration-500" style={{ width: `${cpuHealth}%` }} />
            </div>
          </div>

          <div>
            <div className="flex justify-between text-slate-400 mb-1">
              <span>Memory Health</span>
              <span className="font-mono text-slate-200">{ramHealth}%</span>
            </div>
            <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
              <div className="bg-purple-400 h-1.5 rounded-full transition-all duration-500" style={{ width: `${ramHealth}%` }} />
            </div>
          </div>

          <div>
            <div className="flex justify-between text-slate-400 mb-1">
              <span>Disk Health</span>
              <span className="font-mono text-slate-200">{diskHealth}%</span>
            </div>
            <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
              <div className="bg-emerald-400 h-1.5 rounded-full transition-all duration-500" style={{ width: `${diskHealth}%` }} />
            </div>
          </div>
        </div>
      </div>

      <div className="pt-3 border-t border-slate-800/80 text-[11px] text-slate-500 flex justify-between">
        <span>Evaluated from multi-dimensional hardware counters</span>
        <span className="font-mono text-slate-400">Target: &gt; 80/100</span>
      </div>
    </div>
  );
}

