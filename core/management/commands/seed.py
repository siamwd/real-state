"""python manage.py seed — roles, staff, and a complete demo website (artwork is generated, replace with real photos)."""
import io
import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, Permission, User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone

from . import _art

ROLES = {
    'Sales Agent': {'properties': ['property', 'propertyimage', 'category', 'location', 'amenity', 'project', 'projectimage', 'agent'],
                    'crm': ['inquiry', 'visitappointment', 'contactmessage', 'subscriber'], '_view': [('finance', 'customer')]},
    'Accountant': {'finance': ['customer', 'sale', 'installment', 'payment', 'refund'],
                   '_view': [('properties', 'property'), ('core', 'activitylog')]},
    'Content Editor': {'core': ['banner', 'blogpost', 'testimonial', 'faq', 'service'],
                       '_change': [('core', 'sitesetting')], '_view': [('properties', 'property')]},
}

CATS = [('Flat', 'ফ্ল্যাট', 'building', 'Ready & under-construction apartments', 'city', 'dusk'),
        ('Land', 'জমি', 'land', 'Residential & commercial plots', 'land', 'golden'),
        ('House', 'বাড়ি', 'home', 'Duplexes, villas & family homes', 'house', 'golden'),
        ('Office', 'অফিস', 'office', 'Commercial floors & office space', 'office', 'night')]
AREAS = {'Dhaka': [('Gulshan', 23.7925, 90.4078, 'office', 'night'), ('Banani', 23.7940, 90.4043, 'city', 'dusk'),
                   ('Dhanmondi', 23.7461, 90.3742, 'city', 'golden'), ('Bashundhara R/A', 23.8193, 90.4526, 'house', 'forest'),
                   ('Uttara', 23.8759, 90.3795, 'city', 'day'), ('Purbachal', 23.8560, 90.5330, 'land', 'golden'),
                   ('Mirpur DOHS', 23.8366, 90.3695, 'house', 'golden')],
         'Chattogram': [('Khulshi', 22.3600, 91.8090, 'house', 'dusk'), ('Agrabad', 22.3264, 91.8113, 'office', 'dusk')]}
AMENITIES = [('Lift', 'building'), ('Generator backup', 'settings'), ('Car parking', 'car'), ('24/7 security', 'shield'),
             ('Rooftop garden', 'land'), ('Gym', 'users'), ('Swimming pool', 'bath'), ('CCTV', 'eye'),
             ('Gas connection', 'check'), ('Community hall', 'users'), ('Lake view', 'compass'), ('Fire safety', 'shield')]

# title, cat, purpose, area, price, unit, size, area_unit, beds, baths, featured, art kind, palette, summary
PROPS = [
    ('The Gulshan Residences — Lake-facing 4 Bed', 'Flat', 'sale', 'Gulshan', 62500000, 'total', 3250, 'sqft', 4, 5, True, 'city', 'dusk', 'Full-floor lake-view apartment with private lift lobby and double-height living.'),
    ('Banani Skyline Apartment', 'Flat', 'sale', 'Banani', 38000000, 'total', 2450, 'sqft', 3, 4, True, 'city', 'night', 'South-facing 3-bed on the 11th floor with panoramic city views.'),
    ('Dhanmondi Lake Road Family Flat', 'Flat', 'sale', 'Dhanmondi', 21500000, 'total', 1850, 'sqft', 3, 3, False, 'city', 'golden', 'Bright corner unit minutes from Dhanmondi Lake, ready for handover.'),
    ('Modern Duplex Villa, Bashundhara', 'House', 'sale', 'Bashundhara R/A', 145000000, 'total', 6200, 'sqft', 5, 6, True, 'house', 'golden', 'Architect-designed duplex with pool, garden and staff quarters on 5 katha.'),
    ('Purbachal 5 Katha Corner Plot', 'Land', 'sale', 'Purbachal', 42000000, 'total', 5, 'katha', 0, 0, True, 'land', 'golden', 'RAJUK sector corner plot on a 40 ft road, mutation complete.'),
    ('Purbachal 3 Katha Residential Plot', 'Land', 'sale', 'Purbachal', 3200000, 'katha', 3, 'katha', 0, 0, False, 'land', 'day', 'Ready-to-build plot near the 300 ft road. Price per katha.'),
    ('Gulshan Avenue Grade-A Office Floor', 'Office', 'rent', 'Gulshan', 650000, 'month', 5400, 'sqft', 0, 4, True, 'office', 'night', 'Fully fitted open-plan floor with 6 car parks and 100% backup.'),
    ('Agrabad Commercial Office Space', 'Office', 'sale', 'Agrabad', 27500000, 'total', 2600, 'sqft', 0, 2, False, 'office', 'dusk', 'Prime Agrabad address near banks and the port, ideal HQ.'),
    ('Uttara Sector 7 Furnished Flat for Rent', 'Flat', 'rent', 'Uttara', 55000, 'month', 1600, 'sqft', 3, 3, False, 'city', 'day', 'Fully furnished family flat close to the airport and metro.'),
    ('Mirpur DOHS Independent House', 'House', 'sale', 'Mirpur DOHS', 68000000, 'total', 4200, 'sqft', 5, 5, False, 'house', 'forest', 'Quiet DOHS address with a private lawn and rooftop terrace.'),
    ('Khulshi Hill-view Bungalow', 'House', 'rent', 'Khulshi', 180000, 'month', 3800, 'sqft', 4, 4, True, 'house', 'dusk', 'Hill-view bungalow in Chattogram\'s most exclusive enclave.'),
    ('Bashundhara Block D Plot — 10 Katha', 'Land', 'sale', 'Bashundhara R/A', 95000000, 'total', 10, 'katha', 0, 0, False, 'land', 'golden', 'Rare 10-katha south-facing plot, ideal for a signature residence.'),
    ('Banani 2 Bed Serviced Apartment', 'Flat', 'rent', 'Banani', 120000, 'month', 1400, 'sqft', 2, 2, False, 'city', 'dusk', 'Serviced apartment with housekeeping, gym and rooftop lounge.'),
    ('Dhanmondi Boutique Office Suite', 'Office', 'rent', 'Dhanmondi', 220000, 'month', 2200, 'sqft', 0, 2, False, 'office', 'golden', 'Boutique office suite for studios and consultancies.'),
    ('Uttara Lakeside 4 Bed Penthouse', 'Flat', 'sale', 'Uttara', 34500000, 'total', 2900, 'sqft', 4, 4, True, 'city', 'golden', 'Duplex penthouse with a private terrace over Uttara lake.'),
    ('Gulshan 2 Classic Family House', 'House', 'sale', 'Gulshan', 320000000, 'total', 9000, 'sqft', 6, 7, False, 'house', 'golden', 'Classic family residence on 8.5 katha in Gulshan 2 diplomatic zone.'),
]

DESC = ("Set in one of the most connected neighbourhoods of {area}, this {cat} combines everyday comfort with long-term value.\n\n"
        "Generous proportions, cross-ventilation and natural light define the layout. Finishes are by a reputed developer, and "
        "every legal document — title deed, mutation, approved plan and utility connections — has been verified by our legal team.\n\n"
        "Schools, hospitals, shopping and major roads are a short drive away. Book a visit and our advisor will walk you through "
        "the property, the paperwork and flexible payment options.")

BLOG = [('How to verify land documents in Bangladesh before you buy', 'Legal Guide',
         '<p>Buying land is one of the biggest financial decisions a family makes. Here is the checklist our legal team uses on every plot.</p><h2>1. Check the CS, SA, RS and BS khatian</h2><p>The chain of records must match the seller\'s name and the dag number. Any gap needs an explanation backed by a deed.</p><h2>2. Confirm mutation (namjari)</h2><p>Mutation proves the land office recognises the current owner. Ask for the <b>DCR</b> and the latest land-tax receipt.</p><h2>3. Search for disputes</h2><ul><li>Visit the AC Land office</li><li>Check for pending cases at the local court</li><li>Speak to neighbours about boundary issues</li></ul><p>Never pay a large deposit before this check is complete.</p>'),
        ('Flat vs land: what makes a better investment in 2026?', 'Market Insight',
         '<p>Flats give you rental income from day one; land often appreciates faster but earns nothing while it sits.</p><h2>When a flat makes sense</h2><p>If you want steady rental yield of 3–5% and a ready home, a completed flat in an established area is hard to beat.</p><h2>When land makes sense</h2><p>Planned areas like Purbachal have seen strong appreciation as infrastructure arrives. Land suits patient investors.</p>'),
        ('A first-time buyer\'s guide to home loans', 'Buying Guide',
         '<p>Most banks finance up to 70% of a property\'s value for salaried buyers. Here\'s how to prepare.</p><h2>Documents you will need</h2><ul><li>NID and TIN certificate</li><li>Six months of bank statements</li><li>Salary certificate or business papers</li></ul><p>Use our EMI calculator on the homepage to estimate your monthly installment before you apply.</p>'),
        ('Five questions to ask on every site visit', 'Buying Guide',
         '<p>A site visit is your chance to see what photos cannot show.</p><ol><li>Which direction does the main living room face?</li><li>How is water supply and pressure on upper floors?</li><li>What is the generator capacity per unit?</li><li>When will the developer hand over the common areas?</li><li>Are there approved plan copies on site?</li></ol>')]


class Command(BaseCommand):
    help = 'Create roles, demo staff and demo website content'

    def add_arguments(self, parser):
        parser.add_argument('--no-demo', action='store_true')

    def img(self, kind, palette, seed, w=1600, h=1050):
        buf = io.BytesIO()
        _art.render(kind, palette, w, h, seed).save(buf, 'JPEG', quality=84, optimize=False, progressive=True)
        return ContentFile(buf.getvalue(), name=f'{kind}-{palette}-{seed}.jpg')

    def plan(self, seed, beds):
        buf = io.BytesIO()
        _art.floorplan(seed, beds).save(buf, 'PNG')
        return ContentFile(buf.getvalue(), name=f'floorplan-{seed}.png')

    def handle(self, *a, **o):
        self.roles()
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser('admin', 'admin@example.com', 'Admin@12345', first_name='Site', last_name='Admin')
        self.stdout.write(self.style.SUCCESS('Roles + admin ready  (admin / Admin@12345)'))
        if o['no_demo']:
            return
        from properties.models import Property
        if Property.objects.exists():
            self.stdout.write('Demo data already exists — skipped.')
            return
        random.seed(7)
        self.demo()

    def roles(self):
        for name, spec in ROLES.items():
            g, _ = Group.objects.get_or_create(name=name)
            perms = []
            for app, models in spec.items():
                if app == '_view':
                    perms += [Permission.objects.get(content_type__app_label=a, codename=f'view_{m}') for a, m in models]
                elif app == '_change':
                    perms += [Permission.objects.get(content_type__app_label=a, codename=f'{x}_{m}') for a, m in models for x in ('view', 'change')]
                else:
                    perms += list(Permission.objects.filter(content_type__app_label=app, content_type__model__in=models))
            g.permissions.set(perms)

    def demo(self):
        from core.models import FAQ, Banner, BlogPost, Service, SiteSetting, Testimonial
        from crm.models import ContactMessage, Inquiry, VisitAppointment
        from finance.models import Customer, Payment, Sale
        from properties.models import Agent, Amenity, Category, Location, Project, ProjectImage, Property, PropertyImage
        now, today = timezone.now(), timezone.localdate()

        for u, g, fn in [('agent', 'Sales Agent', 'Rafi'), ('accounts', 'Accountant', 'Nusrat'), ('editor', 'Content Editor', 'Tanvir')]:
            user = User.objects.create_user(u, f'{u}@example.com', 'Demo@12345', first_name=fn, is_staff=True)
            user.groups.add(Group.objects.get(name=g))
        agent = User.objects.get(username='agent')
        admin = User.objects.get(username='admin')

        s = SiteSetting.get()
        s.about_text = ('Dhaka Prime Estates began with a simple idea: buying a home in Bangladesh should feel safe, transparent and even enjoyable.\n\n'
                        'For nearly two decades we have helped families, investors and companies find flats, plots, houses and offices across Dhaka and Chattogram. '
                        'Every listing is verified by our in-house legal team, every visit is accompanied by an advisor, and every taka is accounted for with clear receipts.\n\n'
                        'Today we are a team of 40 advisors, lawyers and engineers — and our proudest number is still the families who come back to us for their second home.')
        s.facebook, s.instagram, s.youtube, s.linkedin = 'https://facebook.com/', 'https://instagram.com/', 'https://youtube.com/', 'https://linkedin.com/'
        s.save()

        for i, (t, hl, eb, sub, k, p) in enumerate([
            ('Find a place that feels like home', 'home', 'Verified homes across Bangladesh', 'Handpicked flats, plots, villas and offices — every title checked, every visit accompanied.', 'city', 'dusk'),
            ('Live above the city lights', 'city lights', 'Luxury apartments · Gulshan & Banani', 'Penthouses and lake-view residences in Dhaka\'s most prestigious addresses.', 'office', 'night'),
            ('Build your legacy on solid ground', 'solid ground', 'RAJUK plots · Purbachal & Bashundhara', 'Mutation-complete residential and commercial plots with flexible installments.', 'land', 'golden')]):
            Banner.objects.create(title=t, highlight=hl, eyebrow=eb, subtitle=sub, order=i, image=self.img(k, p, 100 + i, 1920, 1100))

        cats = {}
        for i, (n, bn, ic, d, k, p) in enumerate(CATS):
            cats[n] = Category.objects.create(name=n, name_bn=bn, icon=ic, description=d, order=i, image=self.img(k, p, 200 + i, 900, 1200))
        areas = {}
        for city, rows in AREAS.items():
            c = Location.objects.create(name=city, order=0 if city == 'Dhaka' else 1)
            for j, (n, lat, lng, k, p) in enumerate(rows):
                areas[n] = (Location.objects.create(name=n, parent=c, is_popular=city == 'Dhaka' and j < 6, order=j,
                                                    image=self.img(k, p, 300 + j + len(n), 1200, 900)), lat, lng)
        amen = [Amenity.objects.create(name=n, icon=ic) for n, ic in AMENITIES]

        team = []
        for i, (n, dsg, sp, yrs, deals) in enumerate([
                ('Rafiqul Islam', 'Head of Sales', 'Luxury flats · Gulshan, Banani', 16, 420),
                ('Nabila Hossain', 'Senior Property Advisor', 'Family homes · Dhanmondi, Uttara', 9, 210),
                ('Tahmid Chowdhury', 'Land & Investment Specialist', 'RAJUK plots · Purbachal, Bashundhara', 11, 185),
                ('Shirin Akter', 'Commercial Leasing Lead', 'Office space · Gulshan Avenue, Agrabad', 8, 140),
                ('Arman Kabir', 'NRB Client Advisor', 'Remote buying for Bangladeshis abroad', 6, 95)]):
            team.append(Agent.objects.create(name=n, designation=dsg, specialties=sp, years_experience=yrs, deals_closed=deals, order=i,
                                             phone=f'+88017{11223344 + i * 1111}', whatsapp=f'88017{11223344 + i * 1111}', email=f"{n.split()[0].lower()}@example.com",
                                             rating=Decimal(str(round(4.7 + (i % 3) / 10, 1))),
                                             bio=f'{n.split()[0]} has spent {yrs} years helping families and investors with {sp.split("·")[0].strip().lower()}. '
                                                 'Known for patient advice, honest pricing and staying with clients well after handover.'))
        projs = []
        for i, (n, dev, st, area, pf, pt, sizes, units, floors, land, hand, prog, kind, pal, summ) in enumerate([
                ('Prime Lakeview Tower', 'Dhaka Prime Developments', 'ongoing', 'Gulshan', 52000000, 95000000, '2,800 – 4,600 sqft', 36, 18, '22 katha', 'Dec 2027', 64, 'office', 'night', 'An 18-storey lake-facing residential tower with sky lounge and infinity pool.'),
                ('Green Courtyard Residences', 'Shanta Living', 'ready', 'Dhanmondi', 19500000, 31000000, '1,650 – 2,400 sqft', 48, 12, '18 katha', 'Ready', 100, 'city', 'golden', 'Ready-to-move family apartments around a landscaped central courtyard.'),
                ('Purbachal Riverside Township', 'Prime Land Ltd.', 'upcoming', 'Purbachal', 3000000, 4500000, '3 – 10 katha plots', 220, None, '40 bigha', 'Mar 2028', 12, 'land', 'golden', 'Gated plotted township with river frontage, wide roads and a club house.'),
                ('Bashundhara Garden Villas', 'Assure Homes', 'ongoing', 'Bashundhara R/A', 85000000, 160000000, '5,200 – 7,800 sqft', 14, 3, '3 bigha', 'Jun 2027', 41, 'house', 'forest', 'Fourteen private villas with gardens, pools and staff quarters.')]):
            loc, lat, lng = areas[area]
            pr = Project.objects.create(name=n, developer=dev, status=st, location=loc, address=f'Plot {i + 12}, {area}', summary=summ,
                                        description=summ + '\n\n' + DESC.format(area=area, cat='development'), price_from=pf, price_to=pt, unit_sizes=sizes,
                                        total_units=units, floors=floors, land_area=land, handover=hand, progress=prog,
                                        latitude=Decimal(str(lat)), longitude=Decimal(str(lng)), cover=self.img(kind, pal, 900 + i),
                                        video_url='https://www.youtube.com/watch?v=ScMzIvxBSi4' if i == 0 else '')
            pr.amenities.set(random.sample(amen, 6))
            for j, pp in enumerate([x for x in ('dusk', 'golden', 'day', 'night') if x != pal][:3]):
                ProjectImage.objects.create(project=pr, image=self.img(kind, pp, 950 + i * 10 + j), order=j)
            if kind != 'land':
                for j, b in enumerate((3, 4)):
                    ProjectImage.objects.create(project=pr, kind='floor', image=self.plan(990 + i * 10 + j, b), caption=f'Type {"AB"[j]} · {b} bed', order=j)
            projs.append(pr)
        NEARBY = {'Gulshan': 'school | International School Dhaka | 1.2 km\nhospital | United Hospital | 1.8 km\nmall | Gulshan Pink City | 0.9 km\npark | Gulshan Lake Park | 0.3 km\ntransport | Gulshan 2 Circle | 0.7 km',
                  'Banani': 'school | Banani Bidyaniketan | 0.6 km\nhospital | Banani Clinic | 0.8 km\nmall | Banani Super Market | 0.5 km\ntransport | Banani Rail Station | 1.4 km',
                  'Dhanmondi': 'school | Scholastica | 0.8 km\nhospital | Labaid Hospital | 1.1 km\npark | Dhanmondi Lake | 0.2 km\nmall | Shimanto Square | 1.5 km\nmosque | Taqwa Mosque | 0.4 km',
                  'Uttara': 'school | Uttara High School | 0.7 km\nhospital | Uttara Adhunik Hospital | 1.6 km\ntransport | Uttara North Metro | 1.0 km\npark | Uttara Lake | 0.4 km',
                  'Bashundhara R/A': 'school | NSU & IUB | 1.5 km\nhospital | Evercare Hospital | 1.2 km\nmall | Jamuna Future Park | 2.3 km\nmosque | Bashundhara Central Mosque | 0.6 km',
                  'Purbachal': 'transport | 300 ft Expressway | 0.5 km\npark | Purbachal Central Park | 1.8 km\nhospital | Upcoming General Hospital | 2.5 km'}
        props = []
        for i, (title, cat, purpose, area, price, unit, size, aunit, beds, baths, feat, kind, pal, summary) in enumerate(PROPS):
            loc, lat, lng = areas[area]
            p = Property.objects.create(
                title=title, category=cats[cat], purpose=purpose, location=loc, address=f'House {random.randint(3, 60)}, Road {random.randint(2, 120)}',
                price=price, price_unit=unit, area_size=size, area_unit=aunit, bedrooms=beds, bathrooms=baths,
                balconies=beds and random.randint(1, 3), parking=0 if cat == 'Land' else random.randint(1, 3),
                floor='' if cat in ('Land', 'House') else f'{random.randint(3, 14)}th', total_floors=None if cat == 'Land' else random.randint(6, 18),
                facing=random.choice(['south', 'east', 'south-east', 'north']), handover=random.choice(['Ready', 'Ready', 'Jun 2027', 'Dec 2026']) if cat != 'Land' else '',
                road_width='40 ft' if cat == 'Land' else '', summary=summary, description=DESC.format(area=area, cat=cat.lower()),
                latitude=Decimal(str(round(lat + random.uniform(-.006, .006), 6))), longitude=Decimal(str(round(lng + random.uniform(-.006, .006), 6))),
                is_featured=feat, views=random.randint(40, 900), agent=team[i % len(team)],
                project=projs[{'Gulshan': 0, 'Dhanmondi': 1, 'Purbachal': 2, 'Bashundhara R/A': 3}[area]] if area in ('Gulshan', 'Dhanmondi', 'Purbachal', 'Bashundhara R/A') and i % 2 == 0 else None,
                nearby=NEARBY.get(area, 'hospital | City Hospital | 1.5 km\nschool | Model School | 1 km'), video_url='https://www.youtube.com/watch?v=ScMzIvxBSi4' if i in (0, 3) else '',
                cover=self.img(kind, pal, 400 + i))
            p.amenities.set(random.sample(amen[:10] if cat != 'Land' else amen[2:4] + amen[10:], k=min(7, 4 if cat == 'Land' else 7)))
            for j, pp in enumerate([x for x in ('dusk', 'golden', 'day', 'night', 'forest') if x != pal][:3]):
                PropertyImage.objects.create(property=p, image=self.img(kind, pp, 500 + i * 10 + j), order=j)
            if beds:
                PropertyImage.objects.create(property=p, kind='floor', image=self.plan(800 + i, beds), caption=f'{beds} bed layout', order=9)
            Property.objects.filter(pk=p.pk).update(created_at=now - timedelta(days=len(PROPS) - i))
            props.append(p)

        for i, (t, ic, sm) in enumerate([
            ('Buy with confidence', 'key', 'Shortlists, site visits, negotiation and registration — handled by one dedicated advisor.'),
            ('Legal verification', 'shield', 'Title, mutation, RAJUK approvals and litigation checks before you pay a single taka.'),
            ('Sell or rent faster', 'chart', 'Professional photos, pricing analysis and qualified buyers from our 20,000+ database.'),
            ('Installments & loans', 'wallet', 'Flexible developer installments and bank-loan pre-approval with partner banks.')]):
            Service.objects.create(title=t, icon=ic, summary=sm, order=i, description='Our team handles every step and keeps you updated through WhatsApp and email.')
        for n, d, q in [('Farhana & Imran Chowdhury', 'Bought a flat in Banani', 'They checked every document we were worried about and found us a home within our budget in three weeks. The installment plan made it possible.'),
                        ('Dr. Mahbub Alam', 'Purchased a plot in Purbachal', 'As an expat, I needed someone I could trust completely. Every payment came with a receipt and every question got an answer the same day.'),
                        ('Sadia Rahman', 'Rented an office in Gulshan', 'We moved our 60-person team in four weeks. The advisor negotiated the fit-out and the landlord terms for us.'),
                        ('Kamal Hossain', 'Sold a house in Dhanmondi', 'Fair valuation, genuine buyers and zero drama. They sold our family home for more than we expected.'),
                        ('Nadia Islam', 'First-time buyer, Uttara', 'The EMI calculator and loan support made buying our first home feel possible.')]:
            Testimonial.objects.create(name=n, designation=d, quote=q, rating=5)
        for i, (q, an) in enumerate([
            ('Are all listings verified?', 'Yes. Our legal team checks ownership documents, mutation and approvals before a listing goes live. You can review copies during your site visit.'),
            ('Do you charge buyers a fee?', 'Our service fee is agreed in writing before any deal. There are no hidden charges, and site visits are always free.'),
            ('Can I pay in installments?', 'Many projects offer developer installments. We also arrange bank-loan pre-approval with partner banks — use the EMI calculator to plan.'),
            ('How do I book a site visit?', 'Use “Book a visit” on any property page or the homepage. We confirm by phone within two working hours, Saturday to Thursday.'),
            ('Can expatriate Bangladeshis buy remotely?', 'Yes. We handle video tours, power-of-attorney paperwork and secure payments, and send you receipts for every transaction.'),
            ('Which areas do you cover?', 'All major areas of Dhaka and Chattogram, including Gulshan, Banani, Dhanmondi, Bashundhara, Uttara, Purbachal and Khulshi.'),
            ('What documents should I check before buying land?', 'CS/SA/RS/BS khatians, mutation (namjari), DCR, land-tax receipts and a litigation search. Read our journal guide for a full checklist.')]):
            FAQ.objects.create(question=q, answer=an, order=i, show_on_home=i < 5)
        for i, (t, c, body) in enumerate(BLOG):
            post = BlogPost.objects.create(title=t, category=c, body=body, excerpt=body.split('</p>')[0].replace('<p>', '')[:280],
                                           cover=self.img(['land', 'city', 'house', 'office'][i], ['golden', 'dusk', 'forest', 'day'][i], 700 + i, 1400, 800))
            BlogPost.objects.filter(pk=post.pk).update(published_at=now - timedelta(days=4 + i * 9))

        names = ['Arif Hasan', 'Tasnim Akter', 'Rakib Ahmed', 'Mehjabin Sultana', 'Shafiq Rahman', 'Lamia Chowdhury', 'Jahid Islam',
                 'Rumana Begum', 'Fahim Kabir', 'Sharmin Nahar', 'Tanvir Alam', 'Nabila Haque']
        sts = ['new', 'new', 'new', 'contacted', 'contacted', 'negotiating', 'won', 'lost']
        for i in range(34):
            inq = Inquiry.objects.create(property=random.choice(props + [None]), name=random.choice(names), phone=f'0171{random.randint(1000000, 9999999)}',
                                         email='', budget=random.choice(['', '1-2 Cr', '50 Lac', '30k/month']), message='I would like more details and a visit this week.',
                                         status=random.choice(sts), assigned_to=agent if i % 2 else None)
            Inquiry.objects.filter(pk=inq.pk).update(created_at=now - timedelta(days=random.randint(0, 29), hours=random.randint(0, 10)))
        for i in range(9):
            VisitAppointment.objects.create(property=random.choice(props), name=random.choice(names), phone=f'0181{random.randint(1000000, 9999999)}',
                                            date=today + timedelta(days=random.randint(-5, 10)), time_slot=random.choice(['10:00', '11:30', '15:00', '16:30']),
                                            status=random.choice(['pending', 'pending', 'confirmed', 'completed']), agent=agent)
        from crm.models import Subscriber
        for e, pu, cat in [('nadia@example.com', 'sale', 'Flat'), ('investor@example.com', 'sale', 'Land'), ('hr@acme.example.com', 'rent', 'Office')]:
            Subscriber.objects.create(email=e, purpose=pu, category=cats[cat])
        for n, sub in [('Mahfuz Karim', 'Selling my flat in Mohammadpur'), ('Ayesha Siddika', 'Partnership with your agency'), ('Rezaul Haque', 'Question about installments')]:
            ContactMessage.objects.create(name=n, phone='01911223344', email='demo@example.com', subject=sub, message='Hello, please call me back at your convenience. Thank you.')

        # ---------- customer accounts ----------
        c1 = Customer.objects.create(name='Imran Chowdhury', phone='01711000111', email='imran@example.com', nid='1990123456789', address='House 5, Road 11, Banani')
        c2 = Customer.objects.create(name='Dr. Mahbub Alam', phone='01811000222', email='mahbub@example.com', address='Toronto, Canada')
        c3 = Customer.objects.create(name='Sadia Rahman', phone='01911000333', address='Gulshan 1, Dhaka')
        acc = User.objects.get(username='accounts')

        def deal(cust, prop, d0, discount, booking, n, paid_list, type_='sale'):
            sale = Sale.objects.create(type=type_, customer=cust, property=prop, sale_date=d0, total_price=prop.price, discount=discount,
                                       booking_amount=booking, installment_count=n, created_by=admin)
            sale.build_schedule()
            for d, amt, m, txn in paid_list:
                Payment.objects.create(sale=sale, date=d, amount=amt, method=m, transaction_id=txn, received_by=acc)
            sale.refresh_status()
            Property.objects.filter(pk=prop.pk).update(status='sold' if sale.status == 'completed' else ('rented' if type_ == 'rent' else 'booked'))
            return sale

        p_banani, p_purb, p_dhan = props[1], props[4], props[2]
        deal(c1, p_banani, today - timedelta(days=200), 1000000, 7000000, 12,
             [(today - timedelta(days=200), 7000000, 'bank', 'TT-88213'), (today - timedelta(days=170), 2500000, 'cheque', 'CHQ-004512'),
              (today - timedelta(days=140), 2500000, 'bank', 'TT-88901'), (today - timedelta(days=110), 2500000, 'bkash', 'BK8XQ2LM1'),
              (today - timedelta(days=80), 1200000, 'cash', '')])
        deal(c2, p_purb, today - timedelta(days=95), 0, 10000000, 8,
             [(today - timedelta(days=95), 10000000, 'bank', 'SWIFT-55102'), (today - timedelta(days=64), 4000000, 'bank', 'SWIFT-55377'),
              (today - timedelta(days=33), 4000000, 'bank', 'SWIFT-55640'), (today - timedelta(days=2), 4000000, 'bank', 'SWIFT-55912')])
        deal(c3, p_dhan, today - timedelta(days=20), 500000, 21000000, 0,
             [(today - timedelta(days=20), 21000000, 'bank', 'RTGS-77120')])
        self.stdout.write(self.style.SUCCESS(f'Demo data created: {len(props)} properties. Staff: agent / accounts / editor (Demo@12345)'))
