import React, { useMemo, useState } from 'react';
import { ArrowUpRight, MapPin, ArrowUpDown } from 'lucide-react';
import { Link } from 'react-router-dom';
import { CITY_PAGES_DATA } from '../data/cityPagesData';
import Reveal from './Reveal';

const MARKETS = [
  {
    id: 'eastside',
    name: 'Eastside Tech Core',
    tag: 'High-Basis Innovation Corridor',
    cities: 'Bellevue, Kirkland, Redmond, Sammamish, Issaquah, Woodinville',
    data: { target: '$1.4M+', dom: '10 Days' },
    image: '/hero_eastside.jpg',
    link: '/markets/eastside-core',
  },
  {
    id: 'seattle',
    name: 'Seattle Urban Core',
    tag: 'Transit, Density & Split-Asset',
    cities: 'Seattle, Shoreline, Lake Forest Park',
    data: { target: '$880K+', dom: '14 Days' },
    image: '/hero_seattle.jpg',
    link: '/markets/seattle-core',
  },
  {
    id: 'north',
    name: 'North Sound Corridor',
    tag: 'Sprawl & Norming Absorption',
    cities: 'Lynnwood, Edmonds, Bothell, Everett, Marysville',
    data: { target: '$740K+', dom: '18 Days' },
    image: '/hero_north.jpg',
    link: '/markets/north-sound',
  },
  {
    id: 'south',
    name: 'South Sound Hub',
    tag: 'JBLM Defense & Value Baseline',
    cities: 'Kent, Renton, Auburn, Tacoma, Gig Harbor, Puyallup',
    data: { target: '$560K+', dom: '20 Days' },
    image: '/hero_south.jpg',
    link: '/markets/south-sound',
  },
  {
    id: 'thurston',
    name: 'Capital & Exurban Fringe',
    tag: 'State Govt & Space Value',
    cities: 'Olympia, Lacey, Tumwater, Yelm',
    data: { target: '$510K+', dom: '22 Days' },
    image: '/hero_thurston.jpg',
    link: '/markets/thurston-belt',
  },
];

const REGION_FILTERS = [
  { id: 'all', label: 'All Regions' },
  { id: 'eastside', label: 'Eastside' },
  { id: 'seattle', label: 'Seattle' },
  { id: 'north', label: 'North Sound' },
  { id: 'south', label: 'South Sound' },
  { id: 'thurston', label: 'Thurston' },
];

const parsePriceValue = (priceStr = '') => {
  const num = parseFloat(priceStr.replace(/[^0-9.]/g, '')) || 0;
  if (/m/i.test(priceStr)) return num * 1000;
  return num;
};

const parseDomValue = (domStr = '') => {
  return parseInt(domStr.replace(/[^0-9]/g, ''), 10) || 999;
};

export default function MicroMarkets() {
  const [selectedRegion, setSelectedRegion] = useState('all');
  const [citySort, setCitySort] = useState('default');

  const visibleMarkets = useMemo(() => {
    if (selectedRegion === 'all') return MARKETS;
    return MARKETS.filter((m) => m.id === selectedRegion);
  }, [selectedRegion]);

  const sortedCities = useMemo(() => {
    const list = Object.values(CITY_PAGES_DATA);
    if (citySort === 'price-asc') {
      return [...list].sort((a, b) => parsePriceValue(a.avgPrice) - parsePriceValue(b.avgPrice));
    }
    if (citySort === 'price-desc') {
      return [...list].sort((a, b) => parsePriceValue(b.avgPrice) - parsePriceValue(a.avgPrice));
    }
    if (citySort === 'dom-asc') {
      return [...list].sort((a, b) => parseDomValue(a.avgDom) - parseDomValue(b.avgDom));
    }
    return list;
  }, [citySort]);

  return (
    <section id="markets" className="py-24 bg-white dark:bg-charcoal-dark border-b border-silver/20 transition-colors duration-300">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <Reveal className="flex flex-col md:flex-row md:items-end justify-between mb-10 gap-8">
          <div className="max-w-2xl">
            <span className="text-[10px] uppercase tracking-widest text-silver-dark font-bold mb-4 block">
              Market Analytics
            </span>
            <h2 className="text-3xl md:text-4xl lg:text-5xl font-serif font-bold text-charcoal dark:text-silver leading-tight">
              Strategic Micro-Markets
            </h2>
          </div>
          <p className="text-charcoal-light dark:text-silver-dark text-sm max-w-sm">
            Evaluating distinct sectors of the Greater Seattle region. *Data sourced from recent NWMLS/Redfin aggregations.
          </p>
        </Reveal>

        {/* Interactive Region Filter Bar */}
        <Reveal delay={80} className="flex flex-wrap items-center gap-2 mb-10">
          {REGION_FILTERS.map((filter) => {
            const active = selectedRegion === filter.id;
            return (
              <button
                key={filter.id}
                type="button"
                onClick={() => setSelectedRegion(filter.id)}
                aria-pressed={active}
                className={`px-4 py-2 text-[11px] uppercase tracking-widest font-bold border transition-all duration-200 ${
                  active
                    ? 'bg-charcoal text-ivory border-charcoal dark:bg-silver dark:text-charcoal dark:border-silver shadow-sm'
                    : 'bg-ivory dark:bg-charcoal text-charcoal-light dark:text-silver-dark border-silver/30 dark:border-silver/15 hover:border-charcoal dark:hover:border-silver hover:text-charcoal dark:hover:text-silver'
                }`}
              >
                {filter.label}
              </button>
            );
          })}
        </Reveal>

        <div
          className={`grid grid-cols-1 gap-6 ${
            visibleMarkets.length === 1
              ? 'md:grid-cols-1 max-w-2xl'
              : 'md:grid-cols-2 lg:grid-cols-3'
          }`}
        >
          {visibleMarkets.map((market, index) => (
            <Link
              to={market.link}
              key={`${selectedRegion}-${market.name}`}
              style={{ animationDelay: `${index * 60}ms` }}
              className="filter-card-in group block relative border border-silver/30 dark:border-silver/10 hover:border-charcoal dark:hover:border-silver transition-all duration-300 hover:-translate-y-1 hover:shadow-xl bg-ivory dark:bg-charcoal overflow-hidden flex flex-col"
            >
              <div className="h-48 w-full overflow-hidden relative">
                <img
                  src={market.image}
                  alt={market.name}
                  loading="lazy"
                  decoding="async"
                  className="w-full h-full object-cover transition-transform duration-700 group-hover:scale-110 opacity-90 group-hover:opacity-100"
                />
                <div className="absolute bottom-0 left-0 w-full bg-gradient-to-t from-charcoal/90 to-transparent p-4">
                  <p className="text-[10px] font-bold uppercase tracking-widest text-silver-dark">
                    {market.tag}
                  </p>
                </div>
              </div>

              <div className="p-6 flex-1 flex flex-col">
                <div className="flex justify-between items-start mb-4">
                  <h3 className="font-serif font-bold text-xl text-charcoal dark:text-silver pr-4">
                    {market.name}
                  </h3>
                  <ArrowUpRight className="w-5 h-5 text-silver-dark group-hover:text-charcoal dark:group-hover:text-silver transition-transform duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 shrink-0" />
                </div>

                <p className="text-xs text-charcoal-light dark:text-silver-dark mb-8 flex-1 italic">
                  Primary Cities: {market.cities}
                </p>

                <div className="pt-6 border-t border-silver/20 flex justify-between items-center mt-auto">
                  <div>
                    <p className="text-[9px] uppercase tracking-widest text-silver-dark mb-1">
                      Avg Target
                    </p>
                    <p className="font-serif font-bold text-lg text-charcoal dark:text-silver">
                      {market.data.target}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-[9px] uppercase tracking-widest text-silver-dark mb-1">
                      Avg DOM
                    </p>
                    <p className="font-serif font-bold text-lg text-charcoal dark:text-silver">
                      {market.data.dom}
                    </p>
                  </div>
                </div>
              </div>
            </Link>
          ))}
        </div>

        {/* Hyper-Local City Market Guides with Interactive Sorter */}
        <Reveal delay={120} className="mt-14 pt-10 border-t border-silver/20">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6">
            <div>
              <span className="text-[10px] uppercase tracking-widest text-silver-dark font-bold block mb-1">
                Hyper-Local Intelligence
              </span>
              <h3 className="font-serif font-bold text-2xl text-charcoal dark:text-silver">
                City Market Guides
              </h3>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 text-[10px] uppercase tracking-widest text-silver-dark font-bold mr-1">
                <ArrowUpDown className="w-3 h-3" /> Sort
              </span>
              {[
                { id: 'default', label: 'Featured' },
                { id: 'price-asc', label: 'Price: Low' },
                { id: 'price-desc', label: 'Price: High' },
                { id: 'dom-asc', label: 'Fastest DOM' },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setCitySort(opt.id)}
                  aria-pressed={citySort === opt.id}
                  className={`px-2.5 py-1 text-[10px] uppercase tracking-wider font-bold border transition-colors ${
                    citySort === opt.id
                      ? 'bg-charcoal text-ivory border-charcoal dark:bg-silver dark:text-charcoal dark:border-silver'
                      : 'bg-transparent text-charcoal-light dark:text-silver-dark border-silver/30 dark:border-silver/15 hover:border-charcoal dark:hover:border-silver'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-3">
            {sortedCities.map((city, idx) => (
              <Link
                key={`${citySort}-${city.slug}`}
                to={`/cities/${city.slug}`}
                style={{ animationDelay: `${idx * 25}ms` }}
                className="filter-card-in group p-3.5 bg-ivory dark:bg-charcoal border border-silver/30 dark:border-silver/15 hover:border-charcoal dark:hover:border-silver transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md flex flex-col justify-between"
              >
                <div className="flex items-center justify-between gap-1 mb-2">
                  <span className="inline-flex items-center gap-1 font-serif font-bold text-sm text-charcoal dark:text-silver">
                    <MapPin className="w-3 h-3 text-silver-dark group-hover:text-charcoal dark:group-hover:text-silver transition-colors shrink-0" />
                    {city.city}
                  </span>
                  <ArrowUpRight className="w-3.5 h-3.5 text-silver-dark group-hover:text-charcoal dark:group-hover:text-silver transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 shrink-0" />
                </div>
                <div className="text-[10px] text-charcoal-light dark:text-silver-dark font-sans">
                  <span className="font-semibold text-charcoal dark:text-silver">{city.avgPrice}</span>
                  <span className="mx-1 opacity-40">•</span>
                  <span>{city.avgDom}</span>
                </div>
              </Link>
            ))}
          </div>
        </Reveal>
      </div>
    </section>
  );
}
