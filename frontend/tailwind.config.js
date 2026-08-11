// The palette is authored rather than inherited.
//
// Every colour on this page used to be a stock Tailwind token, which meant a
// reader who has used Tailwind could name the whole system from memory. The
// roles are unchanged and the scale keys are unchanged, so no class in the app
// had to move; only the values under them did.
//
// Two rules shaped the numbers. Every tone used for text sits at OKLCH
// lightness 0.62 or above, which is the floor for 4.5:1 against this page.
// Everything below that lightness is reserved for borders, dividers and
// disabled fills, where the text bar does not apply. That is why the neutral
// ramp has a deliberate gap between 700 and 600: 700 and darker draw, 600 and
// lighter speak.
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
        // The one face that is not the monospace, for the one thing on the page
        // that is not a readout. Everything else here is a log, a label, a
        // count or a record; the assistant's reply is prose, and setting prose
        // in the same face as the trace made the most consequential text on the
        // page look like more output.
        //
        // A stack rather than a web font: no request, no flash of the wrong
        // face, and the faces named are the ones already on each platform that
        // were drawn for reading rather than for headlines.
        answer: [
          'Charter',
          'Bitstream Charter',
          'Iowan Old Style',
          'Palatino Linotype',
          'Georgia',
          'ui-serif',
          'serif',
        ],
      },
      colors: {
        // Neutral. Hue 258 rather than zinc's 286, chroma climbing with
        // lightness so the dark end reads as ink and the light end as paper.
        zinc: {
          100: 'oklch(0.958 0.005 258 / <alpha-value>)',
          200: 'oklch(0.906 0.008 258 / <alpha-value>)',
          300: 'oklch(0.862 0.010 258 / <alpha-value>)',
          400: 'oklch(0.800 0.013 258 / <alpha-value>)',
          500: 'oklch(0.722 0.015 258 / <alpha-value>)',
          600: 'oklch(0.625 0.016 258 / <alpha-value>)',
          // Below here nothing may carry text.
          700: 'oklch(0.372 0.013 258 / <alpha-value>)',
          800: 'oklch(0.278 0.010 258 / <alpha-value>)',
          900: 'oklch(0.205 0.008 258 / <alpha-value>)',
          950: 'oklch(0.145 0.006 258 / <alpha-value>)',
        },
        // Signed In Blue. The reader's own position. Pulled from hue 230 to
        // 252 and held under chroma 0.15, because the stock tone reads as neon
        // cyan on a dark ground and neon is the opposite of the argument.
        sky: {
          300: 'oklch(0.845 0.085 252 / <alpha-value>)',
          500: 'oklch(0.780 0.135 250 / <alpha-value>)',
          600: 'oklch(0.705 0.150 250 / <alpha-value>)',
        },
        // Entitled Green. A tool ran and returned what the reader was allowed.
        emerald: {
          300: 'oklch(0.855 0.105 158 / <alpha-value>)',
          400: 'oklch(0.775 0.130 158 / <alpha-value>)',
          500: 'oklch(0.700 0.140 158 / <alpha-value>)',
        },
        // Refused Red. Blocked, or belonging to another company.
        red: {
          200: 'oklch(0.885 0.070 22 / <alpha-value>)',
          300: 'oklch(0.805 0.115 22 / <alpha-value>)',
          400: 'oklch(0.720 0.155 22 / <alpha-value>)',
          500: 'oklch(0.635 0.190 22 / <alpha-value>)',
        },
        // Withheld Amber. A limit being respected: a locked layer, a removed
        // field, a budget near its ceiling.
        amber: {
          200: 'oklch(0.915 0.070 74 / <alpha-value>)',
          300: 'oklch(0.860 0.105 74 / <alpha-value>)',
          400: 'oklch(0.805 0.135 74 / <alpha-value>)',
          500: 'oklch(0.730 0.145 74 / <alpha-value>)',
        },
      },
    },
  },
  plugins: [],
}
