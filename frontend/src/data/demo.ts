// SAMPLE DATA ONLY - not real climate measurements
import type { DashboardData } from '../types'

export const monthly = [
  { month: 'Jan', temp: 18, rain: 12 }, { month: 'Feb', temp: 21, rain: 18 },
  { month: 'Mar', temp: 26, rain: 24 }, { month: 'Apr', temp: 30, rain: 15 },
  { month: 'May', temp: 33, rain: 8 },  { month: 'Jun', temp: 32, rain: 31 },
]
export const readings = [
  { sensor: 'S-101', region: 'Coastal', value: '31.2 C' },
  { sensor: 'S-204', region: 'Northern', value: '18.4 C' },
  { sensor: 'S-317', region: 'Central', value: '12 mm' },
]
export const alerts = [
  { title: 'High temperature', text: 'Temperature above the sample range.', region: 'Coastal', date: '2026-06-18', severity: 'High' },
  { title: 'Heavy rainfall', text: 'Rainfall above the monthly sample average.', region: 'Central', date: '2026-06-12', severity: 'Medium' },
  { title: 'Sensor gap', text: 'One sample reading is missing.', region: 'Northern', date: '2026-06-03', severity: 'Low' },
]
export const sample: DashboardData = {
  monthly, readings, anomalies: alerts,
  predictions: [{ label: 'Next month temperature', value: '31 C' }, { label: 'Next month rainfall', value: '28 mm' }],
}
