import { CloudRain, Thermometer, TriangleAlert, Waves, Wind } from 'lucide-react'
import { Link } from 'react-router-dom'
import AboutSection from '../components/AboutSection'
import FeaturesSection from '../components/FeaturesSection'
import HeroCards from '../components/HeroCards'
import OverviewSection from '../components/OverviewSection'

const indicators = [
  { icon: Thermometer, name: 'Temperature' }, { icon: CloudRain, name: 'Rainfall' },
  { icon: Wind, name: 'Wind' }, { icon: Waves, name: 'Sea level' }, { icon: TriangleAlert, name: 'Anomalies' },
]

// Repeat enough items so each half is wider than even a 5K ultrawide monitor
const stripItems = Array.from({ length: 6 }, () => indicators).flat()

function StripGroup({ hidden = false }: { hidden?: boolean }) {
  return (
    <div className="strip-group" aria-hidden={hidden || undefined}>
      {stripItems.map(({ icon: Icon, name }, i) => (
        <span key={i}><Icon /> {name}</span>
      ))}
    </div>
  )
}

export default function Landing() {
  return (
    <>
      <div className="hero">
        <header className="wrap center">
          <span className="pill dot">Climate insights, one place</span>
          <h1>Understand Our Planet.<br />Make Better Climate Decisions.</h1>
          <p>Explore climate indicators and monitor environmental patterns in one place.</p>
          <Link className="btn light" to="/features">Learn more</Link>
        </header>
        <HeroCards />
        <div className="strip">
          <div className="strip-track">
            <StripGroup />
            <StripGroup hidden />
          </div>
        </div>
      </div>

      <FeaturesSection />
      <OverviewSection />
      <AboutSection />
    </>
  )
}
