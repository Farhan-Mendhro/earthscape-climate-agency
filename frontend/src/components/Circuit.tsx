// Decorative circuit lines on one side of the hero
export default function Circuit({ side }: { side: 'left' | 'right' }) {
  return (
    <svg className={`circuit ${side}`} viewBox="0 0 800 900" aria-hidden="true">
      <path d="M0 330 330 0M260 90 380 210 300 290M330 90 470 230 660 40M0 900 390 510V240H540L760 20M390 510 450 450 560 560 310 810M625 260V650M640 690 750 580M690 900V560H768V310" />
      {[[625, 215], [768, 265]].map(([x, y]) => (
        <g key={x}><circle cx={x} cy={y} r="30" /><circle cx={x} cy={y} r="12" /></g>
      ))}
    </svg>
  )
}
