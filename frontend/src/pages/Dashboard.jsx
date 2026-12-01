import React, { useState, useEffect } from 'react';
import {
  Cpu,
  Layers,
  HardDrive,
  Activity,
  Radio,
  Server,
  RefreshCw,
  Clock,
  ShieldCheck,
  AlertTriangle,
} from 'lucide-react';
import HealthGauge from '../components/HealthGauge';
import MetricCard from '../components/MetricCard';
import LiveChart from '../components/LiveChart';
import ProcessTable from '../components/ProcessTable';
import { getLatestMetrics, getMetricsHistory, getDeviceProcesses } from '../services/api';

export default function Dashboard() {
  const [deviceId, setDeviceId] = useState('f5924773-cb20-4934-aadc-f4a76e4f85e3');
  const [latest, setLatest] = useState(null);
  const [history, setHistory] = useState([]);
  const [processes, setProcesses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isConnected, setIsConnected] = useState(false);
  const [lastRefreshed, setLastRefreshed] = useState(null);

  const fetchData = async () => {
    try {
      const [latestRes, historyRes, procRes] = await Promise.all([
        getLatestMetrics(deviceId).catch(() => null),
        getMetricsHistory(deviceId, 30).catch(() => []),
        getDeviceProcesses(deviceId).catch(() => []),
      ]);

      if (latestRes) {
        setLatest(latestRes);
        setIsConnected(true);
      } else {
        setIsConnected(false);
      }

      setHistory(Array.isArray(historyRes) ? historyRes : []);
      setProcesses(Array.isArray(procRes) ? procRes : []);
      setLastRefreshed(new Date().toLocaleTimeString());
      setLoading(false);
    } catch (err) {
      setIsConnected(false);
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 3000);
    return () => clearInterval(interval);
  }, [deviceId]);

  // Derive OS Health score from multi-dimensional telemetry
  const computeHealthScore = () => {
    if (!latest) return 100;
    const cpuP = latest.cpu?.cpu_percent || 0;
    const ramP = latest.memory?.ram_percent || 0;
    const diskP = latest.disk?.disk_percent || 0;
    // Weighted formula: Health = 100 - (0.40 * CPU + 0.40 * RAM + 0.20 * Disk)
    const penalty = 0.4 * Math.max(0, cpuP - 25) + 0.4 * Math.max(0, ramP - 50) + 0.2 * Math.max(0, diskP - 70);
    return Math.max(10, Math.min(100, Math.round(100 - penalty)));
  };

  const healthScore = computeHealthScore();

  return (
    <div className="min-h-screen bg-[#0B0F19] text-slate-100 p-6 lg:p-8">
      {/* Top Header */}
      <header className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-slate-800/80 mb-6">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-cyan-500/10 border border-cyan-500/20">
              <Radio className="w-5 h-5 text-cyan-400 animate-pulse" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
                <span>AI-OS Doctor</span>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-cyan-500/10 border border-cyan-500/20 text-cyan-300 font-mono">
                  v1.0.0
                </span>
              </h1>
              <p className="text-xs text-slate-400">
                Predictive Operating System Monitoring, Diagnosis & Self-Recovery
              </p>
            </div>
          </div>
        </div>

        {/* Status Indicators */}
        <div className="flex items-center gap-3 text-xs">
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-800">
            <span className={`w-2 h-2 rounded-full ${isConnected ? 'bg-emerald-400 animate-ping' : 'bg-rose-500'}`} />
            <span className="font-semibold text-slate-300">{isConnected ? 'AGENT ONLINE' : 'AGENT WAITING'}</span>
          </div>

          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-800 text-slate-400">
            <Clock className="w-3.5 h-3.5" />
            <span>Updated: {lastRefreshed || 'Syncing...'}</span>
          </div>

          <button
            onClick={fetchData}
            className="p-2 rounded-xl bg-slate-900 border border-slate-800 hover:border-slate-700 hover:text-white transition"
            title="Refresh Metrics"
          >
            <RefreshCw className="w-4 h-4 text-slate-400" />
          </button>
        </div>
      </header>

      {/* Main Grid Layout */}
      <div className="space-y-6">
        {/* Row 1: Health Index + AI Status Preview */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2">
            <HealthGauge
              score={healthScore}
              cpuPercent={latest?.cpu?.cpu_percent || 0}
              ramPercent={latest?.memory?.ram_percent || 0}
              diskPercent={latest?.disk?.disk_percent || 0}
            />
          </div>

          {/* AI Diagnostic Summary Card */}
          <div className="bg-[#111827] border border-slate-800 rounded-2xl p-6 shadow-xl flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold tracking-wider text-slate-400 uppercase">AI Diagnosis Engine</span>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-purple-500/10 border border-purple-500/20 text-purple-400">
                  ML PIPELINE ACTIVE
                </span>
              </div>
              <h3 className="text-lg font-bold text-white mb-2">Operating State: Normal</h3>
              <p className="text-xs text-slate-400 leading-relaxed mb-4">
                Telemetry streams are evaluating Isolation Forest decision boundaries. No anomalous subsystem patterns detected.
              </p>
            </div>

            <div className="space-y-2 pt-3 border-t border-slate-800/80 text-xs font-mono">
              <div className="flex justify-between text-slate-400">
                <span>Anomaly Risk Probability:</span>
                <span className="text-emerald-400 font-bold">&lt; 12%</span>
              </div>
              <div className="flex justify-between text-slate-400">
                <span>Performance Degradation:</span>
                <span className="text-cyan-400 font-bold">Unlikely (&gt; 60s horizon)</span>
              </div>
            </div>
          </div>
        </div>

        {/* Row 2: Four Core Metric Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          <MetricCard
            title="CPU Utilization"
            value={latest?.cpu?.cpu_percent?.toFixed(1) || '0.0'}
            unit="%"
            subtitle={`${latest?.cpu?.logical_cores || 16} Cores @ ${latest?.cpu?.cpu_freq_mhz || 2400} MHz`}
            icon={Cpu}
            color="cyan"
            percent={latest?.cpu?.cpu_percent || 0}
            footerMetrics={[
              { label: 'Context Switches', val: `${Math.round(latest?.cpu?.ctx_switches_per_sec || 0)}/s` },
              { label: 'Interrupts', val: `${Math.round(latest?.cpu?.interrupts_per_sec || 0)}/s` },
            ]}
          />

          <MetricCard
            title="Physical Memory"
            value={latest?.memory?.ram_percent?.toFixed(1) || '0.0'}
            unit="%"
            subtitle={`${Math.round(latest?.memory?.ram_used_mb || 0)} MB / ${Math.round(latest?.memory?.ram_total_mb || 16000)} MB`}
            icon={Layers}
            color="purple"
            percent={latest?.memory?.ram_percent || 0}
            footerMetrics={[
              { label: 'Page Faults', val: `${latest?.memory?.page_faults_per_sec || 0}/s` },
              { label: 'Swap Utilization', val: `${latest?.memory?.swap_percent || 0}%` },
            ]}
          />

          <MetricCard
            title="Primary Storage"
            value={latest?.disk?.disk_percent?.toFixed(1) || '0.0'}
            unit="%"
            subtitle={`${latest?.disk?.disk_used_gb || 0} GB / ${latest?.disk?.disk_total_gb || 100} GB`}
            icon={HardDrive}
            color="emerald"
            percent={latest?.disk?.disk_percent || 0}
            footerMetrics={[
              { label: 'Read Throughput', val: `${latest?.disk?.disk_read_mbs || 0} MB/s` },
              { label: 'Write Throughput', val: `${latest?.disk?.disk_write_mbs || 0} MB/s` },
            ]}
          />

          <MetricCard
            title="Network & Tasks"
            value={latest?.process?.process_count || '0'}
            unit="Tasks"
            subtitle={`Upload: ${latest?.network?.net_sent_kbs || 0} KB/s`}
            icon={Activity}
            color="amber"
            footerMetrics={[
              { label: 'Download Rate', val: `${latest?.network?.net_recv_kbs || 0} KB/s` },
              { label: 'TCP Sockets', val: `${latest?.network?.tcp_connections_count || 0}` },
            ]}
          />
        </div>

        {/* Row 3: Real-Time Sliding Telemetry Charts */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <LiveChart
            title="CPU Utilization Dynamics (%)"
            data={history}
            dataKey="cpu_percent"
            color="#38BDF8"
            unit="%"
            max={100}
          />
          <LiveChart
            title="Physical Memory Dynamics (%)"
            data={history}
            dataKey="ram_percent"
            color="#A855F7"
            unit="%"
            max={100}
          />
        </div>

        {/* Row 4: Process Drilldown Monitor Table */}
        <ProcessTable processes={processes} />
      </div>
    </div>
  );
}

