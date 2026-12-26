import { Activity, Database, FileText, TriangleAlert } from 'lucide-react'

const features = [
  {
    icon: Database,
    title: 'Data collection',
    status: 'Planned',
    text: 'Bring temperature, rainfall, and sensor records from multiple sources into one place.',
  },
  {
    icon: Activity,
    title: 'Climate analysis',
    status: 'Ready in UI',
    text: 'Explore monthly temperature and rainfall patterns with clear interactive charts.',
  },
  {
    icon: TriangleAlert,
    title: 'Anomaly monitoring',
    status: 'Ready in UI',
    text: 'Flag unusual readings with clear severity levels across regions and dates.',
  },
  {
    icon: FileText,
    title: 'Feedback & reporting',
    status: 'Ready',
    text: 'Submit bug reports, suggestions, and support notes saved through the Flask API.',
  },
]

export default function FeaturesSection() {
  return (
    <section className="wrap center page-section" id="features">
      <span className="pill dot">Core features</span>
      <h2>Everything You Need to Follow the Climate</h2>
      <p className="section-lead">Clear tools built for monitoring patterns today, with automated processing planned next.</p>
      <div className="feature-grid">
        {features.map(({ icon: Icon, title, status, text }) => (
          <article className="card feature-card" key={title}>
            <div className="feature-top">
              <div className="icon-box"><Icon size={22} /></div>
              <span className="status-tag">{status}</span>
            </div>
            <h3>{title}</h3>
            <p>{text}</p>
          </article>
        ))}
      </div>
    </section>
  )
}
