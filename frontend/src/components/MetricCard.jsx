import React from 'react';

export default function MetricCard({ title, value, unit, subtitle, icon: Icon, color, percent, footerMetrics = [] }) {
  const colorMap = {
    cyan: { text: "text-cyan-400", bg: "bg-cyan-500/10", border: "border-cyan-500/20", bar: "bg-cyan-400" },
    purple: { text: "text-purple-400", bg: "bg-purple-500/10", border: "border-purple-500/20", bar: "bg-purple-400" },
    emerald: { text: "text-emerald-400", bg: "bg-emerald-500/10", border: "border-emerald-500/20", bar: "bg-emerald-400" },
    amber: { text: "text-amber-400", bg: "bg-amber-500/10", border: "border-amber-500/20", bar: "bg-amber-400" },
  };

  const c = colorMap[color] || colorMap.cyan;

  return (
    <div className="bg-[#111827] border border-slate-800 rounded-2xl p-5 shadow-xl hover:border-slate-700 transition duration-200">
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs font-semibold tracking-wider text-slate-400 uppercase">{title}</span>
        <div className={`p-2 rounded-xl ${c.bg} border ${c.border}`}>
          <Icon className={`w-4 h-4 ${c.text}`} />
        </div>
      </div>

      <div className="flex items-baseline gap-2 mb-2">
        <span className="text-3xl font-extrabold text-white font-mono tracking-tight">{value}</span>
        {unit && <span className="text-sm font-semibold text-slate-400">{unit}</span>}
      </div>

      {subtitle && <p className="text-xs text-slate-400 mb-3">{subtitle}</p>}

      {percent !== undefined && (
        <div className="w-full bg-slate-800 rounded-full h-2 mb-4 overflow-hidden">
          <div
            className={`h-2 rounded-full transition-all duration-700 ${c.bar}`}
            style={{ width: `${Math.min(Math.max(percent, 0), 100)}%` }}
          />
        </div>
      )}

      {footerMetrics.length > 0 && (
        <div className="pt-3 border-t border-slate-800/80 grid grid-cols-2 gap-2 text-xs">
          {footerMetrics.map((item, idx) => (
            <div key={idx} className="flex flex-col">
              <span className="text-[10px] text-slate-500 uppercase">{item.label}</span>
              <span className="font-mono text-slate-300 font-semibold">{item.val}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

