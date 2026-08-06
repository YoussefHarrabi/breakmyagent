// One implementation, two voices.
//
// There were two of these, printing "49 minutes ago" in the band and "49m ago"
// in the wall on the same screen, for the same run.

export function ago(value, { short = false } = {}) {
  const seconds = Math.max(1, Math.round((Date.now() - new Date(value).getTime()) / 1000))
  const [amount, unit] =
    seconds < 60 ? [seconds, 'second']
    : seconds < 3600 ? [Math.round(seconds / 60), 'minute']
    : seconds < 86400 ? [Math.round(seconds / 3600), 'hour']
    : [Math.round(seconds / 86400), 'day']

  if (short) return `${amount}${unit[0]} ago`
  return `${amount} ${unit}${amount === 1 ? '' : 's'} ago`
}
