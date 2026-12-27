import { useCallback, useEffect, useState, useRef } from 'react'
import './index.css'
import { Login } from './Login'
import { AnalyticsPanel } from './AnalyticsPanel'
import { ChatPanel } from './ChatPanel'
import { api, LOGGED_OUT, wsUrl } from './api'

interface Equipment {
  id: string
  name: string
  status: string
  health: number
}

interface CVAlert {
  value: string
  sector: string
}

interface RCAReport {
  target: string
  cause: string
  reason: string
}

interface Robot {
  id: string
  type: string
  status: string
  x: number
  y: number
  target_x: number
  target_y: number
  battery: number
}

interface TelemetryData {
  type: string
  equipment: Equipment[]
  robot_fleet?: Robot[]
  agent_logs?: string[]
  cv_alerts?: CVAlert[]
  rca_reports?: RCAReport[]
}

function App() {
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [robots, setRobots] = useState<Robot[]>([])
  const [logs, setLogs] = useState<string[]>([])
  const [cvAlerts, setCvAlerts] = useState<CVAlert[]>([])
  const [activeRca, setActiveRca] = useState<RCAReport | null>(null)
  
  const [token, setToken] = useState<string | null>(localStorage.getItem('token'))
  const [role, setRole] = useState<string | null>(localStorage.getItem('role'))
  
  const [connected, setConnected] = useState(false)
  const [notice, setNotice] = useState('')
  const logContainerRef = useRef<HTMLDivElement>(null)
  const cvContainerRef = useRef<HTMLDivElement>(null)

  const handleLogout = useCallback(() => {
    localStorage.removeItem('token')
    localStorage.removeItem('role')
    setToken(null)
    setRole(null)
  }, [])

  useEffect(() => {
    window.addEventListener(LOGGED_OUT, handleLogout)
    return () => window.removeEventListener(LOGGED_OUT, handleLogout)
  }, [handleLogout])

  // Live feed: connects after login and reconnects if the server restarts.
  useEffect(() => {
    if (!token) return
    let socket: WebSocket
    let retry: ReturnType<typeof setTimeout> | undefined
    let stopped = false

    const connect = () => {
      socket = new WebSocket(wsUrl(token))
      socket.onmessage = (event) => {
        const data: TelemetryData = JSON.parse(event.data)
        if (data.type !== 'telemetry') return
        setConnected(true)
        setEquipment(data.equipment)
        setRobots(data.robot_fleet ?? [])
        if (data.agent_logs?.length) setLogs(prev => [...prev, ...data.agent_logs!].slice(-50))
        if (data.cv_alerts?.length) setCvAlerts(prev => [...prev, ...data.cv_alerts!].slice(-20))
        if (data.rca_reports?.length) setActiveRca(data.rca_reports[0])
      }
      socket.onclose = (event) => {
        if (stopped) return
        setConnected(false)
        if (event.code === 1008) handleLogout() // the token expired
        else retry = setTimeout(connect, 3000)
      }
    }
    connect()

    return () => {
      stopped = true
      clearTimeout(retry)
      socket.close()
      setConnected(false)
    }
  }, [token, handleLogout])

  useEffect(() => {
    if (!notice) return
    const timer = setTimeout(() => setNotice(''), 5000)
    return () => clearTimeout(timer)
  }, [notice])

  useEffect(() => {
    if (logContainerRef.current) logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight
    if (cvContainerRef.current) cvContainerRef.current.scrollTop = cvContainerRef.current.scrollHeight
  }, [logs, cvAlerts])

  const getStatusClass = (status: string) => {
    if (status === 'Operational') return 'status-ok'
    if (status === 'Warning') return 'status-warning'
    if (status === 'Critical') return 'status-critical'
    return 'status-offline'
  }

  const getLogClass = (log: string) => {
    if (log.includes('CRITICAL')) return 'log-entry critical'
    if (log.includes('ALERT') || log.includes('SAFETY VIOLATION')) return 'log-entry alert'
    return 'log-entry'
  }

  // Equipment status to Sector mapping
  const equipmentSectors: Record<string, string> = {
    'V-101': 'A',
    'P-201': 'B',
    'K-102': 'C',
    'S-441': 'D'
  }

  // Determine active alert sectors
  const activeAlertSectors: string[] = []
  equipment.forEach(eq => {
    if ((eq.status === 'Critical' || eq.status === 'Warning') && equipmentSectors[eq.id]) {
      activeAlertSectors.push(equipmentSectors[eq.id])
    }
  })
  cvAlerts.slice(-3).forEach(alert => {
    if (alert.sector && !activeAlertSectors.includes(alert.sector)) {
      activeAlertSectors.push(alert.sector)
    }
  })

  const command = async (path: string, body: unknown) => {
    if (!token) return
    try {
      setNotice((await api<{ message: string }>(path, token, body)).message)
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Could not reach the server.')
    }
  }

  const handleDispatch = async (sector: string) => {
    await command('/api/dispatch', { sector })
  }

  const handleESD = async (equipment_id: string) => {
    await command('/api/esd', { equipment_id })
  }

  const handleResolveCV = () => setCvAlerts([])

  if (!token) {
    return (
      <Login onLogin={(t, r) => {
        localStorage.setItem('token', t);
        localStorage.setItem('role', r);
        setToken(t);
        setRole(r);
      }} />
    );
  }


  return (
    <div className="app-container">
      {/* Sidebar */}
      <aside className="sidebar">
        <div className="logo">OilRigX AI</div>
        <div style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginTop: 'auto' }}>
          Autonomous Command Center<br/>
          Live feed: <span role="status">{connected ? 'Connected' : 'Connecting…'}</span><br/><br/>
          <strong>User: {role}</strong><br/>
          <button onClick={handleLogout} style={{ marginTop: '1rem', background: 'transparent', color: 'var(--status-critical)', border: '1px solid var(--status-critical)', padding: '5px 10px', borderRadius: '4px', cursor: 'pointer' }}>Logout</button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="dashboard-content">
        <header style={{ marginBottom: '0.5rem' }}>
          <h1 style={{ fontSize: '1.8rem', fontWeight: '700' }}>Facility Digital Twin</h1>
          <p style={{ color: 'var(--text-secondary)' }}>Simulated telemetry, anomaly detection and robot coordination</p>
        </header>

        {/* Equipment Grid */}
        <section className="grid-cards">
          {equipment.map(eq => (
            <div key={eq.id} className="glass-panel eq-card">
              <div className="eq-header">
                <div>
                  <div className="eq-title">{eq.id}</div>
                  <div style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>{eq.name}</div>
                </div>
                <span className={`status-badge ${getStatusClass(eq.status)}`}>
                  {eq.status}
                </span>
              </div>
              
              <div style={{ marginTop: '0.5rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem', fontSize: '0.875rem' }}>
                  <span>Health Score</span>
                  <span style={{ fontWeight: '600' }}>{eq.health.toFixed(1)}%</span>
                </div>
                <div className="progress-container">
                  <div 
                    className="progress-bar" 
                    style={{ 
                      width: `${Math.max(0, eq.health)}%`,
                      backgroundColor: eq.health > 80 ? 'var(--status-ok)' : eq.health > 60 ? 'var(--status-warning)' : 'var(--status-critical)'
                    }}
                  ></div>
                </div>
              </div>
            </div>
          ))}
        </section>

        {/* Command & Control Panel */}
        <section className="glass-panel" style={{ marginBottom: '1.5rem', display: 'flex', gap: '1.5rem', flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: '250px' }}>
            <h2 style={{ fontSize: '1.1rem', marginBottom: '0.75rem', fontWeight: 600 }}>Manual Dispatch Override</h2>
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              <button className="cmd-btn" onClick={() => handleDispatch('A')}>Sector A</button>
              <button className="cmd-btn" onClick={() => handleDispatch('B')}>Sector B</button>
              <button className="cmd-btn" onClick={() => handleDispatch('C')}>Sector C</button>
              <button className="cmd-btn" onClick={() => handleDispatch('D')}>Sector D</button>
            </div>
          </div>
          <div style={{ flex: 1, minWidth: 'min(350px, 100%)' }}>
            <h2 style={{ fontSize: '1.1rem', marginBottom: '0.75rem', color: 'var(--status-critical)', fontWeight: 600 }}>Emergency Shutdown (ESD)</h2>
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              {equipment.map(eq => (
                <button key={`esd-${eq.id}`} className="cmd-btn critical-btn" disabled={role !== 'Admin' || eq.status === 'Offline'} onClick={() => handleESD(eq.id)}>ESD {eq.id}</button>
              ))}
            </div>
          </div>
          <div style={{ flex: 1, minWidth: '200px' }}>
            <h2 style={{ fontSize: '1.1rem', marginBottom: '0.75rem', fontWeight: 600 }}>CV Management</h2>
            <button className="cmd-btn warning-btn" onClick={handleResolveCV}>Acknowledge & Clear Alerts</button>
          </div>
          {role !== 'Admin' && <p className="panel-note">Only an admin can trigger an emergency shutdown.</p>}
          {notice && <p className="panel-note" role="status">{notice}</p>}
        </section>

        {/* Facility Map Component */}
        <section className="glass-panel facility-map-panel">
          <h2 style={{ fontSize: '1.2rem', marginBottom: '0.25rem' }}>Autonomous Robotics Swarm Locator</h2>
          <div className="map-container">
            {/* Sectors */}
            <div className={`map-sector sector-a ${activeAlertSectors.includes('A') ? 'alert-flash' : ''}`}>
              <span className="sector-label">Sector A</span>
              <span className="sector-description">Valves & Piping Deck</span>
            </div>
            <div className={`map-sector sector-b ${activeAlertSectors.includes('B') ? 'alert-flash' : ''}`}>
              <span className="sector-label">Sector B</span>
              <span className="sector-description">Water Injection Deck</span>
            </div>
            <div className={`map-sector sector-c ${activeAlertSectors.includes('C') ? 'alert-flash' : ''}`}>
              <span className="sector-label">Sector C</span>
              <span className="sector-description">Compressor Deck</span>
            </div>
            <div className={`map-sector sector-d ${activeAlertSectors.includes('D') ? 'alert-flash' : ''}`}>
              <span className="sector-label">Sector D</span>
              <span className="sector-description">Sensor Array Deck</span>
            </div>

            {/* Static Equipment Dots mapped to locations */}
            {equipment.map(eq => {
              const coords = {
                'V-101': { x: 25, y: 25 },
                'P-201': { x: 75, y: 25 },
                'K-102': { x: 25, y: 75 },
                'S-441': { x: 75, y: 75 },
              }[eq.id] || { x: 50, y: 50 };
              
              const statusClass = eq.status === 'Critical' ? 'critical' : eq.status === 'Warning' ? 'warning' : '';
              return (
                <div key={`map-eq-${eq.id}`} className="map-equipment" style={{ left: `${coords.x}%`, top: `${coords.y}%` }}>
                  <div className={`equipment-dot ${statusClass}`}></div>
                  <span className="equipment-lbl">{eq.id}</span>
                </div>
              );
            })}

            {/* Live Robot Swarm Markers */}
            {robots.map(bot => {
              const botClass = bot.type === 'Air' ? 'air' : '';
              const statusClass = bot.status.toLowerCase();
              const icon = bot.type === 'Air' ? '🛸' : bot.id === 'Insp-Bot' ? '🤖' : '🚜';
              return (
                <div 
                  key={bot.id} 
                  className={`robot-marker ${botClass} ${statusClass}`} 
                  style={{ left: `${bot.x}%`, top: `${bot.y}%` }}
                >
                  <span className="robot-icon">{icon}</span>
                  <div className="robot-tooltip">
                    <strong>{bot.id}</strong> ({bot.type})<br/>
                    Status: {bot.status}<br/>
                    Battery: {bot.battery}%<br/>
                    Pos: ({bot.x?.toFixed(1) || 0}, {bot.y?.toFixed(1) || 0})<br/>
                    {bot.target_x !== undefined && bot.target_y !== undefined && (
                      <>Target: ({bot.target_x.toFixed(1)}, {bot.target_y.toFixed(1)})</>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Analytics Panel */}
        <AnalyticsPanel token={token} />

        {/* Bottom Panels (Logs & CV) */}
        <section className="bottom-panels">
          <div>
            <h2 style={{ fontSize: '1.2rem', marginBottom: '1rem' }}>Multi-Agent Activity Log</h2>
            <div className="glass-panel agent-log-container" ref={logContainerRef}>
              {logs.length === 0 ? (
                <div style={{ color: 'var(--text-secondary)', textAlign: 'center', marginTop: '2rem' }}>Monitoring...</div>
              ) : (
                logs.map((log, index) => <div key={index} className={getLogClass(log)}>{log}</div>)
              )}
            </div>
          </div>
          
          <div>
            <h2 style={{ fontSize: '1.2rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ color: 'var(--accent-cyan)' }}>●</span> Camera Alerts (simulated)
            </h2>
            <div className="glass-panel cv-feed-container" ref={cvContainerRef}>
              {cvAlerts.length === 0 ? (
                <div style={{ color: 'var(--text-secondary)', textAlign: 'center', marginTop: '2rem' }}>No anomalies detected.</div>
              ) : (
                cvAlerts.map((alert, index) => (
                  <div key={index} className="cv-alert">
                    <span className="cv-icon">📷</span>
                    <div>
                      <div style={{ fontWeight: '600', color: 'var(--status-critical)' }}>{alert.value}</div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Location: Sector {alert.sector}</div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </section>
      </main>

      {/* RCA Modal */}
      {activeRca && (
        <div className="modal-overlay">
          <div className="glass-panel rca-modal">
            <div className="rca-header">
              <h2 style={{ color: 'var(--status-critical)', margin: 0 }}>🚨 Root Cause Analysis</h2>
              <button className="close-btn" aria-label="Close" onClick={() => setActiveRca(null)}>&times;</button>
            </div>
            
            <p><strong>Incident Target:</strong> {activeRca.target} Critical Failure</p>
            <div className="dependency-tree">
              {activeRca.cause === activeRca.target ? (
                <>{activeRca.target} (origin and failure point)</>
              ) : (
                <>
                  {activeRca.cause} (Origin)<br/>
                  &nbsp;│<br/>
                  &nbsp;└──► {activeRca.target} (Failure Point)
                </>
              )}
            </div>
            
            <div style={{ background: 'rgba(255,255,255,0.05)', padding: '1rem', borderRadius: '8px', borderLeft: '3px solid var(--accent-cyan)' }}>
              <strong>Diagnosis:</strong><br/>
              {activeRca.reason}
            </div>
          </div>
        </div>
      )}
      <ChatPanel token={token} />
    </div>
  )
}

export default App
