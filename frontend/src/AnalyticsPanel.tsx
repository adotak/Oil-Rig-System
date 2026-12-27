import React, { useEffect, useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { api } from './api';
import './login.css';

interface Point {
  time: string;
  value: number;
}

interface AnalyticsPanelProps {
  token: string;
}

export const AnalyticsPanel: React.FC<AnalyticsPanelProps> = ({ token }) => {
  const [data, setData] = useState<Point[]>([]);
  const [selectedEq, setSelectedEq] = useState('V-101');

  useEffect(() => {
    let current = true;
    const fetchHistory = async () => {
      try {
        const rows = await api<{ timestamp: string; value: number }[]>(`/api/history/${selectedEq}`, token);
        if (current) setData(rows.map(r => ({ time: new Date(r.timestamp).toLocaleTimeString(), value: r.value })));
      } catch {
        // Keep the last chart; the next refresh tries again.
      }
    };

    fetchHistory();
    const interval = setInterval(fetchHistory, 5000);
    return () => {
      current = false;
      clearInterval(interval);
    };
  }, [selectedEq, token]);

  return (
    <div className="chart-container">
      <div className="chart-header">
        <h3>Pressure History</h3>
        <select aria-label="Equipment" value={selectedEq} onChange={e => setSelectedEq(e.target.value)}>
          <option value="V-101">V-101 (Main Inlet Valve)</option>
          <option value="P-201">P-201 (Water Injection Pump)</option>
          <option value="K-102">K-102 (High-Pressure Compressor)</option>
          <option value="S-441">S-441 (H2S Sensor Array)</option>
        </select>
      </div>
      <div style={{ height: '300px', width: '100%' }}>
        <ResponsiveContainer>
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#2c2e3b" />
            <XAxis dataKey="time" stroke="#a0aabf" />
            <YAxis stroke="#a0aabf" domain={['auto', 'auto']} />
            <Tooltip contentStyle={{ backgroundColor: '#1a1c23', border: 'none' }} />
            <Line type="monotone" dataKey="value" stroke="#3b82f6" strokeWidth={2} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};
