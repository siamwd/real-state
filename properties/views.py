from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from crm.forms import AppointmentForm, InquiryForm

from .models import Amenity, Category, Location, Property

SORTS = {'new': '-created_at', 'price_asc': 'price', 'price_desc': '-price', 'popular': '-views', 'area': '-area_size'}
BUDGETS = [('', 'Any budget'), ('0-5000000', 'Under ৳50 Lac'), ('5000000-10000000', '৳50 Lac – 1 Cr'),
           ('10000000-30000000', '৳1 – 3 Cr'), ('30000000-', '৳3 Cr+')]
RENT_BUDGETS = [('', 'Any rent'), ('0-30000', 'Under ৳30k'), ('30000-80000', '৳30k – 80k'), ('80000-200000', '৳80k – 2 Lac'), ('200000-', '৳2 Lac+')]


def _dec(v):
    try:
        return Decimal(v) if v not in (None, '') else None
    except InvalidOperation:
        return None


def search_properties(params):
    qs = Property.objects.public()
    q = params.get('q', '').strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(address__icontains=q) | Q(location__name__icontains=q) |
                       Q(location__parent__name__icontains=q) | Q(code__iexact=q))
    if params.get('purpose') in ('sale', 'rent'):
        qs = qs.filter(purpose=params['purpose'])
    if params.get('type'):
        qs = qs.filter(category__slug=params['type'])
    if params.get('location'):
        qs = qs.filter(Q(location__slug=params['location']) | Q(location__parent__slug=params['location']))
    budget = params.get('budget', '')
    lo, hi = _dec(params.get('min_price')), _dec(params.get('max_price'))
    if budget and '-' in budget:
        a, b = budget.split('-', 1)
        lo, hi = _dec(a) if lo is None else lo, _dec(b) if hi is None else hi
    if lo is not None:
        qs = qs.filter(price__gte=lo)
    if hi is not None:
        qs = qs.filter(price__lte=hi)
    for key, field in (('beds', 'bedrooms'), ('baths', 'bathrooms')):
        if params.get(key, '').isdigit():
            qs = qs.filter(**{f'{field}__gte': int(params[key])})
    if _dec(params.get('min_area')) is not None:
        qs = qs.filter(area_size__gte=_dec(params['min_area']))
    if _dec(params.get('max_area')) is not None:
        qs = qs.filter(area_size__lte=_dec(params['max_area']))
    if params.get('status') == 'available':
        qs = qs.filter(status='available')
    amen = [a for a in params.getlist('amenity') if a.isdigit()] if hasattr(params, 'getlist') else []
    for a in amen:
        qs = qs.filter(amenities__id=a)
    if params.get('featured'):
        qs = qs.filter(is_featured=True)
    return qs.distinct().order_by(SORTS.get(params.get('sort'), '-created_at'), '-id').prefetch_related('images')


def property_list(request):
    qs = search_properties(request.GET)
    page = Paginator(qs, 12).get_page(request.GET.get('page'))
    cat = Category.objects.filter(slug=request.GET.get('type')).first()
    loc = Location.objects.filter(slug=request.GET.get('location')).first()
    title = ' '.join(x for x in [cat.name if cat else 'Properties',
                                 {'sale': 'for Sale', 'rent': 'for Rent'}.get(request.GET.get('purpose'), ''),
                                 f'in {loc.name}' if loc else ''] if x)
    return render(request, 'public/property_list.html', {
        'page': page, 'total': page.paginator.count, 'heading': title,
        'categories': Category.objects.annotate(n=Count('properties', filter=Q(properties__is_published=True))),
        'cities': Location.objects.filter(parent__isnull=True).prefetch_related('children'),
        'amenities': Amenity.objects.all(), 'sel_amen': request.GET.getlist('amenity'),
        'budgets': RENT_BUDGETS if request.GET.get('purpose') == 'rent' else BUDGETS,
        'sorts': [('new', 'Newest'), ('price_asc', 'Price: low to high'), ('price_desc', 'Price: high to low'),
                  ('popular', 'Most viewed'), ('area', 'Largest area')],
        'view': request.GET.get('view') if request.GET.get('view') in ('list', 'map') else 'grid',
        'map_params': request.GET.urlencode(),
        'purpose_opts': [('', 'All'), ('sale', 'Buy'), ('rent', 'Rent')], 'bedbath': [('beds', 'Beds'), ('baths', 'Baths')],
        'meta_title': f'{title} | ', 'cat': cat, 'loc': loc})


def property_detail(request, slug):
    p = get_object_or_404(Property.objects.public().select_related('agent', 'project').prefetch_related('images', 'amenities'), slug=slug)
    recent = [i for i in request.session.get('recent', []) if i != p.pk]
    request.session['recent'] = ([p.pk] + recent)[:12]
    key = f'viewed_{p.pk}'
    if not request.session.get(key):
        Property.objects.filter(pk=p.pk).update(views=F('views') + 1)
        request.session[key] = True
    inquiry_form, visit_form = InquiryForm(prefix='inq'), AppointmentForm(prefix='visit')
    if request.method == 'POST':
        kind = request.POST.get('kind')
        if kind == 'inquiry':
            inquiry_form = InquiryForm(request.POST, prefix='inq')
            if inquiry_form.is_valid():
                obj = inquiry_form.save(commit=False)
                obj.property, obj.source = p, 'property page'
                obj.save()
                messages.success(request, 'Thank you! Our property advisor will call you shortly.')
                return redirect(p.get_absolute_url() + '#contact')
        elif kind == 'visit':
            visit_form = AppointmentForm(request.POST, prefix='visit')
            if visit_form.is_valid():
                obj = visit_form.save(commit=False)
                obj.property = p
                obj.save()
                messages.success(request, f'Visit requested for {obj.date:%d %b} at {obj.get_time_slot_display()}. We will confirm by phone.')
                return redirect(p.get_absolute_url() + '#contact')
    similar = Property.objects.public().filter(category=p.category).exclude(pk=p.pk) \
        .order_by('-is_featured', '-created_at')[:3]
    gallery = [p.cover.url] if p.cover else []
    gallery += [i.image.url for i in p.photos()]
    # gallery mosaic: big tile + up to 4 small tiles that always fill the 4x2 grid
    n = min(len(gallery), 5)
    small = {1: [], 2: ['sm:col-span-2 sm:row-span-2'], 3: ['sm:row-span-2', 'sm:row-span-2'],
             4: ['', 'sm:row-span-2', ''], 5: ['', '', '', '']}.get(n, [])
    big = 'col-span-4 row-span-2' + ('' if n == 1 else ' sm:col-span-2')
    tiles = [(gallery[0], big)] + [(gallery[i + 1], 'hidden sm:block ' + c) for i, c in enumerate(small)] if gallery else []
    unit = p.get_area_unit_display()
    facts = [('area', 'Size', f'{p.area_size:,.0f} {unit}')]
    if p.bedrooms:
        facts.append(('bed', 'Bedrooms', p.bedrooms))
    if p.bathrooms:
        facts.append(('bath', 'Bathrooms', p.bathrooms))
    if p.parking:
        facts.append(('car', 'Parking', p.parking))
    if len(facts) < 4 and p.road_width:
        facts.append(('map', 'Road', p.road_width))
    if len(facts) < 4 and p.facing:
        facts.append(('compass', 'Facing', p.get_facing_display()))
    extras = [('tag', 'Type', p.category.name), ('eye', 'Views', p.views + 1)]
    while len(facts) < 4 and extras:
        facts.append(extras.pop(0))
    details = [('Property ID', p.code), ('Type', p.category.name), ('Purpose', p.get_purpose_display()),
               ('Status', p.get_status_display()), ('Size', f'{p.area_size:,.2f} {unit}'.replace('.00 ', ' ')),
               ('Bedrooms', p.bedrooms or ''), ('Bathrooms', p.bathrooms or ''), ('Balconies', p.balconies or ''),
               ('Parking', p.parking or ''), ('Floor', f'{p.floor} of {p.total_floors}' if p.floor and p.total_floors else p.floor),
               ('Facing', p.get_facing_display() if p.facing else ''), ('Road width', p.road_width), ('Handover', p.handover),
               ('Negotiable', 'Yes' if p.is_negotiable else 'No')]
    return render(request, 'public/property_detail.html', {
        'p': p, 'gallery': gallery, 'tiles': tiles, 'facts': facts[:4], 'details': details,
        'agent': p.agent or Agent.objects.filter(is_active=True).first(), 'floors': p.floor_plans(), 'nearby': p.nearby_list(),
        'units_project': p.project, 'emi_small': [('down', 'Down payment', 10, 80, 5, 30, 'pct'), ('rate', 'Interest', 6, 16, .25, 9.5, 'rate'), ('years', 'Tenure', 5, 25, 1, 20, 'yrs')], 'emi_price': int(p.price) if p.purpose == 'sale' and p.price_unit == 'total' else 0,
        'wa_text': f'Hi, I am interested in {p.title} (ID {p.code}): {request.build_absolute_uri()}', 'similar': similar, 'inquiry_form': inquiry_form, 'visit_form': visit_form,
        'meta_title': (p.meta_title or p.title) + ' | ', 'meta_description': p.meta_description or p.summary or p.description[:160],
        'og_image': gallery[0] if gallery else ''})


def _compare_ids(request):
    return [int(i) for i in request.session.get('compare', [])]


@require_POST
def compare_toggle(request, pk):
    ids = _compare_ids(request)
    if pk in ids:
        ids.remove(pk)
        added = False
    else:
        if len(ids) >= 4:
            ids.pop(0)
        ids.append(pk)
        added = True
    request.session['compare'] = ids
    if request.headers.get('x-requested-with') == 'fetch':
        return JsonResponse({'ids': ids, 'added': added, 'count': len(ids)})
    return redirect(request.POST.get('next') or 'compare')


def compare(request):
    if request.GET.get('clear'):
        request.session['compare'] = []
        return redirect('compare')
    ids = _compare_ids(request)
    props = sorted(Property.objects.public().filter(pk__in=ids).prefetch_related('amenities'), key=lambda x: ids.index(x.pk))
    all_amen = sorted({a for p in props for a in p.amenities.all()}, key=lambda a: a.name)
    amen_rows = [(a, [a in p.amenities.all() for p in props]) for a in all_amen]
    return render(request, 'public/compare.html', {'props': props, 'amen_rows': amen_rows, 'meta_title': 'Compare properties | '})


# ======================= new modules =======================
from django.templatetags.static import static as static_url  # noqa: E402

from crm.forms import SubscribeForm  # noqa: E402

from .models import Agent, Project  # noqa: E402


def _session_list(request, key):
    return [int(i) for i in request.session.get(key, [])]


@require_POST
def saved_toggle(request, pk):
    ids = _session_list(request, 'saved')
    added = pk not in ids
    ids = [i for i in ids if i != pk] + ([pk] if added else [])
    request.session['saved'] = ids[-50:]
    if request.headers.get('x-requested-with') == 'fetch':
        return JsonResponse({'ids': ids, 'added': added, 'count': len(ids)})
    return redirect(request.POST.get('next') or 'saved')


def saved(request):
    ids = _session_list(request, 'saved')
    props = sorted(Property.objects.public().filter(pk__in=ids).prefetch_related('images'), key=lambda x: -ids.index(x.pk))
    recent_ids = [i for i in _session_list(request, 'recent') if i not in ids]
    recent = sorted(Property.objects.public().filter(pk__in=recent_ids).prefetch_related('images'), key=lambda x: recent_ids.index(x.pk))
    share = 'Hi, here is my property shortlist:\n' + '\n'.join(request.build_absolute_uri(p.get_absolute_url()) for p in props)
    return render(request, 'public/saved.html', {'props': props, 'recent': recent[:6], 'share_text': share, 'meta_title': 'Saved properties | '})


def card_json(p):
    from core.templatetags.ui import bdt, num
    return {'id': p.pk, 'title': p.title, 'url': p.get_absolute_url(), 'price': bdt(p.price),
            'unit': p.get_price_unit_display() if p.price_unit != 'total' else '', 'img': p.cover_url,
            'loc': str(p.location), 'cat': p.category.name, 'purpose': p.get_purpose_display(),
            'beds': p.bedrooms, 'baths': p.bathrooms, 'area': f'{num(p.area_size)} {p.get_area_unit_display()}',
            'lat': float(p.latitude) if p.latitude else None, 'lng': float(p.longitude) if p.longitude else None}


def api_search(request):
    """Instant suggestions for the hero search box."""
    q = request.GET.get('q', '').strip()
    if len(q) < 2:
        return JsonResponse({'areas': [], 'properties': [], 'projects': []})
    areas = Location.objects.filter(name__icontains=q)[:4]
    props = Property.objects.public().filter(Q(title__icontains=q) | Q(code__iexact=q) | Q(location__name__icontains=q)).prefetch_related('images')[:5]
    projects = Project.objects.filter(is_published=True, name__icontains=q)[:3]
    return JsonResponse({
        'areas': [{'name': str(a), 'url': f"{reverse('property_list')}?location={a.slug}",
                   'n': a.properties.filter(is_published=True).count() + sum(c.properties.filter(is_published=True).count() for c in a.children.all())} for a in areas],
        'properties': [card_json(p) for p in props],
        'projects': [{'name': p.name, 'url': p.get_absolute_url(), 'dev': p.developer} for p in projects]})


def api_map(request):
    qs = search_properties(request.GET).exclude(latitude__isnull=True)[:300]
    return JsonResponse({'results': [card_json(p) for p in qs]})


def agents(request):
    team = Agent.objects.filter(is_active=True).annotate(n=Count('properties', filter=Q(properties__is_published=True)))
    return render(request, 'public/agents.html', {'team': team, 'meta_title': 'Our advisors | '})


def agent_detail(request, slug):
    a = get_object_or_404(Agent, slug=slug, is_active=True)
    return render(request, 'public/agent_detail.html', {
        'a': a, 'props': Property.objects.public().filter(agent=a).prefetch_related('images'),
        'meta_title': f'{a.name}, {a.designation} | ', 'meta_description': a.bio[:160]})


def projects(request):
    qs = Project.objects.filter(is_published=True).select_related('location__parent').annotate(n=Count('units'))
    st = request.GET.get('status')
    if st in dict(Project.STATUS):
        qs = qs.filter(status=st)
    return render(request, 'public/projects.html', {'projects': qs, 'status': st, 'statuses': Project.STATUS, 'meta_title': 'New projects | '})


def project_detail(request, slug):
    pr = get_object_or_404(Project.objects.select_related('location__parent').prefetch_related('images', 'amenities'), slug=slug, is_published=True)
    form = InquiryForm(request.POST or None, prefix='inq')
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.source = f'project: {pr.name}'
        obj.message = (obj.message + f'\n[Project: {pr.name}]').strip()
        obj.save()
        messages.success(request, 'Thank you! We will send the brochure and price list shortly.')
        return redirect(pr.get_absolute_url() + '#enquire')
    photos = [pr.cover.url] + [i.image.url for i in pr.images.all() if i.kind == 'photo']
    from core.templatetags.ui import bdt
    facts = [('Developer', pr.developer), ('Status', pr.get_status_display()), ('Price range', f'{bdt(pr.price_from)} – {bdt(pr.price_to)}' if pr.price_to else bdt(pr.price_from)),
             ('Unit sizes', pr.unit_sizes), ('Floors', pr.floors), ('Handover', pr.handover)]
    return render(request, 'public/project_detail.html', {
        'pr': pr, 'facts': facts, 'photos': photos, 'floors': [i for i in pr.images.all() if i.kind == 'floor'],
        'units': Property.objects.public().filter(project=pr).prefetch_related('images'), 'form': form,
        'meta_title': f'{pr.name} by {pr.developer} | ', 'meta_description': pr.summary, 'og_image': pr.cover.url})


@require_POST
def subscribe(request):
    form = SubscribeForm(request.POST)
    ok = form.is_valid()
    if ok:
        form.save()
    if request.headers.get('x-requested-with') == 'fetch':
        return JsonResponse({'ok': ok, 'errors': form.errors.get_json_data() if not ok else {}})
    messages.success(request, 'You are subscribed — we will alert you about matching properties.') if ok else messages.error(request, 'Please enter a valid email.')
    return redirect(request.POST.get('next') or 'home')
