import React, { useState } from 'react';
import { Search, ArrowUpDown, Terminal } from 'lucide-react';

export default function ProcessTable({ processes = [] }) {
  const [searchTerm, setSearchTerm] = useState('');
  const [sortBy, setSortBy] = useState('cpu_percent'); // 'cpu_percent' or 'memory_percent'
  const [sortAsc, setSortAsc] = useState(false);

  const handleSort = (field) => {
    if (sortBy === field) {
      setSortAsc(!sortAsc);
    } else {
      setSortBy(field);
      setSortAsc(false);
    }
  };

  const filtered = processes
    .filter((p) => p.name.toLowerCase().includes(searchTerm.toLowerCase()) || String(p.pid).includes(searchTerm))
    .sort((a, b) => {
      const valA = a[sortBy] || 0;
      const valB = b[sortBy] || 0;
      return sortAsc ? valA - valB : valB - valA;
    });

  return (
    <div className="bg-[#111827] border border-slate-800 rounded-2xl p-5 shadow-xl">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
        <div>
          <h4 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
            <Terminal className="w-4 h-4 text-cyan-400" />
            <span>Active Process Monitor</span>
          </h4>
          <p className="text-xs text-slate-500">Top hardware-consuming operating system tasks</p>
        </div>

        {/* Search input */}
        <div className="relative">
          <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Filter by name or PID..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="bg-slate-900 border border-slate-700 text-xs rounded-xl pl-8 pr-3 py-1.5 text-slate-200 placeholder-slate-500 focus:outline-none focus:border-cyan-500 w-52"
          />
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-slate-400 font-semibold tracking-wider uppercase text-[10px]">
              <th className="py-2.5 px-3">PID</th>
              <th className="py-2.5 px-3">Process Name</th>
              <th
                className="py-2.5 px-3 cursor-pointer hover:text-cyan-400 select-none"
                onClick={() => handleSort('cpu_percent')}
              >
                <div className="flex items-center gap-1">
                  <span>CPU %</span>
                  <ArrowUpDown className="w-3 h-3" />
                </div>
              </th>
              <th
                className="py-2.5 px-3 cursor-pointer hover:text-purple-400 select-none"
                onClick={() => handleSort('memory_percent')}
              >
                <div className="flex items-center gap-1">
                  <span>RAM %</span>
                  <ArrowUpDown className="w-3 h-3" />
                </div>
              </th>
              <th className="py-2.5 px-3">Threads</th>
              <th className="py-2.5 px-3">State</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60 font-mono">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={6} className="text-center py-6 text-slate-500 font-sans">
                  No active processes match your filter.
                </td>
              </tr>
            ) : (
              filtered.map((proc) => (
                <tr key={proc.pid} className="hover:bg-slate-800/40 transition duration-150">
                  <td className="py-2.5 px-3 text-slate-400">{proc.pid}</td>
                  <td className="py-2.5 px-3 font-semibold text-slate-200 font-sans truncate max-w-xs">{proc.name}</td>
                  <td className="py-2.5 px-3 text-cyan-400 font-bold">{proc.cpu_percent.toFixed(1)}%</td>
                  <td className="py-2.5 px-3 text-purple-400 font-bold">{proc.memory_percent.toFixed(2)}%</td>
                  <td className="py-2.5 px-3 text-slate-400">{proc.num_threads}</td>
                  <td className="py-2.5 px-3">
                    <span className="px-2 py-0.5 rounded text-[10px] font-sans font-medium uppercase bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      {proc.status}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

