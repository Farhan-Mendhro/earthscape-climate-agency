export type User = { username: string; role: 'admin' | 'analyst' }
export type Alert = { title: string; text: string; region: string; date: string; severity: string }
export type DashboardData = {
  monthly: { month: string; temp: number; rain: number }[]
  readings: { sensor: string; region: string; value: string }[]
  anomalies: { title: string; severity: string }[]
  predictions: { label: string; value: string }[]
}
