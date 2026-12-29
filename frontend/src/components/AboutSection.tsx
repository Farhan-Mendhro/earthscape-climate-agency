import { BarChart3, CheckCircle2, Clock, Cpu, Database, HardDrive, LineChart } from 'lucide-react'

const highlights = [
  { label: 'Project type', value: 'Open-source initiative', detail: 'Built with clean, beginner-readable code.' },
  { label: 'Web stack', value: 'React + Flask + MongoDB', detail: 'TypeScript UI backed by a simple JSON API.' },
  { label: 'Current data', value: 'Sample data labeled', detail: 'No fake logins or hidden mock submissions.' },
]

const pipeline = [
  { step: '01', icon: Database, title: 'Collect', text: 'Gather raw sensor and weather records.' },
  { step: '02', icon: HardDrive, title: 'Store', text: 'Keep clean datasets in structured storage.' },
  { step: '03', icon: Cpu, title: 'Process', text: 'Clean missing values and standardize units.' },
  { step: '04', icon: BarChart3, title: 'Analyze', text: 'Spot trends, rainfall shifts, and anomalies.' },
  { step: '05', icon: LineChart, title: 'Visualize', text: 'Share findings in the Dashboard and Alerts.' },
]

const workingToday = [
  'React interface with preview mode (no backend required)',
  'Flask JSON API with session login and role checks',
  'MongoDB reads for dashboard and alerts, writes for feedback',
]

const plannedNext = [
  'Automated climate data ingestion pipeline',
  'Rule-based alert generation from real readings',
  'Long-term predictions and server deployment',
]

export default function AboutSection() {
  return (
    <section className="wrap center page-section" id="about">
      <span className="pill dot">About EarthScape</span>
      <h2>Making Climate Data Easy to Understand</h2>
      <p className="section-lead">
        EarthScape Climate Agency is an open-source initiative designed to turn climate records into clear, readable insights.
      </p>

      <div className="highlight-grid">
        {highlights.map((item) => (
          <div className="card highlight-card" key={item.label}>
            <small>{item.label}</small>
            <h3>{item.value}</h3>
            <p>{item.detail}</p>
          </div>
        ))}
      </div>

      <div className="pipeline-wrap">
        <h3 className="subhead">Planned Data Flow</h3>
        <ol className="pipeline-grid">
          {pipeline.map(({ step, icon: Icon, title, text }) => (
            <li className="card pipeline-step" key={step}>
              <div className="pipeline-top">
                <span className="step-num">{step}</span>
                <span className="icon-box small"><Icon size={18} /></span>
              </div>
              <h4>{title}</h4>
              <p>{text}</p>
            </li>
          ))}
        </ol>
      </div>

      <div className="status-grid">
        <div className="card status-card">
          <div className="status-head">
            <CheckCircle2 size={20} />
            <h3>Working Today</h3>
          </div>
          <ul>
            {workingToday.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </div>
        <div className="card status-card">
          <div className="status-head">
            <Clock size={20} />
            <h3>Planned Next</h3>
          </div>
          <ul>
            {plannedNext.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </div>
      </div>
    </section>
  )
}
