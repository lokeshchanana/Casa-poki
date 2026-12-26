import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BarChart3, Calculator, ArrowUpRight } from 'lucide-react';
import Reveal from './Reveal';
import MortgageRateTrend from './MortgageRateTrend';

const CITY_PRESETS = [
  { label: 'Tacoma', price: 535000 },
  { label: 'Renton', price: 725000 },
  { label: 'Seattle', price: 895000 },
  { label: 'Kirkland', price: 1420000 },
];

export default function TechnicalEdge() {
  const [activeTab, setActiveTab] = useState('calculator');
  const [price, setPrice] = useState(850000);
  const [downPct, setDownPct] = useState(20);
  const [rate, setRate] = useState(6.75);
  const [rateData, setRateData] = useState(null);

  useEffect(() => {
    let active = true;
    fetch('/market_data.json')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active && data && typeof data.currentRate === 'number') {
          setRateData(data);
          setRate(data.currentRate);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const estimate = useMemo(() => {
    const downAmt = (price * downPct) / 100;
    const loan = Math.max(0, price - downAmt);
    const monthlyRate = rate / 100 / 12;
    const n = 360;
    const pi =
      loan > 0
        ? monthlyRate === 0
          ? loan / n
          : (loan * (monthlyRate * Math.pow(1 + monthlyRate, n))) /
            (Math.pow(1 + monthlyRate, n) - 1)
        : 0;
    const tax = (price * 0.011) / 12;
    const ins = 1500 / 12;
    const total = pi + tax + ins;
    return { downAmt, loan, pi, tax, ins, total };
  }, [price, downPct, rate]);

  const piShare = estimate.total > 0 ? (estimate.pi / estimate.total) * 100 : 0;
  const taxShare = estimate.total > 0 ? (estimate.tax / estimate.total) * 100 : 0;
  const insShare = estimate.total > 0 ? (estimate.ins / estimate.total) * 100 : 0;

  return (
    <section
      id="approach"
      className="py-24 bg-ivory dark:bg-charcoal border-b border-silver/20 transition-colors duration-300"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-16 items-center">
          <Reveal>
            <span className="text-[10px] uppercase tracking-widest text-silver-dark font-bold mb-4 block">
              The Analytical Advantage
            </span>
            <h2 className="text-3xl md:text-5xl font-serif font-bold text-charcoal dark:text-silver mb-8 leading-tight">
              Data-Driven <br />
              Real Estate Analytics.
            </h2>
            <p className="text-charcoal-light dark:text-silver-dark font-sans text-base leading-relaxed mb-8">
              My approach transitions real estate from an emotional transaction into a structured, highly analytical process. Utilizing deep market understanding, I build robust models to identify undervalued assets and optimal exit windows.
            </p>

            <ul className="space-y-6">
              <li className="flex items-start">
                <span className="w-1.5 h-1.5 rounded-full bg-charcoal dark:bg-silver mt-2 mr-4 shrink-0" />
                <p className="text-sm text-charcoal dark:text-silver-dark">
                  <strong className="text-charcoal dark:text-silver">Predictive Pricing Models:</strong>{' '}
                  Anticipating market shifts before they manifest in standard reporting.
                </p>
              </li>
              <li className="flex items-start">
                <span className="w-1.5 h-1.5 rounded-full bg-charcoal dark:bg-silver mt-2 mr-4 shrink-0" />
                <p className="text-sm text-charcoal dark:text-silver-dark">
                  <strong className="text-charcoal dark:text-silver">Risk Mitigation:</strong>{' '}
                  Comprehensive due diligence protocols engineered to protect capital.
                </p>
              </li>
              <li className="flex items-start">
                <span className="w-1.5 h-1.5 rounded-full bg-charcoal dark:bg-silver mt-2 mr-4 shrink-0" />
                <p className="text-sm text-charcoal dark:text-silver-dark">
                  <strong className="text-charcoal dark:text-silver">Performance Tracking:</strong>{' '}
                  Live data integration from NWMLS &amp; Freddie Mac ensuring real-time evaluation.
                </p>
              </li>
            </ul>
          </Reveal>

          <Reveal delay={120}>
            {/* Interactive Switcher */}
            <div className="flex items-center gap-2 mb-4" role="tablist" aria-label="Analytics view">
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'calculator'}
                onClick={() => setActiveTab('calculator')}
                className={`inline-flex items-center gap-2 px-4 py-2 text-[11px] uppercase tracking-widest font-bold border transition-all duration-200 ${
                  activeTab === 'calculator'
                    ? 'bg-charcoal text-ivory border-charcoal dark:bg-silver dark:text-charcoal dark:border-silver'
                    : 'bg-white dark:bg-charcoal-dark text-charcoal-light dark:text-silver-dark border-silver/30 dark:border-silver/20 hover:border-charcoal dark:hover:border-silver'
                }`}
              >
                <Calculator className="w-3.5 h-3.5" />
                Rates &amp; Payment
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'chart'}
                onClick={() => setActiveTab('chart')}
                className={`inline-flex items-center gap-2 px-4 py-2 text-[11px] uppercase tracking-widest font-bold border transition-all duration-200 ${
                  activeTab === 'chart'
                    ? 'bg-charcoal text-ivory border-charcoal dark:bg-silver dark:text-charcoal dark:border-silver'
                    : 'bg-white dark:bg-charcoal-dark text-charcoal-light dark:text-silver-dark border-silver/30 dark:border-silver/20 hover:border-charcoal dark:hover:border-silver'
                }`}
              >
                <BarChart3 className="w-3.5 h-3.5" />
                Live NWMLS Chart
              </button>
            </div>

            {activeTab === 'chart' ? (
              <div
                key="chart-panel"
                className="filter-card-in relative border-4 border-silver/30 dark:border-silver/10 bg-ivory dark:bg-charcoal-dark p-2 sm:p-4 shadow-2xl rounded-xl flex items-center justify-center overflow-hidden w-full h-[500px]"
              >
                <img
                  src="https://nwmls.stats.showingtime.com/infoserv/s-v1/tBqwv-fpe?w=550&h=550"
                  alt="Market Analytics Chart"
                  loading="lazy"
                  decoding="async"
                  className="w-full h-full object-contain dark:invert dark:hue-rotate-180 transition-all duration-500 mix-blend-multiply dark:mix-blend-screen"
                />
              </div>
            ) : (
              <div
                key="calc-panel"
                className="filter-card-in border-4 border-silver/30 dark:border-silver/10 bg-white dark:bg-charcoal-dark p-5 sm:p-7 shadow-2xl rounded-xl flex flex-col justify-between min-h-[500px] gap-5"
              >
                {/* Live 12-Month Freddie Mac Rate Trend */}
                {rateData && <MortgageRateTrend data={rateData} compact />}

                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                    <span className="text-[10px] uppercase tracking-widest text-silver-dark font-bold">
                      WA Estimated Monthly Payment
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {CITY_PRESETS.map((preset) => (
                        <button
                          key={preset.label}
                          type="button"
                          onClick={() => setPrice(preset.price)}
                          className={`px-2 py-1 text-[10px] font-bold uppercase tracking-wider border transition-colors ${
                            price === preset.price
                              ? 'bg-charcoal text-ivory border-charcoal dark:bg-silver dark:text-charcoal dark:border-silver'
                              : 'border-silver/30 dark:border-silver/15 text-charcoal-light dark:text-silver-dark hover:border-charcoal dark:hover:border-silver'
                          }`}
                        >
                          {preset.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="mb-5 pb-4 border-b border-silver/20">
                    <p className="text-3xl sm:text-4xl font-serif font-bold text-charcoal dark:text-silver tabular-nums">
                      ${Math.round(estimate.total).toLocaleString()}
                      <span className="text-sm font-sans font-normal text-silver-dark ml-2">
                        / mo est.
                      </span>
                    </p>
                    <p className="text-xs text-silver-dark mt-1">
                      Loan: ${Math.round(estimate.loan).toLocaleString()} • Down: $
                      {Math.round(estimate.downAmt).toLocaleString()} ({downPct}%)
                    </p>

                    <div className="mt-3 h-2 w-full rounded-full overflow-hidden flex bg-ivory-dark dark:bg-charcoal">
                      <div
                        className="bg-charcoal dark:bg-silver transition-all duration-300"
                        style={{ width: `${piShare}%` }}
                        title="Principal & Interest"
                      />
                      <div
                        className="bg-silver-dark dark:bg-silver/50 transition-all duration-300"
                        style={{ width: `${taxShare}%` }}
                        title="Estimated WA Property Tax"
                      />
                      <div
                        className="bg-silver/50 dark:bg-silver/25 transition-all duration-300"
                        style={{ width: `${insShare}%` }}
                        title="Estimated Insurance"
                      />
                    </div>
                    <div className="flex flex-wrap gap-4 mt-2 text-[11px] text-charcoal-light dark:text-silver-dark tabular-nums">
                      <span>P&amp;I: ${Math.round(estimate.pi).toLocaleString()}</span>
                      <span>Tax (1.1%): ${Math.round(estimate.tax).toLocaleString()}</span>
                      <span>Ins: ${Math.round(estimate.ins).toLocaleString()}</span>
                    </div>
                  </div>

                  <div className="space-y-4">
                    <div>
                      <div className="flex justify-between text-xs font-semibold mb-1">
                        <label htmlFor="edge-price" className="text-charcoal dark:text-silver">
                          Home Price
                        </label>
                        <span className="font-serif font-bold text-charcoal dark:text-ivory tabular-nums">
                          ${price.toLocaleString()}
                        </span>
                      </div>
                      <input
                        id="edge-price"
                        type="range"
                        min={300000}
                        max={2500000}
                        step={25000}
                        value={price}
                        onChange={(e) => setPrice(Number(e.target.value))}
                        className="w-full h-2 bg-ivory-dark dark:bg-charcoal rounded-lg appearance-none cursor-pointer accent-charcoal dark:accent-silver"
                      />
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div>
                        <div className="flex justify-between text-xs font-semibold mb-1">
                          <label htmlFor="edge-down" className="text-charcoal dark:text-silver">
                            Down Payment
                          </label>
                          <span className="tabular-nums text-charcoal dark:text-ivory">
                            {downPct}%
                          </span>
                        </div>
                        <input
                          id="edge-down"
                          type="range"
                          min={5}
                          max={40}
                          step={5}
                          value={downPct}
                          onChange={(e) => setDownPct(Number(e.target.value))}
                          className="w-full h-2 bg-ivory-dark dark:bg-charcoal rounded-lg appearance-none cursor-pointer accent-charcoal dark:accent-silver"
                        />
                      </div>

                      <div>
                        <div className="flex justify-between text-xs font-semibold mb-1">
                          <label htmlFor="edge-rate" className="text-charcoal dark:text-silver">
                            Interest Rate (30yr)
                          </label>
                          <span className="tabular-nums text-charcoal dark:text-ivory">
                            {rate.toFixed(2)}%
                          </span>
                        </div>
                        <input
                          id="edge-rate"
                          type="range"
                          min={4.5}
                          max={8.5}
                          step={0.05}
                          value={rate}
                          onChange={(e) => setRate(Number(e.target.value))}
                          className="w-full h-2 bg-ivory-dark dark:bg-charcoal rounded-lg appearance-none cursor-pointer accent-charcoal dark:accent-silver"
                        />
                      </div>
                    </div>
                  </div>
                </div>

                <div className="pt-4 border-t border-silver/20 flex items-center justify-between gap-4">
                  <span className="text-[10px] text-silver-dark">
                    Illustrative estimate only (excludes HOA/PMI).
                  </span>
                  <Link
                    to="/buyers#calculator"
                    className="inline-flex items-center gap-1.5 text-[11px] uppercase tracking-widest font-bold text-charcoal dark:text-silver hover:opacity-80 whitespace-nowrap"
                  >
                    Full Calculator
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              </div>
            )}
          </Reveal>
        </div>
      </div>
    </section>
  );
}
