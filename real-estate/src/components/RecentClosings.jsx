import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { MapPin, Calendar, Bed, Bath, Square, CheckCircle2, ArrowUpRight } from 'lucide-react';
import Reveal from './Reveal';

const RECENT_CLOSINGS = [
  {
    id: 'puyallup-2026-12',
    badge: 'JUST CLOSED • PUYALLUP, WA',
    title: 'Lexington Hills Woodbridge Residence',
    neighborhood: 'Puyallup, WA 98371',
    cityLink: '/cities/puyallup',
    cityLabel: 'Explore Puyallup Market',
    side: 'Buyer Representation',
    closedDate: 'December 2026',
    specs: {
      beds: '4 Beds',
      baths: '2.5 Baths',
      sqft: '2,082 Sq Ft',
    },
    highlights: '3-car garage, open-concept main floor, quartz kitchen, and private fenced backyard.',
    image: '/closings/puyallup-house.jpg',
    imageAlt: '8610 63rd Ave E single-family home in Lexington Hills Woodbridge, Puyallup, WA',
  },
  {
    id: 'renton-2026-09',
    badge: 'CLOSED • RENTON, WA',
    title: 'Liberty Ridge Single-Family Home',
    neighborhood: 'Renton, WA 98056',
    cityLink: '/cities/renton',
    cityLabel: 'Explore Renton Market',
    side: 'Buyer Representation',
    closedDate: 'September 2026',
    price: '$800,000',
    specs: {
      beds: '3 Beds',
      baths: '2.5 Baths',
      sqft: '2,490 Sq Ft',
    },
    highlights: '2-story Quadrant home with versatile loft/flex space, hardwood floors, and 2-car garage.',
    image: '/closings/renton-sold.jpg',
    imageAlt: '277 Edmonds Ave SE single-family home in Liberty Ridge, Renton, WA',
  },
];

function useCountUp(target, start, duration = 900) {
  const [value, setValue] = useState(target || 0);

  useEffect(() => {
    if (!start || !target || target <= 0) {
      setValue(target || 0);
      return;
    }
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
      setValue(target);
      return;
    }

    let rafId;
    const startTime = performance.now();
    const tick = (now) => {
      const elapsed = now - startTime;
      const t = Math.min(1, elapsed / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setValue(target * eased);
      if (t < 1) {
        rafId = window.requestAnimationFrame(tick);
      } else {
        setValue(target);
      }
    };
    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [target, start, duration]);

  return value;
}

export default function RecentClosings() {
  const [trackRecord, setTrackRecord] = useState(null);
  const [inView, setInView] = useState(false);
  const badgeRef = useRef(null);

  useEffect(() => {
    let active = true;
    fetch('/rezen_track_record.json')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active && data && typeof data.closedCount === 'number') {
          setTrackRecord(data);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const el = badgeRef.current;
    if (!el || !trackRecord) return;
    if (!('IntersectionObserver' in window)) {
      setInView(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setInView(true);
          observer.disconnect();
        }
      },
      { threshold: 0.3 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [trackRecord]);

  const animatedCount = Math.round(useCountUp(trackRecord?.closedCount || 0, inView, 750));
  const animatedVolume = useCountUp(trackRecord?.totalVolume || 0, inView, 1050);

  const formatVolume = (vol) => {
    if (!vol || vol <= 0) return null;
    if (vol >= 1_000_000) return `$${(vol / 1_000_000).toFixed(1)}M+`;
    return `$${Math.round(vol / 1000)}K+`;
  };

  return (
    <section
      id="closings"
      className="py-24 bg-ivory dark:bg-charcoal border-b border-silver/20 transition-colors duration-300"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <Reveal className="flex flex-col md:flex-row md:items-end justify-between mb-16 gap-8">
          <div className="max-w-2xl">
            <span className="text-[10px] uppercase tracking-widest text-silver-dark font-bold mb-4 block">
              Track Record
            </span>
            <h2 className="text-3xl md:text-4xl lg:text-5xl font-serif font-bold text-charcoal dark:text-silver leading-tight">
              Recent Closings
            </h2>
            <div className="section-rule w-24 bg-charcoal dark:bg-silver mt-4" />
          </div>
          <div ref={badgeRef} className="flex flex-col items-start md:items-end gap-3 max-w-sm">
            {trackRecord && trackRecord.closedCount > 0 && (
              <div className="inline-flex flex-wrap items-center gap-3 px-4 py-2.5 bg-white dark:bg-charcoal-dark border border-silver/30 dark:border-silver/20 text-xs font-semibold text-charcoal dark:text-silver shadow-sm">
                <span className="inline-flex items-center gap-1.5 tabular-nums">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                  {animatedCount} Verified Closings
                </span>
                {formatVolume(trackRecord.totalVolume) && (
                  <span className="text-charcoal-light dark:text-silver-dark border-l border-silver/30 pl-3 tabular-nums">
                    {formatVolume(animatedVolume)} Volume
                  </span>
                )}
              </div>
            )}
            <p className="text-charcoal-light dark:text-silver-dark text-sm">
              Real Greater Seattle &amp; South Sound buyers guided from first tour to keys in hand.
            </p>
          </div>
        </Reveal>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          {RECENT_CLOSINGS.map((deal, idx) => (
            <Reveal key={deal.id} delay={idx * 120}>
              <article className="group h-full bg-white dark:bg-charcoal-dark border border-silver/30 dark:border-silver/20 border-l-4 border-l-charcoal dark:border-l-silver overflow-hidden flex flex-col transition-all duration-300 hover:-translate-y-1.5 hover:shadow-2xl">
                <div className="h-64 w-full overflow-hidden relative">
                  <div className="media-stage w-full h-full">
                    <img
                      src={deal.image}
                      alt={deal.imageAlt}
                      loading="lazy"
                      decoding="async"
                      className="w-full h-full object-cover transition-transform duration-700 group-hover:scale-105"
                    />
                  </div>
                  <div className="absolute top-4 left-4 bg-charcoal/90 dark:bg-charcoal-dark/90 backdrop-blur-sm px-3 py-1.5 border border-silver/20">
                    <span className="text-[10px] font-bold uppercase tracking-widest text-ivory">
                      {deal.badge}
                    </span>
                  </div>
                  {deal.price && (
                    <div className="absolute bottom-4 right-4 bg-white/95 dark:bg-charcoal/95 px-3 py-1 border border-silver/30 shadow-sm">
                      <span className="text-xs font-serif font-bold text-charcoal dark:text-silver">
                        {deal.price}
                      </span>
                    </div>
                  )}
                </div>

                <div className="p-6 sm:p-8 flex-1 flex flex-col">
                  <div className="flex flex-wrap items-center gap-4 text-xs text-silver-dark mb-3">
                    <span className="inline-flex items-center gap-1.5">
                      <MapPin className="w-3.5 h-3.5" />
                      {deal.neighborhood}
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <Calendar className="w-3.5 h-3.5" />
                      {deal.closedDate}
                    </span>
                  </div>

                  <h3 className="font-serif font-bold text-2xl text-charcoal dark:text-silver mb-3">
                    {deal.title}
                  </h3>

                  <p className="text-sm text-charcoal-light dark:text-silver-dark leading-relaxed mb-6 flex-1">
                    {deal.highlights}
                  </p>

                  <div className="grid grid-cols-3 gap-3 py-4 border-y border-silver/20 text-xs text-charcoal dark:text-silver mb-5">
                    <div className="flex items-center gap-1.5">
                      <Bed className="w-3.5 h-3.5 text-silver-dark" />
                      <span>{deal.specs.beds}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Bath className="w-3.5 h-3.5 text-silver-dark" />
                      <span>{deal.specs.baths}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Square className="w-3.5 h-3.5 text-silver-dark" />
                      <span>{deal.specs.sqft}</span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between text-[11px] uppercase tracking-widest font-bold text-charcoal dark:text-silver">
                    <span className="inline-flex items-center gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      {deal.side}
                    </span>
                    {deal.cityLink ? (
                      <Link
                        to={deal.cityLink}
                        className="inline-flex items-center gap-1 text-silver-dark hover:text-charcoal dark:hover:text-ivory transition-colors"
                      >
                        {deal.cityLabel}
                        <ArrowUpRight className="w-3.5 h-3.5 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                      </Link>
                    ) : (
                      <span className="text-silver-dark">Real Broker LLC</span>
                    )}
                  </div>
                </div>
              </article>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}
