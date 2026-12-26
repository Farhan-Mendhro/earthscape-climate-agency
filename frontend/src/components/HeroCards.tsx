import { Bar, BarChart, ResponsiveContainer, XAxis, YAxis } from 'recharts'
import { monthly } from '../data/demo'

export default function HeroCards() {
  return (
    <div className="hero-cards">
      <div className="glass">
        <h3>Temperature overview</h3><small>Monthly average in C | SAMPLE DATA</small>
        <ResponsiveContainer width="100%" height={230}>
          <BarChart data={monthly}>
            <XAxis dataKey="month" stroke="#fff" tickLine={false} axisLine={false} fontSize={12} />
            <YAxis domain={[0, 40]} width={28} stroke="#fff" tickLine={false} axisLine={false} fontSize={12} />
            <Bar dataKey="temp" fill="#1746E8" barSize={18} radius={9} background={{ fill: '#E2F0FF', radius: 9 }} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="glass">
        <h3>Sensor coverage</h3><small>Readings received | SAMPLE DATA</small>
        <svg viewBox="0 0 300 180" role="img" aria-label="Sample sensor coverage: 75 percent">
          {Array.from({ length: 24 }, (_, i) => (
            <rect key={i} x="30" y="155" width="38" height="8" rx="4" fill={i < 18 ? '#1746E8' : '#E2F0FF'} transform={`rotate(${i * (180 / 23)} 150 159)`} />
          ))}
          <text x="150" y="150" textAnchor="middle" fill="#fff" fontSize="32">75%</text>
        </svg>
      </div>
    </div>
  )
}
