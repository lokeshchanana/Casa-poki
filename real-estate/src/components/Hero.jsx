import React, { useEffect, useRef } from 'react';
import { ArrowDownRight, Calendar } from 'lucide-react';

export default function Hero() {
  const bgRef = useRef(null);
  const contentRef = useRef(null);

  useEffect(() => {
    const bgEl = bgRef.current;
    const contentEl = contentRef.current;
    if (!bgEl) return;
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;

    let ticking = false;
    const update = () => {
      const y = window.scrollY || 0;
      const shift = Math.min(130, y * 0.32);
      const scale = 1.08 + Math.min(0.08, y * 0.00018);
      bgEl.style.transform = `translate3d(0, ${shift}px, 0) scale(${scale})`;

      if (contentEl) {
        const textShift = Math.min(54, y * 0.14);
        const opacity = Math.max(0.25, 1 - y / 560);
        contentEl.style.transform = `translate3d(0, -${textShift}px, 0)`;
        contentEl.style.opacity = String(opacity);
      }
      ticking = false;
    };

    const onScroll = () => {
      if (!ticking) {
        ticking = true;
        window.requestAnimationFrame(update);
      }
    };

    update();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  return (
    <section className="relative bg-ivory dark:bg-charcoal overflow-hidden border-b border-silver/30 dark:border-silver/10 transition-colors duration-300">
      {/* Background Image / Parallax Overlay */}
      <div className="absolute inset-0 z-0 overflow-hidden">
        <img
          ref={bgRef}
          src="/hero-home-1280.webp"
          srcSet="/hero-home-800.webp 800w, /hero-home-1280.webp 1280w"
          sizes="100vw"
          width="1280"
          height="849"
          alt="Luxury Architecture"
          fetchPriority="high"
          decoding="sync"
          className="w-full h-full object-cover opacity-60 dark:opacity-[0.50] grayscale will-change-transform"
          style={{ transform: 'translate3d(0, 0, 0) scale(1.08)' }}
        />
        <div className="absolute inset-0 bg-gradient-to-b from-ivory/20 via-transparent to-ivory dark:from-charcoal/30 dark:to-charcoal" />
      </div>

      {/* Main Hero Content */}
      <div
        ref={contentRef}
        className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 pt-20 pb-28 lg:pt-32 lg:pb-40 relative z-10 text-center will-change-transform"
      >
        <span className="hero-enter inline-block py-1 px-3 rounded border border-charcoal/20 dark:border-silver/20 bg-ivory/70 dark:bg-charcoal/70 backdrop-blur-sm text-[10px] uppercase tracking-[0.2em] font-semibold text-charcoal-light dark:text-silver-dark mb-6">
          King, Snohomish, Pierce &amp; Thurston Counties • WA #26006634
        </span>

        <h1 className="hero-enter hero-enter-delay-1 text-4xl md:text-5xl lg:text-6xl font-serif font-bold text-charcoal dark:text-silver leading-tight mb-6">
          Work Hard. Be Kind. <br />
          <span className="italic font-light">Buy &amp; Sell With Real Numbers.</span>
        </h1>

        <p className="hero-enter hero-enter-delay-2 max-w-3xl mx-auto text-base md:text-lg text-charcoal-light dark:text-silver-dark font-sans leading-relaxed mb-10">
          I&apos;m Loki—a Washington real estate broker with 15+ years in IT and systems analytics. No pushy sales pitch, no guesswork: just honest comps, clear risk checks, and steady guidance built to protect your wallet and peace of mind.
        </p>

        {/* Primary CTAs */}
        <div className="hero-enter hero-enter-delay-3 flex flex-col sm:flex-row items-center justify-center gap-4">
          <a
            href="#markets"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 bg-charcoal dark:bg-silver text-ivory dark:text-charcoal px-7 py-3.5 text-xs uppercase font-bold tracking-[0.18em] border border-charcoal dark:border-silver hover:bg-charcoal-light dark:hover:bg-ivory transition-all duration-300 hover:-translate-y-0.5 shadow-sm"
          >
            Explore Micro-Markets
            <ArrowDownRight className="w-4 h-4" />
          </a>
          <a
            href="#contact"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 bg-ivory/80 dark:bg-charcoal/80 backdrop-blur-sm text-charcoal dark:text-silver px-7 py-3.5 text-xs uppercase font-bold tracking-[0.18em] border border-charcoal/40 dark:border-silver/30 hover:border-charcoal dark:hover:border-silver transition-all duration-300 hover:-translate-y-0.5"
          >
            <Calendar className="w-3.5 h-3.5" />
            Schedule a Strategy Call
          </a>
        </div>
      </div>
    </section>
  );
}
