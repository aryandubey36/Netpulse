const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').replace(/\/$/, '')

export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'

export interface DeviceCreate {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export type Device = DeviceCreate

export interface Alert {
  device_id: string
  message: string
  timestamp: string
}

export interface Health {
  status: string
}

export { API_BASE_URL }

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: 'include',
    headers: {
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
  })

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`
    try {
      const body = await response.json() as { detail?: unknown }
      if (typeof body.detail === 'string') message = body.detail
      else if (Array.isArray(body.detail)) message = body.detail.map((item) => item.msg).join(', ')
    } catch {
      // Keep the status message when the response has no JSON body.
    }
    throw new Error(message)
  }

  return response.json() as Promise<T>
}

export function getDevices(): Promise<Device[]> {
  return request<Device[]>('/devices')
}

export function createDevice(device: DeviceCreate): Promise<Device> {
  return request<Device>('/devices', { method: 'POST', body: JSON.stringify(device) })
}

export function updateDeviceStatus(deviceId: string, status: DeviceStatus): Promise<Device> {
  return request<Device>(`/devices/${encodeURIComponent(deviceId)}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function getAlerts(): Promise<Alert[]> {
  return request<Alert[]>('/alerts')
}

export function getHealth(): Promise<Health> {
  return request<Health>('/health')
}