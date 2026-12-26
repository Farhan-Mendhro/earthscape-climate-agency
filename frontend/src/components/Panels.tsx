import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { DashboardData } from '../types'

const axis = { stroke: '#9BBCE4', fontSize: 12 }
const tip = { background: '#081C3B', border: '1px solid #2879F5' }

export default function Panels({ data, tag }: { data: DashboardData; tag: string }) {
  const { monthly, readings, anomalies, predictions } = data
  const average = monthly.length ? (monthly.reduce((sum, m) => sum + m.temp, 0) / monthly.length).toFixed(1) + ' C' : 'No data'
  const rainfall = monthly.length ? monthly.reduce((sum, m) => sum + m.rain, 0) + ' mm' : 'No data'
  const summary = [
    { label: 'Avg temperature', value: average }, { label: 'Total rainfall', value: rainfall },
    { label: 'Anomalies', value: anomalies.length }, { label: 'Predictions', value: predictions.length },
  ]
  return (
    <div className="panels">
      {summary.map((s) => (
        <div className="card" key={s.label}><small>{s.label}</small><strong>{s.value}</strong><em>{tag}</em></div>
      ))}
      <div className="card half">
        <h3>Temperature trend (C)</h3><em>{tag}</em>
        <ResponsiveContainer width="100%" height={220}>
          <AreaChart data={monthly}>
            <CartesianGrid stroke="#4598ff26" /><XAxis dataKey="month" {...axis} /><YAxis width={32} {...axis} /><Tooltip contentStyle={tip} />
            <Area dataKey="temp" stroke="#4598FF" fill="#2879F5" fillOpacity={0.35} />
          </AreaChart>
        </ResponsiveContainer>
      </div>
      <div className="card half">
        <h3>Rainfall (mm)</h3><em>{tag}</em>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={monthly}>
            <CartesianGrid stroke="#4598ff26" /><XAxis dataKey="month" {...axis} /><YAxis width={32} {...axis} /><Tooltip contentStyle={tip} cursor={false} />
            <Bar dataKey="rain" fill="#4598FF" radius={8} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="card half">
        <h3>Recent sensor readings</h3><em>{tag}</em>
        {readings.map((r) => <p className="row" key={r.sensor}><span>{r.sensor} - {r.region}</span><b>{r.value}</b></p>)}
      </div>
      <div className="card half">
        <h3>Anomaly overview</h3><em>{tag}</em>
        {anomalies.map((a) => <p className="row" key={a.title}><span>{a.title}</span><b>{a.severity}</b></p>)}
      </div>
      <div className="card half">
        <h3>Prediction overview</h3><em>{tag}</em>
        {predictions.map((p) => <p className="row" key={p.label}><span>{p.label}</span><b>{p.value}</b></p>)}
      </div>
    </div>
  )
}
