import React, { useState, useMemo, useEffect } from 'react';
import { Sparkles } from 'lucide-react';
import MortgageRateTrend from './MortgageRateTrend';

export default function MortgageCalculator() {
  const [homePrice, setHomePrice] = useState(850000);
  const [downPaymentPercent, setDownPaymentPercent] = useState(20);
  const [interestRate, setInterestRate] = useState(6.75);
  const [loanTermYears, setLoanTermYears] = useState(30);
  const [propertyTaxRate, setPropertyTaxRate] = useState(1.1);
  const [annualInsurance, setAnnualInsurance] = useState(1500);
  const [monthlyHoa, setMonthlyHoa] = useState(0);
  const [rateData, setRateData] = useState(null);

  useEffect(() => {
    let active = true;
    fetch('/market_data.json')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active && data && typeof data.currentRate === 'number') {
          setRateData(data);
          setInterestRate(data.currentRate);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const downPaymentAmount = useMemo(() => (homePrice * downPaymentPercent) / 100, [homePrice, downPaymentPercent]);
  const loanAmount = useMemo(() => homePrice - downPaymentAmount, [homePrice, downPaymentAmount]);

  const monthlyPrincipalAndInterest = useMemo(() => {
    if (loanAmount <= 0) return 0;
    const monthlyRate = interestRate / 100 / 12;
    const totalPayments = loanTermYears * 12;
    if (monthlyRate === 0) return loanAmount / totalPayments;

    return (
      (loanAmount * (monthlyRate * Math.pow(1 + monthlyRate, totalPayments))) /
      (Math.pow(1 + monthlyRate, totalPayments) - 1)
    );
  }, [loanAmount, interestRate, loanTermYears]);

  const monthlyPropertyTax = useMemo(() => (homePrice * (propertyTaxRate / 100)) / 12, [homePrice, propertyTaxRate]);
  const monthlyInsurance = useMemo(() => annualInsurance / 12, [annualInsurance]);

  const totalMonthlyPayment = useMemo(() => {
    return monthlyPrincipalAndInterest + monthlyPropertyTax + monthlyInsurance + Number(monthlyHoa);
  }, [monthlyPrincipalAndInterest, monthlyPropertyTax, monthlyInsurance, monthlyHoa]);

  const piPercent = (monthlyPrincipalAndInterest / totalMonthlyPayment) * 100 || 0;
  const taxPercent = (monthlyPropertyTax / totalMonthlyPayment) * 100 || 0;
  const insPercent = (monthlyInsurance / totalMonthlyPayment) * 100 || 0;
  const hoaPercent = (Number(monthlyHoa) / totalMonthlyPayment) * 100 || 0;

  return (
    <section id="calculator" className="py-24 bg-ivory dark:bg-charcoal-dark border-t border-silver/20 transition-colors duration-300 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">

        {/* Section Title */}
        <div className="text-center max-w-3xl mx-auto mb-16 space-y-4">
          <div className="inline-flex items-center gap-2 bg-white dark:bg-charcoal border border-silver/30 dark:border-silver/20 px-4 py-1.5 text-charcoal dark:text-silver text-[11px] font-bold uppercase tracking-widest">
            <Sparkles className="w-3.5 h-3.5" /> Washington Financial Planning Tool
          </div>
          <h2 className="text-3xl sm:text-5xl font-serif font-bold text-charcoal dark:text-silver tracking-tight">
            Mortgage &amp; Housing Payment Calculator
          </h2>
          <p className="text-charcoal-light dark:text-silver-dark text-base sm:text-lg">
            Estimate your complete monthly housing payment including principal, interest, Washington State property taxes, insurance, and HOA dues.
          </p>
        </div>

        {rateData && (
          <div className="max-w-3xl mx-auto mb-10">
            <MortgageRateTrend data={rateData} />
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">

          {/* Controls Column */}
          <div className="lg:col-span-7 bg-white dark:bg-charcoal p-6 sm:p-9 border border-silver/30 dark:border-silver/20 border-l-4 border-l-charcoal dark:border-l-silver space-y-6">

            {/* Home Price Input */}
            <div className="space-y-2">
              <div className="flex justify-between items-center text-sm font-semibold">
                <label className="text-charcoal dark:text-silver">Home Purchase Price</label>
                <span className="text-charcoal dark:text-ivory font-serif font-bold text-xl">${homePrice.toLocaleString()}</span>
              </div>
              <input
                type="range"
                min={200000}
                max={3000000}
                step={10000}
                value={homePrice}
                onChange={(e) => setHomePrice(Number(e.target.value))}
                className="w-full h-2 bg-ivory-dark dark:bg-charcoal-light rounded-lg appearance-none cursor-pointer accent-charcoal dark:accent-silver"
              />
              <div className="flex justify-between text-[11px] text-silver-dark font-medium">
                <span>$200k</span>
                <span>$1.5M</span>
                <span>$3.0M+</span>
              </div>
            </div>

            {/* Down Payment & Interest Rate */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">

              <div className="space-y-2">
                <label className="text-xs font-bold uppercase tracking-wider text-charcoal dark:text-silver block">Down Payment</label>
                <div className="relative flex items-center">
                  <input
                    type="number"
                    value={downPaymentPercent}
                    onChange={(e) => setDownPaymentPercent(Math.max(0, Math.min(100, Number(e.target.value))))}
                    className="w-full bg-ivory dark:bg-charcoal-dark border border-silver/40 dark:border-silver/25 px-4 py-3 text-charcoal dark:text-ivory font-bold focus:outline-none focus:border-charcoal dark:focus:border-silver text-sm"
                  />
                  <span className="absolute right-3 text-silver-dark font-bold">%</span>
                </div>
                <p className="text-xs text-charcoal-light dark:text-silver-dark">
                  Down Payment Amount: <strong className="text-charcoal dark:text-ivory">${Math.round(downPaymentAmount).toLocaleString()}</strong>
                </p>
              </div>

              <div className="space-y-2">
                <label className="text-xs font-bold uppercase tracking-wider text-charcoal dark:text-silver block">Interest Rate</label>
                <div className="relative flex items-center">
                  <input
                    type="number"
                    step="0.125"
                    value={interestRate}
                    onChange={(e) => setInterestRate(Number(e.target.value))}
                    className="w-full bg-ivory dark:bg-charcoal-dark border border-silver/40 dark:border-silver/25 px-4 py-3 text-charcoal dark:text-ivory font-bold focus:outline-none focus:border-charcoal dark:focus:border-silver text-sm"
                  />
                  <span className="absolute right-3 text-silver-dark font-bold">%</span>
                </div>
                <p className="text-xs text-charcoal-light dark:text-silver-dark">Current avg 30-year fixed rate</p>
              </div>

            </div>

            {/* Loan Term & Tax Rate */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">

              <div className="space-y-2">
                <label className="text-xs font-bold uppercase tracking-wider text-charcoal dark:text-silver block">Loan Term</label>
                <select
                  value={loanTermYears}
                  onChange={(e) => setLoanTermYears(Number(e.target.value))}
                  className="w-full bg-ivory dark:bg-charcoal-dark border border-silver/40 dark:border-silver/25 px-4 py-3 text-charcoal dark:text-ivory font-bold focus:outline-none focus:border-charcoal dark:focus:border-silver text-sm cursor-pointer"
                >
                  <option value={30}>30 Years Fixed</option>
                  <option value={20}>20 Years Fixed</option>
                  <option value={15}>15 Years Fixed</option>
                </select>
              </div>

              <div className="space-y-2">
                <label className="text-xs font-bold uppercase tracking-wider text-charcoal dark:text-silver block">WA Property Tax Rate</label>
                <div className="relative flex items-center">
                  <input
                    type="number"
                    step="0.05"
                    value={propertyTaxRate}
                    onChange={(e) => setPropertyTaxRate(Number(e.target.value))}
                    className="w-full bg-ivory dark:bg-charcoal-dark border border-silver/40 dark:border-silver/25 px-4 py-3 text-charcoal dark:text-ivory font-bold focus:outline-none focus:border-charcoal dark:focus:border-silver text-sm"
                  />
                  <span className="absolute right-3 text-silver-dark font-bold">%</span>
                </div>
                <p className="text-xs text-charcoal-light dark:text-silver-dark">King &amp; Snohomish avg (~1.0–1.2%)</p>
              </div>

            </div>

            {/* Insurance & HOA */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">

              <div className="space-y-2">
                <label className="text-xs font-bold uppercase tracking-wider text-charcoal dark:text-silver block">Home Insurance ($/yr)</label>
                <input
                  type="number"
                  step="100"
                  value={annualInsurance}
                  onChange={(e) => setAnnualInsurance(Number(e.target.value))}
                  className="w-full bg-ivory dark:bg-charcoal-dark border border-silver/40 dark:border-silver/25 px-4 py-3 text-charcoal dark:text-ivory font-bold focus:outline-none focus:border-charcoal dark:focus:border-silver text-sm"
                />
              </div>

              <div className="space-y-2">
                <label className="text-xs font-bold uppercase tracking-wider text-charcoal dark:text-silver block">Monthly HOA Dues ($/mo)</label>
                <input
                  type="number"
                  step="25"
                  value={monthlyHoa}
                  onChange={(e) => setMonthlyHoa(Number(e.target.value))}
                  className="w-full bg-ivory dark:bg-charcoal-dark border border-silver/40 dark:border-silver/25 px-4 py-3 text-charcoal dark:text-ivory font-bold focus:outline-none focus:border-charcoal dark:focus:border-silver text-sm"
                />
              </div>

            </div>

          </div>

          {/* Results Column */}
          <div className="lg:col-span-5 bg-white dark:bg-charcoal p-6 sm:p-9 border border-silver/30 dark:border-silver/20 space-y-6 relative overflow-hidden">

            <div className="text-center pb-4 border-b border-silver/20">
              <p className="text-[11px] uppercase font-bold text-silver-dark tracking-widest">Estimated Total Payment</p>
              <h3 className="text-4xl sm:text-5xl font-serif font-bold text-charcoal dark:text-ivory mt-1">
                ${Math.round(totalMonthlyPayment).toLocaleString()}<span className="text-base font-sans font-normal text-silver-dark">/mo</span>
              </h3>
              <p className="text-xs text-charcoal-light dark:text-silver-dark mt-2">
                Total Loan Amount: <strong className="text-charcoal dark:text-ivory">${loanAmount.toLocaleString()}</strong>
              </p>
            </div>

            {/* Stacked Payment Breakdown Bar */}
            <div className="space-y-2">
              <p className="text-[11px] font-bold uppercase tracking-widest text-silver-dark">Payment Breakdown Visual</p>
              <div className="w-full h-3.5 bg-ivory-dark dark:bg-charcoal-dark overflow-hidden flex border border-silver/20">
                <div style={{ width: `${piPercent}%` }} className="bg-charcoal dark:bg-ivory transition-all duration-500" title="Principal & Interest"></div>
                <div style={{ width: `${taxPercent}%` }} className="bg-charcoal-light dark:bg-silver transition-all duration-500" title="Property Taxes"></div>
                <div style={{ width: `${insPercent}%` }} className="bg-silver-dark transition-all duration-500" title="Home Insurance"></div>
                <div style={{ width: `${hoaPercent}%` }} className="bg-silver transition-all duration-500" title="HOA Dues"></div>
              </div>
            </div>

            {/* Detailed List */}
            <div className="space-y-3 pt-2">

              <div className="flex items-center justify-between p-3.5 bg-ivory dark:bg-charcoal-dark border border-silver/25">
                <div className="flex items-center gap-2.5">
                  <span className="w-3 h-3 bg-charcoal dark:bg-ivory"></span>
                  <span className="text-sm font-semibold text-charcoal dark:text-silver">Principal &amp; Interest</span>
                </div>
                <span className="text-sm font-bold text-charcoal dark:text-ivory">${Math.round(monthlyPrincipalAndInterest).toLocaleString()}</span>
              </div>

              <div className="flex items-center justify-between p-3.5 bg-ivory dark:bg-charcoal-dark border border-silver/25">
                <div className="flex items-center gap-2.5">
                  <span className="w-3 h-3 bg-charcoal-light dark:bg-silver"></span>
                  <span className="text-sm font-semibold text-charcoal dark:text-silver">WA Property Taxes</span>
                </div>
                <span className="text-sm font-bold text-charcoal dark:text-ivory">${Math.round(monthlyPropertyTax).toLocaleString()}</span>
              </div>

              <div className="flex items-center justify-between p-3.5 bg-ivory dark:bg-charcoal-dark border border-silver/25">
                <div className="flex items-center gap-2.5">
                  <span className="w-3 h-3 bg-silver-dark"></span>
                  <span className="text-sm font-semibold text-charcoal dark:text-silver">Homeowners Insurance</span>
                </div>
                <span className="text-sm font-bold text-charcoal dark:text-ivory">${Math.round(monthlyInsurance).toLocaleString()}</span>
              </div>

              {monthlyHoa > 0 && (
                <div className="flex items-center justify-between p-3.5 bg-ivory dark:bg-charcoal-dark border border-silver/25">
                  <div className="flex items-center gap-2.5">
                    <span className="w-3 h-3 bg-silver"></span>
                    <span className="text-sm font-semibold text-charcoal dark:text-silver">HOA Dues</span>
                  </div>
                  <span className="text-sm font-bold text-charcoal dark:text-ivory">${Math.round(monthlyHoa).toLocaleString()}</span>
                </div>
              )}

            </div>

            {/* Action Box */}
            <div className="p-5 bg-ivory dark:bg-charcoal-dark border border-silver/30 text-center space-y-3">
              <p className="text-xs text-charcoal-light dark:text-silver-dark font-medium">
                Need preferred lender recommendations or RSU pre-approval guidance in Seattle?
              </p>
              <a
                href="#contact"
                className="inline-block bg-charcoal hover:bg-charcoal-light dark:bg-silver dark:hover:bg-silver-light text-ivory dark:text-charcoal-dark font-bold uppercase tracking-widest text-[11px] px-6 py-3 transition-colors"
              >
                Connect with Loki &amp; Preferred Lenders
              </a>
            </div>

          </div>

        </div>
      </div>
    </section>
  );
}
