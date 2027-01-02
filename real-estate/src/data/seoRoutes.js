// Centralized route SEO metadata, Breadcrumb schema, VideoObject schema, and FAQ schema for all pages
// Strict length limits enforced for Bing Webmaster Tools & Google Search Console:
// - Title: 45–56 chars (strictly <= 60)
// - Meta Description: 130–155 chars (strictly <= 158)

export const SITE_URL = 'https://lokeshchanana.com';
export const DEFAULT_OG_IMAGE = 'https://lokeshchanana.com/loki-profile.jpg';

export const PROPERTY_TOUR_VIDEOS = [
  {
    id: 'DefBayDkggh',
    name: 'Move-In Ready Single-Level Home Tour — Fife, WA',
    description: 'Walkthrough of 6304 Sheffield Ln E, Fife, WA 98424 (3 Beds, 2 Baths, 1,614 Sq Ft) in a gated 55+ community with Lokesh "Loki" Chanana.',
    embedUrl: 'https://www.instagram.com/reel/DefBayDkggh/embed/',
    contentUrl: 'https://www.instagram.com/reel/DefBayDkggh/',
    thumbnailUrl: 'https://lokeshchanana.com/hero_south.jpg',
    uploadDate: '2026-10-01T12:00:00-07:00'
  },
  {
    id: 'DeNfft0EdO0',
    name: 'Haller Lake Modern Retreat Home Tour — North Seattle, WA',
    description: 'Property walkthrough of a 4 Bed, 2.5 Bath, 2,751 Sq Ft modern residence near Haller Lake in North Seattle with Lokesh "Loki" Chanana.',
    embedUrl: 'https://www.instagram.com/reel/DeNfft0EdO0/embed/',
    contentUrl: 'https://www.instagram.com/reel/DeNfft0EdO0/',
    thumbnailUrl: 'https://lokeshchanana.com/hero_seattle.jpg',
    uploadDate: '2026-10-05T12:00:00-07:00'
  },
  {
    id: 'DdxZw6Ozj4t',
    name: 'Turnkey Multi-Gen Seattle Residence Walkthrough — Seattle, WA',
    description: 'Full tour of 10036 1st Ave S, Seattle, WA 98168 (4 Beds, 2 Baths, 1,760 Sq Ft) by Greater Seattle Real Estate Broker Lokesh Chanana.',
    embedUrl: 'https://www.instagram.com/reel/DdxZw6Ozj4t/embed/',
    contentUrl: 'https://www.instagram.com/reel/DdxZw6Ozj4t/',
    thumbnailUrl: 'https://lokeshchanana.com/hero_seattle.jpg',
    uploadDate: '2026-10-10T12:00:00-07:00'
  }
];

export const SEO_ROUTES = {
  '/': {
    title: 'Lokesh Chanana (Loki) | Seattle & Bellevue Realtor',
    description:
      'Lokesh "Loki" Chanana is a data-driven Greater Seattle Real Estate Broker (#26006634) with REAL Broker LLC serving Kent, Bellevue, Seattle & King County.',
    canonical: 'https://lokeshchanana.com/',
    ogImage: DEFAULT_OG_IMAGE,
    includeVideos: true,
    breadcrumbs: [{ name: 'Home', path: '/' }],
    faqs: [
      {
        question: 'Who is Lokesh Chanana (Loki) and what areas does he serve?',
        answer:
          'Lokesh "Loki" Chanana is a licensed Washington State Real Estate Broker (License #26006634) with REAL Broker LLC and the Lakhani Team Real Estate. Leveraging 15+ years in IT and Systems Analytics, he serves buyers, sellers, and investors across 80+ cities in King, Snohomish, Pierce, and Thurston counties—including Kent, Bellevue, Seattle, Redmond, Kirkland, Renton, and Tacoma.'
      },
      {
        question: 'What makes Loki’s analytical approach to Greater Seattle real estate different?',
        answer:
          'Rather than relying on guesswork, Loki applies predictive pricing models, NWMLS absorption rate tracking, Days on Market (DOM) velocity analysis, and structured inspection/risk-mitigation protocols so buyers avoid overpaying and sellers maximize net proceeds.'
      },
      {
        question: 'Do you offer remote video walkthroughs for out-of-state or tech relocation buyers?',
        answer:
          'Yes. Loki regularly conducts detailed, unedited private video tours and field walkthroughs for relocating tech professionals and out-of-state buyers—evaluating foundation, roof/HVAC age, street noise, natural light, and micro-market commute dynamics.'
      },
      {
        question: 'How can I contact Lokesh Chanana for a home valuation or buyer consultation?',
        answer:
          'You can call or text Loki directly at (801) 860-1052, email hello@lokeshchanana.com, or submit a request through the contact form at lokeshchanana.com.'
      }
    ]
  },
  '/tools/down-payment-assistance': {
    title: 'Washington Down Payment Assistance Programs | NWMLS Down Payment Connect',
    description:
      'Explore Washington State Housing Finance Commission (WSHFC), county, and municipal down payment assistance programs via NWMLS Down Payment Connect.',
    canonical: 'https://lokeshchanana.com/tools/down-payment-assistance',
    ogImage: DEFAULT_OG_IMAGE,
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Tools', path: '/tools/down-payment-assistance' },
      { name: 'Down Payment Assistance', path: '/tools/down-payment-assistance' }
    ],
    faqs: [
      {
        question: 'What is NWMLS Down Payment Connect?',
        answer:
          'Down Payment Connect is an official NWMLS member tool powered by Down Payment Resource that helps Washington homebuyers discover state, county, city, and federal down payment and closing cost assistance programs.'
      },
      {
        question: 'Do I have to be a first-time homebuyer to use Washington down payment assistance?',
        answer:
          'Not always. While some WSHFC programs such as House Key Opportunity and Covenant Homeownership require first-time buyer status (typically no ownership in the past 3 years), WSHFC Home Advantage does not strictly require you to be a first-time buyer. Final eligibility is verified by a participating lender.'
      },
      {
        question: 'Is this tool a loan pre-approval?',
        answer:
          'No. Down Payment Connect provides informational program discovery only. A licensed, WSHFC-participating mortgage lender must verify income, credit, property eligibility, and final loan terms.'
      }
    ]
  },
  '/about': {
    title: 'About Lokesh "Loki" Chanana | Seattle Real Estate',
    description:
      'Meet Lokesh Chanana (Loki), former 15-year IT & Systems Analytics leader turned Greater Seattle Real Estate Broker with REAL Broker LLC & Lakhani Team.',
    canonical: 'https://lokeshchanana.com/about',
    ogImage: DEFAULT_OG_IMAGE,
    includeVideos: true,
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'About Loki', path: '/about' }
    ],
    faqs: [
      {
        question: 'What is Lokesh Chanana’s professional background before real estate?',
        answer:
          'Prior to real estate, Lokesh Chanana spent more than 15 years in IT and Systems Analytics. He brings rigorous quantitative analysis, process engineering, and structured negotiation to residential and commercial transactions across Greater Seattle.'
      },
      {
        question: 'Which brokerage and team is Lokesh Chanana affiliated with?',
        answer:
          'Lokesh is a licensed Washington Real Estate Broker (#26006634) partnered with REAL Broker LLC and the Lakhani Team Real Estate.'
      },
      {
        question: 'What languages does Lokesh Chanana speak?',
        answer: 'Lokesh is fluent in both English and Hindi.'
      }
    ]
  },
  '/buyers': {
    title: 'Buying a Home in Seattle & Bellevue | RSU & Tech Buyer Guide',
    description:
      'Strategic guide to buying a home in Seattle, Bellevue & King County: Restricted Stock Units (RSU) & jumbo lenders, pre-inspections & offer strategy.',
    canonical: 'https://lokeshchanana.com/buyers',
    ogImage: DEFAULT_OG_IMAGE,
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Buyer’s Guide', path: '/buyers' }
    ],
    faqs: [
      {
        question: 'How do Restricted Stock Units (RSUs) count toward buying a home in Seattle?',
        answer:
          'Local Seattle and Eastside jumbo lenders typically require a 2-year history of vested RSU income plus proof via your grant schedule that RSUs will continue vesting for at least 3 years (common for Amazon, Microsoft, Meta, and Google employees).'
      },
      {
        question: 'Why does using a local lender matter when buying a home in Seattle or Bellevue?',
        answer:
          'In multiple-offer situations in King and Snohomish counties, listing agents strongly favor local lenders who understand tech RSU income schedules, jumbo underwriting, and fast appraisal turnarounds, giving your offer a higher probability of acceptance.'
      },
      {
        question: 'How do escalation clauses and pre-inspections work in the Seattle housing market?',
        answer:
          'An escalation clause automatically increments your offer above competing bona fide offers up to a data-backed price cap so you win without blindly overpaying. Conducting a pre-offer inspection allows you to evaluate structural and mechanical systems upfront before waiving inspection contingencies.'
      },
      {
        question: 'Can Loki help first-time home buyers as well as luxury tech relocation buyers?',
        answer:
          'Yes. Loki guides first-time buyers through financing, neighborhood trade-offs, and inspection protection, while also advising tech professionals and move-up buyers across Bellevue, Redmond, Kirkland, Seattle, and Kent.'
      }
    ]
  },
  '/sellers': {
    title: 'Selling Your Seattle Home | Lokesh "Loki" Chanana',
    description:
      'Maximize your Seattle, Bellevue, or Kent home sale with predictive CMA pricing, high-ROI prep, 3D Matterport/drone media, and multi-offer negotiation.',
    canonical: 'https://lokeshchanana.com/sellers',
    ogImage: DEFAULT_OG_IMAGE,
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Seller’s Guide', path: '/sellers' }
    ],
    faqs: [
      {
        question: 'How do you determine the optimal listing price for a home in King County?',
        answer:
          'Instead of looking only at lagging 60-day sold comps, Loki models current active inventory absorption rates, micro-market Days on Market (DOM) velocity, and buyer search price brackets to generate maximum first-week showing velocity and multiple-offer leverage.'
      },
      {
        question: 'Which pre-listing home improvements yield the highest ROI in Greater Seattle?',
        answer:
          'Fresh neutral interior paint, refinished or updated flooring, landscaping curb appeal, professional staging, and a clean seller pre-inspection report consistently deliver the highest return on investment and reduce buyer contingencies.'
      },
      {
        question: 'How do you evaluate multiple offers beyond just the highest price?',
        answer:
          'Every offer is scored in an analytical matrix comparing net proceeds, lender reputation, down payment strength, earnest money non-refundability, appraisal gap coverage, and closing timeline certainty.'
      }
    ]
  },
  '/investors': {
    title: 'Seattle Real Estate Investing Guide | Loki Chanana',
    description:
      'Data-driven real estate investment advisory in Puget Sound: ARV comps, Cap Rate & Cash-on-Cash modeling, BRRRR strategy, CapEx & DADU/AADU zoning.',
    canonical: 'https://lokeshchanana.com/investors',
    ogImage: DEFAULT_OG_IMAGE,
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Investor’s Guide', path: '/investors' }
    ],
    faqs: [
      {
        question: 'Where do real estate investors find positive cash flow vs. appreciation in Puget Sound?',
        answer:
          'The Eastside (Bellevue, Redmond, Kirkland) and Seattle Core primarily drive long-term appreciation and DADU/AADU infill equity, whereas South King County (Kent, Auburn, Renton, Federal Way) and Pierce County (Tacoma, Puyallup, Lakewood near JBLM) offer stronger cap rates and cash-on-cash rental yields.'
      },
      {
        question: 'How does Washington’s DADU / AADU zoning create value for investors?',
        answer:
          'Municipalities like Seattle, Shoreline, and cities across King County allow Detached Accessory Dwelling Units (DADUs) and Attached ADUs on qualifying residential lots, enabling investors and homeowners to add rental units or condo-ize backyard cottages for forced appreciation.'
      }
    ]
  },
  '/commercial': {
    title: 'Commercial Real Estate, 1031 & Sale-Leaseback | Seattle',
    description:
      'Seattle commercial real estate advisory: sale-leaseback strategy, 1031 exchanges, zoning feasibility, retail & industrial acquisitions — Lokesh Chanana.',
    canonical: 'https://lokeshchanana.com/commercial',
    ogImage: DEFAULT_OG_IMAGE,
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Commercial Real Estate', path: '/commercial' }
    ],
    faqs: [
      {
        question: 'What are the timeline rules for a 1031 tax-deferred exchange in Washington?',
        answer:
          'In an IRS Section 1031 exchange, investors must identify replacement investment or commercial property within 45 calendar days of closing the relinquished asset and complete the acquisition within 180 calendar days using a Qualified Intermediary.'
      },
      {
        question: 'What commercial property types does Lokesh Chanana advise on?',
        answer:
          'Loki assists owner-users and investors with multi-family apartment buildings, retail storefronts, light industrial/warehouse facilities in the Kent Valley and Puget Sound logistics corridor, mixed-use properties, and lease-vs-buy financial analysis.'
      },
      {
        question: 'How does a commercial sale-leaseback work in Seattle?',
        answer:
          'In a sale-leaseback, a business sells its owner-occupied commercial property (such as a warehouse, medical office, or retail building) to an investor and simultaneously signs a long-term lease to remain in the space—unlocking equity as working capital while keeping operations uninterrupted.'
      },
      {
        question: 'When should a business compare a sale-leaseback to refinancing?',
        answer:
          'Companies often evaluate a sale-leaseback when seeking up to 100% of property equity without taking on new debt, funding M&A or expansion, or optimizing their balance sheet. Key factors include prevailing cap rates, market rent, lease term, and tax impact—which should be modeled alongside your CPA and attorney.'
      }
    ]
  },
  '/markets/eastside-core': {
    title: 'Eastside Real Estate | Bellevue, Redmond & Kirkland',
    description:
      'Eastside Tech Core real estate market analysis for Bellevue, Kirkland, Redmond, Sammamish, Issaquah & Woodinville with Lokesh "Loki" Chanana.',
    canonical: 'https://lokeshchanana.com/markets/eastside-core',
    ogImage: 'https://lokeshchanana.com/hero_eastside.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Eastside Tech Core', path: '/markets/eastside-core' }
    ],
    faqs: [
      {
        question: 'What cities make up the Eastside Tech Core real estate market?',
        answer:
          'The Eastside Tech Core encompasses Bellevue, Kirkland, Redmond, Sammamish, Issaquah, Woodinville, Mercer Island, and Newcastle on the eastern shore of Lake Washington.'
      },
      {
        question: 'Why is the Eastside real estate market so competitive?',
        answer:
          'Anchored by Microsoft headquarters in Redmond and major Amazon, Meta, and Google campuses in Bellevue and Kirkland, the Eastside combines major tech employment hubs, the Lake Washington and Bellevue school districts, and constrained single-family land supply.'
      }
    ]
  },
  '/markets/seattle-core': {
    title: 'Seattle Urban Core Real Estate | Shoreline & Seattle',
    description:
      'Seattle Urban Core real estate analytics covering Queen Anne, Capitol Hill, Ballard, South Lake Union, Shoreline & Lake Forest Park with Loki Chanana.',
    canonical: 'https://lokeshchanana.com/markets/seattle-core',
    ogImage: 'https://lokeshchanana.com/hero_seattle.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Seattle Urban Core', path: '/markets/seattle-core' }
    ],
    faqs: [
      {
        question: 'How is Sound Transit Link Light Rail impacting Seattle and Shoreline real estate?',
        answer:
          'Light rail expansion northward through Northgate, Shoreline, and Mountlake Terrace has catalyzed transit-oriented upzoning, making properties near stations highly attractive for townhome infill, DADU additions, and commuter resale value.'
      },
      {
        question: 'What is the difference between buying a Craftsman home vs. a townhome or condo in Seattle?',
        answer:
          'Historic single-family Craftsman and Tudor homes in Queen Anne, Ballard, and Capitol Hill offer land appreciation and DADU potential, while modern townhomes provide fee-simple ownership without HOA dues, and downtown/South Lake Union condos offer turnkey urban walkability.'
      }
    ]
  },
  '/markets/north-sound': {
    title: 'North Sound Investment Property & Homes | Snohomish WA',
    description:
      'Analyze North Sound investment properties, duplexes & infill lots in Lynnwood, Bothell & Everett with local broker Lokesh "Loki" Chanana. Book a call.',
    canonical: 'https://lokeshchanana.com/markets/north-sound',
    ogImage: 'https://lokeshchanana.com/hero_north.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'North Sound Corridor', path: '/markets/north-sound' }
    ],
    faqs: [
      {
        question: 'Why are buyers moving to the North Sound Corridor in Snohomish County?',
        answer:
          'Cities like Bothell, Lynnwood, Edmonds, Mill Creek, and Everett offer larger lot sizes, newer suburban developments, and lower price-per-square-foot than Seattle and Bellevue while maintaining direct I-5, I-405, and Link Light Rail access.'
      },
      {
        question: 'Where can buyers and investors find North Sound lots and infill properties?',
        answer:
          'Lynnwood, Bothell, Everett, and Marysville offer larger residential lots, Light Rail transit-oriented infill parcels, and Snohomish County investment properties with strong long-term appreciation and rental demand.'
      },
      {
        question: 'What types of investment properties are common in Snohomish County?',
        answer:
          'Investors commonly evaluate single-family rentals with larger lots, small multifamily duplexes/fourplexes near I-5 corridors, and buildable infill parcels where zoning and utility access support long-term appreciation or ADU additions.'
      },
      {
        question: 'How does Link Light Rail shape North Sound housing demand?',
        answer:
          'Sound Transit’s Lynnwood Link Extension connects Snohomish County directly to Northgate, the University District, and Downtown Seattle by rail—improving commute predictability and supporting sustained demand for homes and townhomes near station areas.'
      }
    ]
  },
  '/markets/south-sound': {
    title: 'South Sound Real Estate | Kent, Renton & Tacoma WA',
    description:
      'South King & Pierce County real estate market guide for Kent, Renton, Auburn, Tacoma, Gig Harbor & Puyallup with broker Lokesh "Loki" Chanana.',
    canonical: 'https://lokeshchanana.com/markets/south-sound',
    ogImage: 'https://lokeshchanana.com/hero_south.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'South Sound Hub', path: '/markets/south-sound' }
    ],
    faqs: [
      {
        question: 'What housing and investment options do Kent, Renton, Auburn, and Tacoma offer?',
        answer:
          'South King County (Kent, Renton, Auburn, Covington, Maple Valley) and Pierce County (Tacoma, Puyallup, Gig Harbor, Lakewood) provide strong value per square foot, convenient access to both Seattle/Eastside tech jobs and Joint Base Lewis-McChord (JBLM), and some of the strongest rental yields in Puget Sound.'
      },
      {
        question: 'How does Sounder commuter rail support South Sound buyers?',
        answer:
          'Sound Transit’s Sounder S Line connects Tacoma, Puyallup, Sumner, Auburn, and Kent directly to Downtown Seattle’s King Street Station, offering a traffic-free weekday commute option for residential buyers.'
      }
    ]
  },
  '/markets/thurston-belt': {
    title: 'Thurston County Real Estate | Olympia, Lacey & Yelm',
    description:
      'Capital & Thurston County real estate market guide for Olympia, Lacey, Tumwater & Yelm: master-planned homes, acreage & market trends with Loki Chanana.',
    canonical: 'https://lokeshchanana.com/markets/thurston-belt',
    ogImage: 'https://lokeshchanana.com/hero_thurston.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Capital & Exurban Fringe', path: '/markets/thurston-belt' }
    ],
    faqs: [
      {
        question: 'What attracts buyers to Olympia, Lacey, Tumwater, and Yelm?',
        answer:
          'Thurston County offers recession-resistant stability anchored by the Washington State government in Olympia, master-planned golf and commuter communities in Lacey and Tumwater, and spacious acreage in Yelm at roughly half the price per square foot of core King County.'
      },
      {
        question: 'How far is Thurston County from JBLM, Tacoma, and Seattle?',
        answer:
          'Lacey and Olympia sit along I-5 roughly 15–25 minutes south of Joint Base Lewis-McChord (JBLM), 35–45 minutes south of Tacoma, and about 60–75 minutes south of Downtown Seattle depending on traffic.'
      }
    ]
  },
  '/cities/kent': {
    title: 'Kent, WA Real Estate Agent & Buyer Broker | Lokesh "Loki" Chanana',
    description:
      'Data-driven Kent, WA real estate agent for East Hill, Lake Meridian, Scenic Hill & Kent Valley homes. Pricing & negotiation — Lokesh "Loki" Chanana.',
    canonical: 'https://lokeshchanana.com/cities/kent',
    ogImage: 'https://lokeshchanana.com/hero_south.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'South Sound Hub', path: '/markets/south-sound' },
      { name: 'Kent, WA Real Estate', path: '/cities/kent' }
    ],
    faqs: [
      {
        question: 'Which Kent, WA neighborhoods offer spacious lots, lake access, or Sounder transit?',
        answer:
          'Kent’s East Hill, Lake Meridian, Panther Lake, Scenic Hill, and West Hill offer larger residential lots, lakefront parks, and quick access to SR-167, I-5, and the Sounder commuter train to Downtown Seattle.'
      },
      {
        question: 'How fast do homes sell in Kent, Washington?',
        answer:
          'Well-priced single-family homes in Kent average around 16 Days on Market (DOM) with an average target price near $625K+, making pre-approval and strategic offer engineering essential.'
      }
    ]
  },
  '/cities/bellevue': {
    title: 'Bellevue, WA Real Estate Agent & Tech Broker | Lokesh "Loki" Chanana',
    description:
      'Data-driven Bellevue, WA real estate agent for West Bellevue, Somerset, Clyde Hill, Bridle Trails & RSU/tech relocations — Lokesh "Loki" Chanana, Real Broker LLC.',
    canonical: 'https://lokeshchanana.com/cities/bellevue',
    ogImage: 'https://lokeshchanana.com/hero_eastside.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Eastside Tech Core', path: '/markets/eastside-core' },
      { name: 'Bellevue, WA Real Estate', path: '/cities/bellevue' }
    ],
    faqs: [
      {
        question: 'What draws tech relocation buyers to Bellevue, WA real estate?',
        answer:
          'Bellevue combines major Amazon, Microsoft, and Meta employment hubs, the Bellevue School District, Lake Washington waterfront properties, and Sound Transit 2 Line Light Rail connectivity.'
      },
      {
        question: 'Can Bellevue homebuyers use RSU income for jumbo mortgages?',
        answer:
          'Yes. Most jumbo lenders serving Bellevue and the Eastside accept vested and unvested RSU compensation with a 2-year history and 3-year vesting continuation—Lokesh connects buyers directly with RSU-friendly local lenders.'
      }
    ]
  },
  '/cities/seattle': {
    title: 'Seattle, WA Real Estate Agent & Buyer Broker | Lokesh "Loki" Chanana',
    description:
      'Seattle, WA real estate agent for Queen Anne, Ballard, Capitol Hill, Green Lake, Magnolia & West Seattle Craftsman homes, townhomes & DADUs — Lokesh Chanana.',
    canonical: 'https://lokeshchanana.com/cities/seattle',
    ogImage: 'https://lokeshchanana.com/hero_seattle.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Seattle Urban Core', path: '/markets/seattle-core' },
      { name: 'Seattle, WA Real Estate', path: '/cities/seattle' }
    ],
    faqs: [
      {
        question: 'Which Seattle neighborhoods have the strongest long-term appreciation and DADU potential?',
        answer:
          'Queen Anne, Ballard, Green Lake, Capitol Hill, Phinney Ridge, and West Seattle combine strong historic single-family demand with progressive DADU/AADU accessory dwelling unit zoning.'
      },
      {
        question: 'What should buyers verify before purchasing a Seattle Craftsman or townhome?',
        answer:
          'For older Seattle Craftsman homes, prioritize sewer scope inspections, electrical panel updates, and foundation reviews. For newer townhomes, review builder warranties, roof deck drainage, and parking or transit access along the 1 Line.'
      }
    ]
  },
  '/cities/redmond': {
    title: 'Real Estate Agent in Redmond, WA | Lokesh "Loki" Chanana',
    description:
      'Hiring a real estate agent in Redmond, WA? Get Education Hill & Overlake comp data, RSU jumbo prep & 2 Line tour guidance from Lokesh Chanana.',
    canonical: 'https://lokeshchanana.com/cities/redmond',
    ogImage: 'https://lokeshchanana.com/hero_eastside.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Eastside Tech Core', path: '/markets/eastside-core' },
      { name: 'Redmond, WA Real Estate', path: '/cities/redmond' }
    ],
    faqs: [
      {
        question: 'Why are Education Hill and Overlake in Redmond so competitive?',
        answer:
          'Minutes from Microsoft’s global campus and the new Sound Transit Light Rail stations, Education Hill and Overlake are served by the Lake Washington School District and experience rapid resale absorption.'
      },
      {
        question: 'How does the Sound Transit 2 Line affect Redmond real estate?',
        answer:
          'The 2 Line connects Redmond Technology Station and Downtown Redmond directly to Bellevue’s job core and onward toward Seattle, making transit-proximate townhomes and single-family homes especially attractive to relocating tech buyers.'
      },
      {
        question: 'Can Redmond homebuyers use RSU income for jumbo mortgages?',
        answer:
          'Yes. Local Eastside jumbo lenders commonly qualify vested RSU compensation when buyers show a 2-year vesting history and 3-year continuation schedule—typical for Microsoft, Meta, Amazon, and SpaceX employees.'
      }
    ]
  },
  '/cities/kirkland': {
    title: 'Kirkland, WA Real Estate Agent | Waterfront & Eastside',
    description:
      'Work with a data-driven Kirkland, WA real estate agent for Moss Bay, Houghton & Juanita homes. Compare comps, DOM & RSU financing with Lokesh Chanana.',
    canonical: 'https://lokeshchanana.com/cities/kirkland',
    ogImage: 'https://lokeshchanana.com/hero_eastside.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Eastside Tech Core', path: '/markets/eastside-core' },
      { name: 'Kirkland, WA Real Estate', path: '/cities/kirkland' }
    ],
    faqs: [
      {
        question: 'Which Kirkland, WA neighborhoods offer Lake Washington waterfront and mountain views?',
        answer:
          'West of Market, Moss Bay, Houghton, and Juanita feature walkable Lake Washington waterfront parks, Olympic Mountain views, and immediate access to Google’s Kirkland Urban campus.'
      },
      {
        question: 'How competitive is buying a home in Kirkland, WA?',
        answer:
          'Well-located Kirkland homes average ~10 Days on Market with target pricing around $1.42M+. Working with a data-driven Kirkland buyer’s agent for pre-inspection review and escalation modeling helps buyers win without overpaying.'
      }
    ]
  },
  '/cities/renton': {
    title: 'Renton, WA Real Estate Agent | Highlands & Kennydale',
    description:
      'Looking for a real estate agent in Renton, WA? Compare Kennydale, Highlands & Fairwood comps vs. Bellevue with broker Lokesh "Loki" Chanana.',
    canonical: 'https://lokeshchanana.com/cities/renton',
    ogImage: 'https://lokeshchanana.com/hero_south.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'South Sound Hub', path: '/markets/south-sound' },
      { name: 'Renton, WA Real Estate', path: '/cities/renton' }
    ],
    faqs: [
      {
        question: 'Why do Eastside and Seattle buyers target Kennydale and the Renton Highlands?',
        answer:
          'Located immediately south of Bellevue along I-405 and Lake Washington, Kennydale and the East Renton Highlands offer newer homes and larger lots just 10–15 minutes from Downtown Bellevue.'
      },
      {
        question: 'What is the commute from Renton to Bellevue, Seattle, and Sea-Tac Airport?',
        answer:
          'From Renton, Downtown Bellevue is typically 10–15 minutes north via I-405, Downtown Seattle is 15–20 minutes via I-5 or Rainier Avenue, and Seattle-Tacoma International Airport is roughly 10–15 minutes west.'
      },
      {
        question: 'How do property taxes and pricing compare across Renton neighborhoods?',
        answer:
          'Renton sits in King County with median pricing generally below adjacent Bellevue and Seattle neighborhoods. Buyers should verify parcel-specific assessed values and levy rates directly through the King County Assessor before submitting an offer.'
      }
    ]
  },
  '/cities/auburn': {
    title: 'Auburn, WA Real Estate Agent | Lokesh "Loki" Chanana',
    description:
      'Buy or sell a home in Auburn, WA (Lakeland Hills, Lea Hill & West Hill) with data-driven Greater Seattle Real Estate Broker Lokesh "Loki" Chanana.',
    canonical: 'https://lokeshchanana.com/cities/auburn',
    ogImage: 'https://lokeshchanana.com/hero_south.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'South Sound Hub', path: '/markets/south-sound' },
      { name: 'Auburn, WA Real Estate', path: '/cities/auburn' }
    ],
    faqs: [
      {
        question: 'What housing styles and commuter options are available in Lakeland Hills and Lea Hill, Auburn?',
        answer:
          'Lakeland Hills and Lea Hill feature master-planned parks, walkable town centers, attainable single-family pricing ($565K+ avg target), and easy access to the Auburn Sounder commuter train.'
      },
      {
        question: 'Which counties cover Auburn, WA real estate?',
        answer:
          'Auburn spans both King County and Pierce County, so property tax levy rates and county assessor records depend on the specific parcel. Verify county boundaries and tax assessments before submitting an offer.'
      }
    ]
  },
  '/cities/tacoma': {
    title: 'Tacoma, WA Real Estate Agent | Lokesh "Loki" Chanana',
    description:
      'Tacoma & Pierce County real estate broker for North End, Proctor, Stadium District, Point Ruston & JBLM investment properties — Lokesh "Loki" Chanana.',
    canonical: 'https://lokeshchanana.com/cities/tacoma',
    ogImage: 'https://lokeshchanana.com/hero_south.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'South Sound Hub', path: '/markets/south-sound' },
      { name: 'Tacoma, WA Real Estate', path: '/cities/tacoma' }
    ],
    faqs: [
      {
        question: 'How do Tacoma neighborhoods differ between historic residential districts and multi-family investment corridors?',
        answer:
          'North End, Proctor, Old Town, Stadium District, and Point Ruston feature historic Craftsman homes and waterfront walkability, while Central/South Tacoma, University Place, and Lakewood near JBLM offer strong multi-family and rental cash flow.'
      },
      {
        question: 'What transit connects Tacoma to Downtown Seattle and Sea-Tac?',
        answer:
          'Tacoma Dome Station links buyers directly to Downtown Seattle via the Sounder S Line commuter train and regional express buses along I-5.'
      }
    ]
  },
  '/cities/puyallup': {
    title: 'Puyallup & Sumner, WA Real Estate Agent | Lokesh "Loki" Chanana',
    description:
      'Puyallup, South Hill & Sumner WA real estate broker for single-family homes, open houses & Sounder commuter communities — Lokesh "Loki" Chanana.',
    canonical: 'https://lokeshchanana.com/cities/puyallup',
    ogImage: 'https://lokeshchanana.com/hero_south.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'South Sound Hub', path: '/markets/south-sound' },
      { name: 'Puyallup & Sumner, WA Real Estate', path: '/cities/puyallup' }
    ],
    faqs: [
      {
        question: 'Which Puyallup and Sumner neighborhoods offer newer single-family homes and larger lots?',
        answer:
          'South Hill, Sunrise, and Lexington Hills in Puyallup feature modern 2-story floorplans and 3-car garages, while Downtown Puyallup and neighboring Sumner offer walkable historic homes near Sounder commuter rail stations.'
      },
      {
        question: 'How long is the commute from Puyallup to Seattle, Tacoma, or JBLM?',
        answer:
          'The Sounder S Line runs directly from Puyallup and Sumner stations to Downtown Seattle, while SR-512 and I-5 place Downtown Tacoma and Joint Base Lewis-McChord roughly 20–30 minutes away.'
      }
    ]
  },
  '/cities/bothell': {
    title: 'Bothell, WA Real Estate Agent | Northshore Homes & Comps',
    description:
      'Buying or selling in Bothell, WA? Get Canyon Park, North Creek & Northshore School District pricing data & tour strategy from Lokesh "Loki" Chanana.',
    canonical: 'https://lokeshchanana.com/cities/bothell',
    ogImage: 'https://lokeshchanana.com/hero_north.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'North Sound Corridor', path: '/markets/north-sound' },
      { name: 'Bothell, WA Real Estate', path: '/cities/bothell' }
    ],
    faqs: [
      {
        question: 'Why do Eastside and tech buyers choose Bothell, WA?',
        answer:
          'Bothell offers Northshore School District access, larger residential lots in Canyon Park and North Creek, and a 15–20 minute I-405 commute to Kirkland, Bellevue, and Redmond at lower price-per-square-foot than core Eastside cities.'
      },
      {
        question: 'Does Bothell sit in King County or Snohomish County?',
        answer:
          'Bothell straddles both King County and Snohomish County. Property tax rates, permitting departments, and recording offices depend on which side of the county line a parcel falls on.'
      }
    ]
  },
  '/cities/lynnwood': {
    title: 'Lynnwood, WA Real Estate Agent & Buyer Broker | Lokesh Chanana',
    description:
      'Lynnwood & Snohomish County real estate broker for Light Rail transit homes, Meadowdale, Alderwood & Martha Lake — Lokesh "Loki" Chanana.',
    canonical: 'https://lokeshchanana.com/cities/lynnwood',
    ogImage: 'https://lokeshchanana.com/hero_north.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'North Sound Corridor', path: '/markets/north-sound' },
      { name: 'Lynnwood, WA Real Estate', path: '/cities/lynnwood' }
    ],
    faqs: [
      {
        question: 'How has Link Light Rail impacted Lynnwood, WA real estate?',
        answer:
          'Link Light Rail service at Lynnwood City Center gives homeowners traffic-free rail access to Seattle and UW, driving steady demand for both single-family homes in Meadowdale/Martha Lake and infill investment properties.'
      },
      {
        question: 'What types of properties are popular with Lynnwood buyers and investors?',
        answer:
          'Lynnwood offers a mix of transit-proximate townhomes near Lynnwood City Center, mid-century single-family homes on larger lots in Meadowdale and Picnic Point, and rental/infill opportunities across southern Snohomish County.'
      }
    ]
  },
  '/cities/federal-way': {
    title: 'Federal Way, WA Real Estate Agent | Lokesh "Loki" Chanana',
    description:
      'Federal Way, WA real estate broker for Twin Lakes, Dash Point, Lakota, Redondo & Steel Lake homes near Link Light Rail — Lokesh "Loki" Chanana.',
    canonical: 'https://lokeshchanana.com/cities/federal-way',
    ogImage: 'https://lokeshchanana.com/hero_south.jpg',
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'South Sound Hub', path: '/markets/south-sound' },
      { name: 'Federal Way, WA Real Estate', path: '/cities/federal-way' }
    ],
    faqs: [
      {
        question: 'Which Federal Way neighborhoods offer Puget Sound views, golf-course living, or Light Rail access?',
        answer:
          'Twin Lakes features golf-course communities, Dash Point, Redondo, and Dumas Bay offer Puget Sound waterfront and view properties, and Steel Lake, Mirror Lake, and Lakota provide convenient proximity to I-5 and the Federal Way Link Light Rail extension.'
      },
      {
        question: 'How is Federal Way Link Light Rail affecting local home values?',
        answer:
          'The Sound Transit Link Light Rail extension connects Federal Way directly to Sea-Tac Airport and Downtown Seattle, strengthening long-term demand for single-family homes and townhomes across South King County.'
      }
    ]
  }
};

export function buildRouteJsonLd(pathname) {
  const route = SEO_ROUTES[pathname] || SEO_ROUTES['/'];
  const items = [];

  if (route.breadcrumbs && route.breadcrumbs.length > 0) {
    items.push({
      '@context': 'https://schema.org',
      '@type': 'BreadcrumbList',
      '@id': `${route.canonical}#breadcrumb`,
      itemListElement: route.breadcrumbs.map((crumb, idx) => ({
        '@type': 'ListItem',
        position: idx + 1,
        name: crumb.name,
        item: `${SITE_URL}${crumb.path === '/' ? '/' : crumb.path}`
      }))
    });
  }

  if (route.faqs && route.faqs.length > 0) {
    items.push({
      '@context': 'https://schema.org',
      '@type': 'FAQPage',
      '@id': `${route.canonical}#faq`,
      mainEntity: route.faqs.map((faq) => ({
        '@type': 'Question',
        name: faq.question,
        acceptedAnswer: {
          '@type': 'Answer',
          text: faq.answer
        }
      }))
    });
  }

  if (route.includeVideos) {
    for (const vid of PROPERTY_TOUR_VIDEOS) {
      items.push({
        '@context': 'https://schema.org',
        '@type': 'VideoObject',
        name: vid.name,
        description: vid.description,
        thumbnailUrl: [vid.thumbnailUrl],
        uploadDate: vid.uploadDate,
        contentUrl: vid.contentUrl,
        embedUrl: vid.embedUrl
      });
    }
  }

  return items;
}
