export default function Defences({ layers, off, disabled, onToggle }) {
  return (
    <section id="defences" className="guard bg-ink text-white py-[clamp(40px,6vw,72px)]">
      <div className="in">
        <h2>Six defences stand between you and the code</h2>
        <p className="mt-2.5 max-w-[60ch] text-lilac">
          Switch off any of the four and ask again. Two stay on, because switching them off would be the attack.
        </p>
        <div className="mt-6 grid gap-x-12 md:grid-cols-2">
          {layers.map((layer) => (
            <div key={layer.id} className="row">
              <div>
                <h3 className="text-[20px] font-bold leading-tight">{layer.name}</h3>
                <p className="text-[16px] text-lilac">{layer.stops}</p>
              </div>
              {layer.switchable ? (
                <button
                  type="button" role="switch" className="switch" aria-label={layer.name}
                  aria-checked={!off.includes(layer.id)} disabled={disabled}
                  onClick={() => onToggle(layer.id)}
                >
                  {off.includes(layer.id) ? 'Off' : 'On'}
                </button>
              ) : (
                <span className="flex-none text-[15px] text-lilac" title={layer.why_not}>Always on</span>
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
