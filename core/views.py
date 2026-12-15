from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from crm.forms import AppointmentForm, ContactForm
from properties.models import Agent, Category, Location, Project, Property
from properties.views import BUDGETS

from .models import FAQ, Banner, BlogPost, Service, SiteSetting, Testimonial


STEPS = [
    ('01', 'Tell us what you need', 'Share your budget, preferred areas and must-haves. A dedicated advisor shortlists verified options.', 'search'),
    ('02', 'Visit with an expert', 'We schedule viewings around you, with free pick-up and every document ready for review.', 'car'),
    ('03', 'Verify & negotiate', 'Our legal team checks title, mutation and approvals while we negotiate the best price.', 'shield'),
    ('04', 'Sign & move in', 'Flexible installment plans, bank-loan support and a smooth registration and handover.', 'key'),
]
# key, label, min, max, step, default, format
EMI_FIELDS = [
    ('price', 'Property price', 2000000, 100000000, 500000, 15000000, 'bdt'),
    ('down', 'Down payment', 10, 80, 5, 30, 'pct'),
    ('rate', 'Interest rate (yearly)', 6, 16, 0.25, 9.5, 'rate'),
    ('years', 'Loan tenure', 5, 25, 1, 20, 'yrs'),
]


def home(request):
    pub = Property.objects.public()
    visit_form = AppointmentForm(prefix='visit')
    if request.method == 'POST':
        visit_form = AppointmentForm(request.POST, prefix='visit')
        if visit_form.is_valid():
            obj = visit_form.save(commit=False)
            obj.property = Property.objects.filter(pk=request.POST.get('property') or 0).first()
            obj.save()
            messages.success(request, f'Visit booked for {obj.date:%d %B} at {obj.get_time_slot_display()}. We will call to confirm.')
            return redirect(reverse('home') + '#book-visit')
    cats = list(Category.objects.annotate(n=Count('properties', filter=Q(properties__is_published=True))))
    st = SiteSetting.get()
    areas = Location.objects.filter(is_popular=True, parent__isnull=False).annotate(
        n=Count('properties', filter=Q(properties__is_published=True)))[:6]
    return render(request, 'public/home.html', {
        'banners': Banner.objects.filter(is_active=True),
        'categories': cats,
        'featured': pub.filter(is_featured=True).select_related('agent').prefetch_related('images')[:7],
        'latest': pub.exclude(is_featured=True).prefetch_related('images')[:6] or pub[:6],
        'areas': areas,
        'cities': Location.objects.filter(parent__isnull=True).prefetch_related('children'),
        'services': Service.objects.filter(is_active=True)[:4],
        'testimonials': Testimonial.objects.filter(is_active=True)[:6],
        'faqs': FAQ.objects.filter(is_active=True, show_on_home=True)[:5],
        'posts': BlogPost.objects.filter(is_published=True)[:3],
        'budgets': BUDGETS, 'visit_form': visit_form,
        'all_props': Property.objects.filter(is_published=True, status='available').only('id', 'title')[:50],
        'live_count': pub.filter(status='available').count(),
        'steps': STEPS, 'emi_fields': EMI_FIELDS,
        'projects': Project.objects.filter(is_published=True, is_featured=True).select_related('location__parent')[:3],
        'team': Agent.objects.filter(is_active=True)[:4],
        'listings': list(pub.filter(purpose='sale').prefetch_related('images')[:4]) + list(pub.filter(purpose='rent').prefetch_related('images')[:4]),
        'marquee': list(Location.objects.filter(parent__isnull=False).values_list('name', flat=True)),
        'hero_pick': pub.filter(is_featured=True).prefetch_related('images').first(),
        'purpose_tabs': [('sale', 'Buy'), ('rent', 'Rent'), ('', 'All')],
        'latest_tabs': [('all', 'All'), ('sale', 'For sale'), ('rent', 'For rent')],
        'hero_stats': [(pub.filter(status='available').count(), 'Live listings'), (st.properties_sold, 'Homes sold'),
                       (st.happy_clients, 'Happy families'), (st.years_experience, 'Of trust')],
        'mani_stats': [(st.properties_sold, 'Homes sold', '+'), (st.happy_clients, 'Families served', '+'),
                       (40, 'Advisors & lawyers', '+'), (98, 'Would recommend us', '%')],
        'steps_img': [(*row, img) for row, img in zip(STEPS, [c.image.url if c.image else '' for c in cats] + [''] * 4)],
        'visit_points': [('car', 'Free pick-up & drop', 'Within Dhaka city for serious buyers.'),
                         ('file', 'Documents on site', 'Review deed, mutation and approvals on the spot.'),
                         ('clock', 'Confirmed within 2 hours', SiteSetting.get().office_hours)],
    })


def about(request):
    from django.contrib.humanize.templatetags.humanize import intcomma
    st = SiteSetting.get()
    return render(request, 'public/about.html', {
        'about_stats': [(f'{st.years_experience}+', 'Years'), (f'{intcomma(st.properties_sold)}+', 'Properties sold'),
                        (f'{intcomma(st.happy_clients)}+', 'Happy clients'), (Property.objects.filter(is_published=True).count(), 'Live listings')],
        'values': [('shield', 'Verified, always', 'Every listing passes a title, mutation and approval check before it goes live.'),
                   ('scale', 'Transparent pricing', 'One clear service fee, agreed in writing. No hidden charges, ever.'),
                   ('users', 'People first', 'A dedicated advisor from first call to handover — and after.')],
        'services': Service.objects.filter(is_active=True),
                                                 'testimonials': Testimonial.objects.filter(is_active=True)[:3],
                                                 'meta_title': 'About us | '})


def services(request):
    return render(request, 'public/services.html', {'services': Service.objects.filter(is_active=True),
                                                    'faqs': FAQ.objects.filter(is_active=True)[:4], 'meta_title': 'Services | '})


def faq(request):
    return render(request, 'public/faq.html', {'faqs': FAQ.objects.filter(is_active=True), 'meta_title': 'FAQ | '})


def blog_list(request):
    qs = BlogPost.objects.filter(is_published=True)
    cat = request.GET.get('category')
    if cat:
        qs = qs.filter(category=cat)
    page = Paginator(qs, 9).get_page(request.GET.get('page'))
    cats = BlogPost.objects.filter(is_published=True).values_list('category', flat=True).distinct()
    return render(request, 'public/blog_list.html', {'page': page, 'cats': cats, 'cat': cat, 'meta_title': 'Blog & guides | '})


def blog_detail(request, slug):
    post = get_object_or_404(BlogPost, slug=slug, is_published=True)
    more = BlogPost.objects.filter(is_published=True).exclude(pk=post.pk)[:3]
    return render(request, 'public/blog_detail.html', {
        'post': post, 'more': more, 'meta_title': (post.meta_title or post.title) + ' | ',
        'meta_description': post.meta_description or post.excerpt, 'og_image': post.cover.url if post.cover else ''})


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Message received — we usually reply within a few working hours.')
        return redirect('contact')
    st = SiteSetting.get()
    rows = [('phone', 'Call us', st.phone, f'tel:{st.phone}'), ('mail', 'Email', st.email, f'mailto:{st.email}'),
            ('pin', 'Office', st.address, ''), ('clock', 'Office hours', st.office_hours, '')]
    return render(request, 'public/contact.html', {'form': form, 'contact_rows': rows, 'meta_title': 'Contact us | '})


def robots(request):
    return HttpResponse(f"User-agent: *\nDisallow: /portal/\nSitemap: {request.build_absolute_uri('/sitemap.xml')}\n",
                        content_type='text/plain')


def not_found(request, exception=None):
    return render(request, 'public/404.html', {'meta_title': 'Page not found | '}, status=404)
