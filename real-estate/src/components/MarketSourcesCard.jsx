import React from 'react';
import { ExternalLink } from 'lucide-react';

export default function MarketSourcesCard({ sources = [], className = 'mt-6' }) {
  if (!Array.isArray(sources) || sources.length === 0) return null;

  return (
    <div className={`p-6 bg-white dark:bg-charcoal-dark border border-silver/30 dark:border-silver/20 ${className}`}>
      <h3 className="text-xs uppercase tracking-widest font-bold text-charcoal dark:text-silver mb-3 flex items-center gap-2">
        <ExternalLink className="w-3.5 h-3.5" />
        <span>Primary Planning &amp; Market Sources</span>
      </h3>
      <ul className="space-y-2 text-sm">
        {sources.map((res) => (
          <li key={res.url}>
            <a
              href={res.url}
              target="_blank"
              rel="noopener noreferrer"
              className="underline decoration-silver/60 hover:text-charcoal dark:hover:text-ivory transition-colors"
            >
              {res.label} ↗
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}
