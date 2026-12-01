import React from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';

export default function LiveChart({ title, data = [], dataKey, color = "#38BDF8", unit = "%", max = 100 }) {
  const gradientId = `grad_${dataKey}`;

  // Format time labels for XAxis
  const formattedData = data.map((d) => ({
    ...d,
    displayTime: d.timestamp ? d.timestamp.split('T')[1]?.slice(0, 8) : '',
  }));

  return (
    <div className="bg-[#111827] border border-slate-800 rounded-2xl p-5 shadow-xl">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h4 className="text-sm font-semibold text-slate-200">{title}</h4>
          <p className="text-xs text-slate-500">Live sliding time-series telemetry</p>
        </div>
        <div className="flex items-center gap-1.5 px-2.5 py-0.5 rounded text-[11px] font-mono font-medium bg-slate-800/80 text-cyan-400 border border-slate-700">
          <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-pulse" />
          <span>REAL-TIME</span>
        </div>
      </div>

      <div className="h-48 w-full">
        {formattedData.length === 0 ? (
          <div className="h-full flex items-center justify-center text-xs text-slate-500">
            Awaiting telemetry points from agent...
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={formattedData} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
              <defs>
                <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={color} stopOpacity={0.4} />
                  <stop offset="95%" stopColor={color} stopOpacity={0.0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" vertical={false} />
              <XAxis dataKey="displayTime" stroke="#4B5563" fontSize={10} tickLine={false} />
              <YAxis domain={[0, max]} stroke="#4B5563" fontSize={10} tickLine={false} unit={unit} />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0F172A',
                  borderColor: '#334155',
                  borderRadius: '0.75rem',
                  fontSize: '11px',
                  fontFamily: 'monospace',
                }}
                formatter={(val) => [`${val} ${unit}`, title]}
                labelStyle={{ color: '#94A3B8' }}
              />
              <Area
                type="monotone"
                dataKey={dataKey}
                stroke={color}
                strokeWidth={2}
                fillOpacity={1}
                fill={`url(#${gradientId})`}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}

