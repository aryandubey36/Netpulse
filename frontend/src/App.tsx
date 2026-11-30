import { useEffect, useState, type FormEvent } from 'react'
import { Activity, AlertTriangle, ArrowDownToLine, ArrowUpRight, Check, ChevronDown, CircleHelp, Command, Cpu, LoaderCircle, Plus, RefreshCw, Router, Server, ShieldCheck, Signal, Wifi, X } from 'lucide-react'
import { API_BASE_URL, createDevice, getAlerts, getDevices, getHealth, updateDeviceStatus, type Alert, type Device, type DeviceCreate, type DeviceStatus, type DeviceType } from './api/client'
import './dashboard.css'

type Filter = 'all' | DeviceStatus

const deviceTypeLabels: Record<DeviceType, string> = { router: 'Router', switch: 'Switch', server: 'Server' }
const typeIcons: Record<DeviceType, typeof Router> = { router: Router, switch: Cpu, server: Server }

function isValidIPv4(value: string) {
  const octets = value.split('.')
  return octets.length === 4 && octets.every((octet) => /^(0|[1-9]\d{0,2})$/.test(octet) && Number(octet) <= 255)
}

async function loadDashboardData() {
  const [devices, alerts, health] = await Promise.all([getDevices(), getAlerts(), getHealth()])
  return { devices, alerts, apiOnline: health.status === 'ok' }
}

function formatTime(value: string) {
  return new Intl.DateTimeFormat('en', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }).format(new Date(value))
}

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [apiOnline, setApiOnline] = useState(false)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [pendingDevice, setPendingDevice] = useState<string | null>(null)
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [form, setForm] = useState<DeviceCreate>({ device_id: '', name: '', device_type: 'router', ip_address: '', status: 'online' })

  useEffect(() => {
    let active = true
    loadDashboardData()
      .then((data) => {
        if (!active) return
        setDevices(data.devices)
        setAlerts(data.alerts)
        setApiOnline(data.apiOnline)
      })
      .catch((requestError: unknown) => {
        if (!active) return
        setApiOnline(false)
        setError(requestError instanceof Error ? requestError.message : 'Unable to reach the NetPulse API.')
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  async function refreshDashboard() {
    setRefreshing(true)
    setError('')
    try {
      const data = await loadDashboardData()
      setDevices(data.devices)
      setAlerts(data.alerts)
      setApiOnline(data.apiOnline)
    } catch (requestError) {
      setApiOnline(false)
      setError(requestError instanceof Error ? requestError.message : 'Unable to reach the NetPulse API.')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const ipAddress = form.ip_address.trim()
    if (!isValidIPv4(ipAddress)) {
      setError('Enter a valid IPv4 address from 0.0.0.0 to 255.255.255.255.')
      setNotice('')
      return
    }
    setSaving(true)
    setError('')
    setNotice('')
    try {
      await createDevice({ ...form, device_id: form.device_id.trim(), name: form.name.trim(), ip_address: ipAddress })
      setForm({ device_id: '', name: '', device_type: 'router', ip_address: '', status: 'online' })
      setNotice('Device registered and added to your inventory.')
      await refreshDashboard()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Could not register this device.')
    } finally {
      setSaving(false)
    }
  }

  async function handleStatusChange(device: Device) {
    const nextStatus: DeviceStatus = device.status === 'online' ? 'offline' : 'online'
    setPendingDevice(device.device_id)
    setError('')
    try {
      await updateDeviceStatus(device.device_id, nextStatus)
      await refreshDashboard()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Could not update device status.')
    } finally {
      setPendingDevice(null)
    }
  }

  const onlineCount = devices.filter((device) => device.status === 'online').length
  const offlineCount = devices.length - onlineCount
  const visibleDevices = devices.filter((device) => {
    const matchesFilter = filter === 'all' || device.status === filter
    const query = search.trim().toLowerCase()
    return matchesFilter && (!query || [device.device_id, device.name, device.ip_address].some((value) => value.toLowerCase().includes(query)))
  })

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#overview" aria-label="NetPulse overview"><span className="brand-mark"><Activity size={19} /></span><span>netpulse<span className="brand-period">.</span></span></a>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="primary-nav" aria-label="Primary navigation">
          <a className="nav-item active" href="#overview"><Signal size={17} /> Overview</a>
          <a className="nav-item" href="#devices"><Router size={17} /> Devices <span className="nav-count">{devices.length}</span></a>
          <a className="nav-item" href="#alerts"><AlertTriangle size={17} /> Alerts <span className="nav-count alert-count">{alerts.length}</span></a>
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-status"><span className={`status-pip ${apiOnline ? 'pip-online' : 'pip-offline'}`} /><span>{apiOnline ? 'API connected' : 'API unavailable'}</span><a className="icon-button sidebar-help" href={`${API_BASE_URL}/docs`} title="Open API documentation" aria-label="Open API documentation"><CircleHelp size={16} /></a></div>
          <div className="user-chip"><span className="user-avatar">NP</span><span className="user-name">Network team<small>Local workspace</small></span><ChevronDown size={15} /></div>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><span className="breadcrumb-slash">/</span><strong>Overview</strong></div>
          <div className="topbar-actions"><span className={`environment-pill ${apiOnline ? 'api-connected' : 'api-disconnected'}`}><span /> API {apiOnline ? 'CONNECTED' : 'OFFLINE'}</span><button className="icon-button" type="button" onClick={() => void refreshDashboard()} disabled={refreshing} title="Refresh data" aria-label="Refresh data"><RefreshCw size={16} className={refreshing ? 'spin' : ''} /></button></div>
        </header>

        <section className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> NETWORK OPERATIONS</div><h1>Network overview<span className="heading-period">.</span></h1><p className="page-subtitle">Your network, at a glance.</p></div><a className="docs-link" href={`${API_BASE_URL}/docs`} target="_blank" rel="noreferrer">API reference <ArrowUpRight size={15} /></a></section>
        {error && <div className="notice notice-error" role="alert"><AlertTriangle size={17} /><span>{error}</span><button className="notice-close" type="button" onClick={() => setError('')} aria-label="Dismiss error"><X size={16} /></button></div>}
        {notice && <div className="notice notice-success" role="status"><Check size={17} /><span>{notice}</span><button className="notice-close" type="button" onClick={() => setNotice('')} aria-label="Dismiss notification"><X size={16} /></button></div>}

        <section className="metrics" aria-label="Network summary">
          <article className="metric"><div className="metric-label">TOTAL DEVICES <span className="metric-icon"><Router size={15} /></span></div><div className="metric-value">{loading ? '—' : devices.length}</div><div className="metric-foot">Registered in this workspace</div></article>
          <article className="metric"><div className="metric-label">ONLINE <span className="status-pip pip-online" /></div><div className="metric-value">{loading ? '—' : onlineCount}</div><div className="metric-foot">Reporting normally</div></article>
          <article className="metric"><div className="metric-label">OFFLINE <span className="status-pip pip-offline" /></div><div className="metric-value">{loading ? '—' : offlineCount}</div><div className="metric-foot">Require attention</div></article>
          <article className="metric metric-last"><div className="metric-label">OPEN ALERTS <span className="metric-icon alert-metric-icon"><AlertTriangle size={15} /></span></div><div className="metric-value">{loading ? '—' : alerts.length}</div><div className="metric-foot">Offline transitions recorded</div></article>
        </section>

        <div className="content-grid">
          <section className="inventory-panel" id="devices">
            <div className="section-heading"><div><div className="section-kicker">MONITORING</div><h2>Device inventory</h2></div><button className="text-button" type="button" onClick={() => document.getElementById('device-id')?.focus()}><Plus size={16} /> Add device</button></div>
            <div className="inventory-controls">
              <div className="filter-tabs" role="group" aria-label="Filter devices by status">
                {(['all', 'online', 'offline'] as const).map((value) => <button className={filter === value ? 'filter-tab selected' : 'filter-tab'} type="button" key={value} onClick={() => setFilter(value)} aria-pressed={filter === value}>{value === 'all' ? 'All devices' : value[0].toUpperCase() + value.slice(1)}{value === 'all' && <span>{devices.length}</span>}</button>)}
              </div>
              <label className="search-box"><span className="search-symbol">⌕</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search devices" aria-label="Search devices" /><kbd>/</kbd></label>
            </div>
            <div className="table-scroll"><table className="device-table">
              <thead><tr><th scope="col">DEVICE</th><th scope="col">TYPE</th><th scope="col">IP ADDRESS</th><th scope="col">STATUS</th><th scope="col" aria-label="Actions" /></tr></thead>
              <tbody>
                {loading && <tr><td className="table-message" colSpan={5}><LoaderCircle className="spin" size={18} /> Loading network inventory…</td></tr>}
                {!loading && visibleDevices.map((device) => {
                  const TypeIcon = typeIcons[device.device_type]
                  const isPending = pendingDevice === device.device_id
                  return <tr key={device.device_id}>
                    <td><div className="device-name-cell"><span className={`device-avatar type-${device.device_type}`}><TypeIcon size={17} /></span><span className="device-title">{device.name}<small>{device.device_id}</small></span></div></td>
                    <td><span className="type-label">{deviceTypeLabels[device.device_type]}</span></td><td><code className="ip-address">{device.ip_address}</code></td>
                    <td><span className={`status-label ${device.status}`}><span className="status-pip" />{device.status}</span></td>
                    <td className="action-cell"><button className="row-action" type="button" onClick={() => void handleStatusChange(device)} disabled={isPending} title={`Mark ${device.device_id} ${device.status === 'online' ? 'offline' : 'online'}`} aria-label={`Mark ${device.device_id} ${device.status === 'online' ? 'offline' : 'online'}`}>{isPending ? <LoaderCircle className="spin" size={16} /> : device.status === 'online' ? <ArrowDownToLine size={16} /> : <Wifi size={16} />}</button></td>
                  </tr>
                })}
                {!loading && visibleDevices.length === 0 && <tr><td className="table-message empty-message" colSpan={5}><span className="empty-icon"><Router size={20} /></span><strong>{devices.length === 0 ? 'No devices registered yet' : 'No matching devices'}</strong><span>{devices.length === 0 ? 'Add your first network device using the form.' : 'Try another search or status filter.'}</span></td></tr>}
              </tbody>
            </table></div>
            <footer className="table-footer"><span>{visibleDevices.length} {visibleDevices.length === 1 ? 'device' : 'devices'} shown</span><span>Updates from NetPulse API</span></footer>
          </section>

          <aside className="right-rail">
            <section className="add-panel" aria-labelledby="add-heading">
              <div className="section-heading compact-heading"><div><div className="section-kicker">INVENTORY</div><h2 id="add-heading">Register a device</h2></div><span className="add-icon"><Plus size={18} /></span></div>
              <form className="device-form" onSubmit={handleCreate}>
                <label htmlFor="device-id">Device ID</label><input id="device-id" value={form.device_id} onChange={(event) => setForm({ ...form, device_id: event.target.value })} placeholder="e.g. RTR-101" required maxLength={64} />
                <label htmlFor="device-name">Device name</label><input id="device-name" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="Branch router" required maxLength={120} />
                <div className="form-two-col"><div><label htmlFor="device-type">Type</label><select id="device-type" value={form.device_type} onChange={(event) => setForm({ ...form, device_type: event.target.value as DeviceType })}><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></div><div><label htmlFor="device-status">Initial status</label><select id="device-status" value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value as DeviceStatus })}><option value="online">Online</option><option value="offline">Offline</option></select></div></div>
                <label htmlFor="device-ip">IP address</label><input id="device-ip" value={form.ip_address} onChange={(event) => setForm({ ...form, ip_address: event.target.value })} placeholder="192.168.10.1" inputMode="decimal" pattern="(?:[0-9]{1,3}\.){3}[0-9]{1,3}" title="Enter an IPv4 address" required />
                <button className="submit-button" type="submit" disabled={saving}>{saving ? <LoaderCircle className="spin" size={17} /> : <Plus size={17} />}{saving ? 'Registering…' : 'Register device'}</button>
              </form>
            </section>
            <section className="alerts-panel" id="alerts">
              <div className="section-heading compact-heading"><div><div className="section-kicker">ACTIVITY</div><h2>Recent alerts</h2></div><span className="alert-count-badge">{alerts.length}</span></div>
              {alerts.length === 0 ? <div className="alerts-empty"><ShieldCheck size={19} /><span>All clear. No offline transitions recorded.</span></div> : <ul className="alert-list">{[...alerts].reverse().slice(0, 4).map((alert, index) => <li className="alert-item" key={`${alert.device_id}-${alert.timestamp}-${index}`}><span className="alert-marker"><AlertTriangle size={15} /></span><span className="alert-copy"><strong>{alert.device_id}</strong><span>{alert.message}</span><small>{formatTime(alert.timestamp)}</small></span></li>)}</ul>}
              {alerts.length > 4 && <div className="more-alerts">Showing latest 4 of {alerts.length}</div>}
            </section>
          </aside>
        </div>

        <footer className="page-footer"><span><span className={`status-pip ${apiOnline ? 'pip-online' : 'pip-offline'}`} /> {apiOnline ? 'All systems operational' : 'Waiting for API connection'}</span><span>NetPulse <span className="footer-separator">·</span> v1.1.0</span><span className="footer-shortcut"><Command size={13} /><span>Local monitoring</span></span></footer>
      </main>
    </div>
  )
}

export default App
