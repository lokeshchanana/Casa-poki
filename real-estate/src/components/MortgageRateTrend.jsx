import React, { useMemo, useState } from 'react';

const formatShortDate = (iso) => {
  if (!iso) return '';
  const parts = iso.split('-');
  if (parts.length !== 3) return iso;
  const d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
};

const formatAxisDate = (iso) => {
  if (!iso) return '';
  const parts = iso.split('-');
  if (parts.length !== 3) return iso;
  const d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
  return d.toLocaleDateString('en-US', { month: 'short', year: '2-digit' });
};

/**
 * Lightweight pure-SVG 52-week mortgage rate trend chart.
 * Zero external charting libraries, monochrome editorial palette.
 */
export default function MortgageRateTrend({ data, compact = false }) {
  const [hoverIdx, setHoverIdx] = useState(null);

  const history = data?.history || [];
  const width = 560;
  const height = compact ? 110 : 140;
  const padX = 12;
  const padTop = 16;
  const padBottom = 22;

  const chart = useMemo(() => {
    if (history.length < 2) return null;
    const rates = history.map((p) => p.rate);
    const minRaw = Math.min(...rates);
    const maxRaw = Math.max(...rates);
    const spread = Math.max(0.2, maxRaw - minRaw);
    const minVal = minRaw - spread * 0.15;
    const maxVal = maxRaw + spread * 0.15;

    const innerW = width - padX * 2;
    const innerH = height - padTop - padBottom;

    const pts = history.map((p, i) => {
      const x = padX + (i / (history.length - 1)) * innerW;
      const y = padTop + ((maxVal - p.rate) / (maxVal - minVal)) * innerH;
      return { ...p, x, y };
    });

    const linePath = pts
      .map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`)
      .join(' ');
    const areaPath = `${linePath} L${pts[pts.length - 1].x.toFixed(1)},${(height - padBottom).toFixed(1)} L${pts[0].x.toFixed(1)},${(height - padBottom).toFixed(1)} Z`;

    return { pts, linePath, areaPath, last: pts[pts.length - 1], first: pts[0] };
  }, [history, height]);

  if (!data || !chart) return null;

  const activePoint = hoverIdx !== null ? chart.pts[hoverIdx] : chart.last;
  const yearChange = Number(data.yearChange ?? 0);
  const yearChangeLabel = `${yearChange > 0 ? '+' : ''}${yearChange.toFixed(2)}%`;

  const handlePointerMove = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    if (!rect.width) return;
    const relX = ((e.clientX - rect.left) / rect.width) * width;
    const ratio = Math.min(1, Math.max(0, (relX - padX) / (width - padX * 2)));
    const idx = Math.round(ratio * (chart.pts.length - 1));
    setHoverIdx(idx);
  };

  return (
    <div className="bg-ivory dark:bg-charcoal border border-silver/30 dark:border-silver/15 p-4 rounded-lg">
      <div className="flex flex-wrap items-baseline justify-between gap-2 mb-2">
        <div>
          <span className="text-[10px] uppercase tracking-widest text-silver-dark font-bold block">
            30-Yr Fixed • 12-Month Trend
          </span>
          <div className="flex items-baseline gap-2.5 mt-0.5 tabular-nums">
            <span className="text-xl font-serif font-bold text-charcoal dark:text-silver">
              {activePoint.rate.toFixed(2)}%
            </span>
            <span className="text-[11px] text-silver-dark">
              {formatShortDate(activePoint.date)}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-3 text-[10px] text-charcoal-light dark:text-silver-dark tabular-nums">
          <span>
            Low <strong className="text-charcoal dark:text-silver">{Number(data.low52w).toFixed(2)}%</strong>
          </span>
          <span>
            High <strong className="text-charcoal dark:text-silver">{Number(data.high52w).toFixed(2)}%</strong>
          </span>
          <span className="border-l border-silver/30 pl-3">
            1Y <strong className="text-charcoal dark:text-silver">{yearChangeLabel}</strong>
          </span>
        </div>
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto text-charcoal dark:text-silver overflow-visible cursor-crosshair select-none touch-none"
        role="img"
        aria-label={`52-week 30-year fixed mortgage rate trend, currently ${data.currentRate}% as of ${data.asOfDate}`}
        onPointerMove={handlePointerMove}
        onPointerLeave={() => setHoverIdx(null)}
      >
        <defs>
          <linearGradient id={`rateArea-${compact ? 'c' : 'f'}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="currentColor" stopOpacity="0.16" />
            <stop offset="100%" stopColor="currentColor" stopOpacity="0.01" />
          </linearGradient>
        </defs>

        {/* Subtle baseline */}
        <line
          x1={padX}
          y1={height - padBottom}
          x2={width - padX}
          y2={height - padBottom}
          stroke="currentColor"
          strokeOpacity="0.12"
          strokeWidth="1"
        />

        {/* Soft area fill */}
        <path d={chart.areaPath} fill={`url(#rateArea-${compact ? 'c' : 'f'})`} />

        {/* Trend line */}
        <path
          d={chart.linePath}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinejoin="round"
          strokeLinecap="round"
        />

        {/* Hover guide line */}
        {hoverIdx !== null && (
          <line
            x1={activePoint.x}
            y1={padTop}
            x2={activePoint.x}
            y2={height - padBottom}
            stroke="currentColor"
            strokeOpacity="0.28"
            strokeWidth="1"
            strokeDasharray="3 3"
          />
        )}

        {/* Active point dot */}
        <circle
          cx={activePoint.x}
          cy={activePoint.y}
          r="4"
          className="fill-ivory dark:fill-charcoal stroke-charcoal dark:stroke-silver"
          strokeWidth="2"
        />

        {/* Minimal start/end axis labels */}
        <text
          x={padX}
          y={height - 4}
          fontSize="10"
          fill="currentColor"
          fillOpacity="0.55"
          className="font-sans"
        >
          {formatAxisDate(chart.first.date)}
        </text>
        <text
          x={width - padX}
          y={height - 4}
          fontSize="10"
          textAnchor="end"
          fill="currentColor"
          fillOpacity="0.55"
          className="font-sans"
        >
          {formatAxisDate(chart.last.date)}
        </text>
      </svg>

      <p className="text-[10px] text-silver-dark mt-1">
        Source: Freddie Mac PMMS (weekly) • Hover to inspect rates
      </p>
    </div>
  );
}
