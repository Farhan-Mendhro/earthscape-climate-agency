import { Bell, CloudRain, LayoutDashboard, MessageSquare, Thermometer, TriangleAlert, Waves, Wind } from 'lucide-react'

const indicators = [
  { icon: Thermometer, name: 'Temperature', note: 'Monthly averages and extremes' },
  { icon: CloudRain, name: 'Rainfall', note: 'Seasonal totals and shifts' },
  { icon: Wind, name: 'Wind', note: 'Planned indicator' },
  { icon: Waves, name: 'Sea level', note: 'Planned indicator' },
  { icon: TriangleAlert, name: 'Anomalies', note: 'Severity-tagged unusual events' },
]

const modules = [
  { icon: LayoutDashboard, title: 'Climate Dashboard', text: 'One central place for KPIs, charts, sensor readings, and predictions.' },
  { icon: Bell, title: 'Alerts Feed', text: 'Review regional climate notices organized by High, Medium, and Low severity.' },
  { icon: MessageSquare, title: 'Analyst Feedback', text: 'Log bugs, ideas, or support questions straight to MongoDB when signed in.' },
]

// Platform summary (intentionally does NOT duplicate the /dashboard charts)
export default function OverviewSection() {
  return (
    <section className="wrap center page-section" id="overview">
      <span className="pill dot">Platform overview</span>
      <h2>One Platform for Climate Monitoring</h2>
      <p className="section-lead">
        The live charts, sensor readings, and predictions live in the single Dashboard view so nothing is duplicated.
      </p>

      <div className="overview-grid">
        <div className="card overview-panel">
          <h3>Indicators We Track</h3>
          <p>Sample values are clearly labeled until the data pipeline is connected.</p>
          <ul className="indicator-list">
            {indicators.map(({ icon: Icon, name, note }) => (
              <li key={name}>
                <span className="icon-box small"><Icon size={18} /></span>
                <div>
                  <strong>{name}</strong>
                  <small>{note}</small>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <div className="overview-modules">
          {modules.map(({ icon: Icon, title, text }) => (
            <article className="card module-card" key={title}>
              <span className="icon-box"><Icon size={20} /></span>
              <div>
                <h3>{title}</h3>
                <p>{text}</p>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}
