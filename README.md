# Dhaka Prime Estates — Real Estate Platform (Django + SQLite)

A real-estate website with three parts:
- **Public site:** homepage, listings, search, gallery, maps, comparison, visit booking, blog and FAQ.
- **Admin portal:** listings, leads, website content, SEO and staff, with role-based access and an audit log.
- **Customer accounts:** deals, installment schedules, payments, refunds, receipts, ledgers and due reports.

## Run it

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed            # roles + demo data (skip demo with --no-demo)
python manage.py runserver
```

- Website: http://127.0.0.1:8000/
- Admin portal: http://127.0.0.1:8000/portal/

The included `db.sqlite3` and `media/` folder are already seeded.

| Login | Password | Role / access |
|---|---|---|
| admin | Admin@12345 | Superuser: everything |
| agent | Demo@12345 | Sales Agent: properties, categories, locations, inquiries, visits, messages |
| accounts | Demo@12345 | Accountant: customers, deals, payments, refunds, reports |
| editor | Demo@12345 | Content Editor: banners, blog, testimonials, FAQ, services, SEO settings |

**Change all passwords before going live.**

**CSS:** `static/css/app.css` is pre-built, so Node is not needed to run the site. After editing templates, rebuild it with `npm install && npm run build:css`.

**Production:** set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0` and `DJANGO_ALLOWED_HOSTS`, run `python manage.py collectstatic`, and serve `/media/` and `/static/` from your web server.

## v2 — Motion & UX layer

The public site now runs on a motion engine (`static/js/motion.js`). It uses **GSAP 3 + ScrollTrigger** for animation, **Lenis** for smooth scrolling and **Leaflet** for maps. All three are vendored in `static/vendor/`, so there are no CDN dependencies. Effects are applied by adding `data-` attributes to any element:

| Attribute | Effect |
|---|---|
| `data-split` | Headline words rise out of a mask |
| `.reveal` / `data-reveal` | Batched fade-up as elements enter |
| `data-clip="up\|left\|right\|center"` | Image wipes in with clip-path and a slow zoom-out |
| `data-parallax=".15"` | Element drifts at its own scroll speed |
| `data-highlight` | Paragraph words light up as you scroll |
| `data-hscroll` + `data-track` | Section pins and scrolls sideways (desktop) |
| `data-stack` + `data-stack-card` | Sticky cards stack and recede |
| `data-velocity` | Marquee skews and speeds up with scroll velocity |
| `data-magnetic=".3"` | Element is pulled toward the pointer |
| `data-tilt` | 3D tilt on hover |
| `data-cursor="View"` | Custom cursor shows a label |
| `data-count` / `data-progress` | Number counts up / bar fills on enter |

The engine also provides:
- Preloader (first visit per session)
- Page-transition curtain
- Scroll progress bar
- Header that hides on scroll down and returns on scroll up
- Animated mobile drawer
- Hero that shrinks into a rounded window as you scroll

**Accessibility:** with *prefers-reduced-motion*, every effect is switched off and content shows instantly. If scripts fail to load, a 4-second safety net reveals the page. The custom cursor, magnetic and tilt effects run only on mouse or trackpad devices.

**New in v2:**
- Advisors (team page and profiles, linked to listings)
- New projects / developments (progress, floor plans, brochure, units, enquiry form)
- Map search (`?view=map`, price pins synced with the list) and a homepage map explorer
- Saved shortlist (♥) and recently viewed
- Instant search suggestions
- Property alerts and newsletter (`Subscriber`, matching-listings counter in the portal)
- Floor plans and "What's nearby" on properties
- EMI calculator on sale listings

Map tiles come from CARTO / OpenStreetMap (free with attribution). For heavy traffic, use your own tile key.

## Features

**Public website (no login)**
- Homepage with 13 sections:
  - Hero: rotating banner slider, Buy / Rent / All search panel, popular areas, animated stats
  - Trust marquee
  - Category tiles (Flat ফ্ল্যাট, Land জমি, House বাড়ি, Office অফিস)
  - Featured-properties carousel
  - Neighbourhood grid
  - Why us / services
  - 4-step process
  - Latest listings
  - Home-loan EMI calculator
  - Testimonials
  - Visit-booking form
  - Journal
  - FAQ
- **Advanced search:** keyword, buy/rent, type, city or area, price range or budget preset, beds, baths, size, amenities, available-only. Six sort options, grid or list view.
- **Property detail:** photo mosaic with full-screen lightbox (swipe and keyboard), key facts, details, amenities, YouTube or uploaded video, Google Map, Call / WhatsApp buttons, visit-booking and inquiry forms, share, compare, similar properties.
- **Compare:** up to 4 properties side by side, including price per unit and amenities.
- About, Services, Blog (categories), FAQ (FAQ schema), Contact (map, form, WhatsApp) and a 404 page.
- **SEO:** per-page title and description, canonical URLs, Open Graph, JSON-LD (RealEstateListing, RealEstateAgent, BlogPosting, FAQPage), `sitemap.xml`, `robots.txt`, optional Google Analytics.
- Lead forms have a honeypot anti-spam field, Bangladeshi phone validation, no past dates, and no Fridays for visits.

**Admin portal (`/portal/`, staff only)**
- **Security:** login lockout after 5 failed attempts (15 minutes), session-only login unless "Keep me signed in" is ticked, and `noindex` on all portal pages.
- **Dashboard:** KPIs, inquiries over 30 days, lead pipeline, collections over 6 months, upcoming visits, most-viewed listings, and quick status changes.
- **Properties:** add, edit and delete with grouped forms, multi-image upload with preview, reorder, set cover, delete image, video URL or upload, SEO fields, and a one-click featured toggle.
- Featured manager, plus category, location (city → area) and amenity management.
- **Leads:** inquiries (status, assigned agent, notes), visit appointments (status, agent, internal note), contact messages (marked read on open).
- **Website content:** homepage banners, blog (rich-text editor), testimonials, services, FAQ.
- **SEO & website settings:** brand, contact, social links, homepage numbers, meta tags, analytics.
- **Staff users and roles:** Django groups with per-model permissions. The sidebar shows only what each user may open.
- **Activity log:** every create, update, delete, payment, refund, cancellation and login, with before/after values and IP address.

**Customer accounts (taka tracking)**
- **Customer:** profile with NID and a printable statement of account (running balance).
- **Deal:** sale or rent agreement with discount and booking money. An installment schedule (monthly, quarterly, half-yearly or yearly) is generated automatically. The property status updates itself (Booked, Rented, Sold, Available).
- **Payments:** method (Cash, Bank, Cheque, bKash, Nagad, Rocket, Card) and transaction ID (required for non-cash). Payments can't exceed the amount due, and each one gets a printable receipt (`MR…`).
- **Refunds and cancellation:** both need a reason. Cancelling a deal zeroes the due and makes the property available again.
- **Reports:**
  - Collection report: by date range and method, gross − refunds = net
  - Dues & overdue report: next installment due and a WhatsApp reminder link

### Accounting rules (`finance/models.py`)

All reports use these same rules:

```
net price   = total price − discount
paid        = Σ payments − Σ refunds
due         = net price − paid          (cancelled deal → 0)
installment = paid is applied oldest-first (FIFO) → Paid / Partial / Overdue / Upcoming
collection  = payments by payment date − refunds by refund date (cash basis)
```

**Example:** net price ৳9,00,000, booking ৳3,00,000, then 3 × ৳2,00,000. A payment of ৳4,00,000 covers the booking in full plus ৳1,00,000 of installment 1, so installment 1 is *Overdue* (৳1,00,000 balance) if its date has passed.

## Images

The demo artwork (skylines, villas, plots) is generated by `core/management/commands/_art.py` so the project runs offline. Replace it with real photography from the portal: banners at 1920×1080 or larger, property photos at 1600×1050.
