from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django import forms
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import FAQ, ActivityLog, Banner, BlogPost, Service, SiteSetting, Testimonial
from crm.models import ContactMessage, Inquiry, Subscriber, VisitAppointment
from finance.models import METHODS, Customer, Payment, Refund, Sale
from properties.models import Agent, Amenity, Category, Location, Project, ProjectImage, Property, PropertyImage

from core.templatetags.ui import bdt

from .crud import Crud, TwForm, diff, staff_required, style_form

ZERO = Decimal('0')


# ---------------- Auth (rate-limited) ----------------
def login_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('portal:dashboard')
    ip = request.META.get('REMOTE_ADDR', '')
    error = None
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        key = f'login-fail:{ip}:{username.lower()}'
        fails = cache.get(key, 0)
        if fails >= 5:
            error = 'Too many failed attempts. Please wait 15 minutes and try again.'
        else:
            user = authenticate(request, username=username, password=request.POST.get('password', ''))
            if user and user.is_staff and user.is_active:
                cache.delete(key)
                login(request, user)
                if not request.POST.get('remember'):
                    request.session.set_expiry(0)
                ActivityLog.log(request, 'login', user)
                nxt = request.GET.get('next', '')
                return redirect(nxt if nxt.startswith('/portal/') else 'portal:dashboard')
            cache.set(key, fails + 1, 15 * 60)
            error = 'Invalid username or password.'
    b = Banner.objects.filter(is_active=True).first()
    return render(request, 'portal/login.html', {'error': error, 'login_img': b.image.url if b else ''})


@require_POST
def logout_view(request):
    logout(request)
    return redirect('portal:login')


# ---------------- Dashboard ----------------
@staff_required()
def dashboard(request):
    today = timezone.localdate()
    month_start = today.replace(day=1)
    props = Property.objects.all()
    by_status = dict(props.values_list('status').annotate(c=Count('id')))
    pay = Payment.objects.all()
    ref = Refund.objects.all()
    month_collection = (pay.filter(date__gte=month_start).aggregate(s=Sum('amount'))['s'] or ZERO) - \
                       (ref.filter(date__gte=month_start).aggregate(s=Sum('amount'))['s'] or ZERO)
    active_sales = Sale.objects.exclude(status='cancelled').prefetch_related('installments', 'payments', 'refunds')
    total_due = sum((s.due for s in active_sales), ZERO)
    overdue = sum((s.overdue_amount(today) for s in active_sales), ZERO)
    # inquiries per day (30 days)
    start = today - timedelta(days=29)
    inq = dict(Inquiry.objects.filter(created_at__date__gte=start).annotate(d=TruncDate('created_at'))
               .values_list('d').annotate(c=Count('id')))
    inq_series = [(start + timedelta(days=i), inq.get(start + timedelta(days=i), 0)) for i in range(30)]
    mx = max([c for _, c in inq_series] + [1])
    inq_series = [(d, c, int(c / mx * 100)) for d, c in inq_series]
    # collections per month (6 months)
    months = []
    m = month_start
    for _ in range(6):
        months.insert(0, m)
        m = (m - timedelta(days=1)).replace(day=1)
    col = {r['m'].date() if hasattr(r['m'], 'date') else r['m']: r['s'] for r in
           pay.filter(date__gte=months[0]).annotate(m=TruncMonth('date')).values('m').annotate(s=Sum('amount'))}
    cmax = max([float(v) for v in col.values()] + [1])
    col_series = [(mm, col.get(mm, ZERO), int(float(col.get(mm, 0)) / cmax * 100)) for mm in months]
    funnel = dict(Inquiry.objects.values_list('status').annotate(c=Count('id')))
    from django.urls import reverse
    from core.templatetags.ui import bdt
    kpis = [('building', 'Properties', props.count(), f"{by_status.get('available', 0)} available · {by_status.get('sold', 0)} sold", reverse('portal:property_list'), 'bg-brass-pale text-brass'),
            ('inbox', 'New inquiries', Inquiry.objects.filter(status='new').count(), f"{Inquiry.objects.filter(created_at__date=today).count()} today", reverse('portal:inquiry_list') + '?status=new', 'bg-sky-50 text-sky-700'),
            ('calendar', 'Pending visits', VisitAppointment.objects.filter(status='pending').count(), f"{ContactMessage.objects.filter(is_read=False).count()} unread messages", reverse('portal:visit_list') + '?status=pending', 'bg-violet-50 text-violet-700')]
    if request.user.has_perm('finance.view_payment'):
        kpis.append(('wallet', 'Collected this month', bdt(month_collection), f'{bdt(total_due)} receivable · {bdt(overdue)} overdue', reverse('portal:report_collections'), 'bg-emerald-50 text-emerald-700'))
    else:
        kpis.append(('star', 'Featured', props.filter(is_featured=True).count(), 'on the homepage', reverse('portal:featured'), 'bg-amber-50 text-amber-700'))
    return render(request, 'portal/dashboard.html', {
        'kpis': kpis, 'funnel_max': max(list(funnel.values()) + [1]),
        'today': today, 'total_props': props.count(), 'by_status': by_status,
        'featured_count': props.filter(is_featured=True).count(),
        'new_inquiries': Inquiry.objects.filter(status='new').count(),
        'unread_msgs': ContactMessage.objects.filter(is_read=False).count(),
        'upcoming_visits': VisitAppointment.objects.filter(date__gte=today, status__in=['pending', 'confirmed']).select_related('property')[:6],
        'pending_visits': VisitAppointment.objects.filter(status='pending').count(),
        'month_collection': month_collection, 'total_due': total_due, 'overdue': overdue,
        'inq_series': inq_series, 'col_series': col_series, 'funnel': funnel, 'inq_statuses': Inquiry.STATUS,
        'top_viewed': props.order_by('-views')[:5],
        'recent_inquiries': Inquiry.objects.select_related('property')[:6],
        'total_views': props.aggregate(s=Sum('views'))['s'] or 0,
    })


# ---------------- Properties ----------------
class PropertyForm(TwForm):
    class Meta:
        model = Property
        exclude = ['code', 'slug', 'views', 'created_at', 'updated_at']
        widgets = {'amenities': forms.CheckboxSelectMultiple, 'description': forms.Textarea(attrs={'rows': 8}),
                   'nearby': forms.Textarea(attrs={'rows': 4, 'placeholder': 'school | Scholastica | 0.8 km\nhospital | Evercare | 2 km'})}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields['location'].queryset = Location.objects.filter(parent__isnull=False).select_related('parent')
        style_form(self)


PROPERTY_GROUPS = [
    ('Basics', ['title', 'category', 'purpose', 'status', 'summary', 'description']),
    ('Price', ['price', 'price_unit', 'is_negotiable']),
    ('Location', ['location', 'address', 'latitude', 'longitude', 'nearby']),
    ('Agent & project', ['agent', 'project']),
    ('Size & layout', ['area_size', 'area_unit', 'bedrooms', 'bathrooms', 'balconies', 'parking', 'floor', 'total_floors', 'facing', 'handover', 'road_width']),
    ('Amenities', ['amenities']),
    ('SEO (optional)', ['meta_title', 'meta_description']),
]


def save_images(request, Model, link, start=0):
    n = 0
    for field, kind in (('gallery', 'photo'), ('floorplans', 'floor')):
        for f in request.FILES.getlist(field):
            if not (f.content_type or '').startswith('image/'):
                messages.warning(request, f'Skipped {f.name}: not an image.')
                continue
            Model.objects.create(image=f, kind=kind, order=start + n, **link)
            n += 1
    return n


class PropertyCrud(Crud):
    def extra_context(self, request, obj):
        return {'groups': PROPERTY_GROUPS, 'publish': ['is_published', 'is_featured']}

    def after_save(self, request, obj, form, created):
        n = save_images(request, PropertyImage, {'property': obj}, obj.images.count())
        if n:
            messages.info(request, f'{n} image(s) uploaded.')


property_crud = PropertyCrud(
    Property, 'property', 'Property', plural='Properties', form_class=PropertyForm, form_template='portal/property_form.html',
    list_display=[('ID', 'code'), ('Title', 'title'), ('Type', lambda o: o.category.name), ('Purpose', 'purpose'),
                  ('Location', lambda o: str(o.location)), ('Price', lambda o: bdt(o.price)), ('Status', 'status'),
                  ('Featured', 'is_featured'), ('Views', 'views')],
    search=['title', 'code', 'address', 'location__name'], filters=['category', 'purpose', 'status', 'is_featured', 'is_published'],
    thumb=lambda o: o.cover_url, row_actions=[('View', 'public')])


@staff_required('properties.change_property')
@require_POST
def property_image_action(request, pk):
    img = get_object_or_404(PropertyImage, pk=pk)
    prop = img.property
    act = request.POST.get('action')
    if act == 'delete':
        img.image.delete(save=False)
        img.delete()
        ActivityLog.log(request, 'update', prop, {'gallery': ['image', 'deleted']})
    elif act == 'cover':
        prop.cover = img.image.name
        prop.save(update_fields=['cover'])
    elif act in ('up', 'down'):
        imgs = list(prop.images.all())
        i = imgs.index(img)
        j = i - 1 if act == 'up' else i + 1
        if 0 <= j < len(imgs):
            imgs[i], imgs[j] = imgs[j], imgs[i]
            for n, im in enumerate(imgs):
                PropertyImage.objects.filter(pk=im.pk).update(order=n)
    return redirect('portal:property_edit', pk=prop.pk)


@staff_required('properties.change_property')
@require_POST
def property_quick(request, pk):
    p = get_object_or_404(Property, pk=pk)
    field = request.POST.get('field')
    if field in ('is_featured', 'is_published'):
        setattr(p, field, not getattr(p, field))
        p.save(update_fields=[field])
        ActivityLog.log(request, 'update', p, {field: [str(not getattr(p, field)), str(getattr(p, field))]})
    return redirect(request.POST.get('next') or 'portal:property_list')


@staff_required('properties.view_property')
def featured(request):
    feat = Property.objects.filter(is_featured=True).select_related('location', 'category').prefetch_related('images')
    others = Property.objects.filter(is_featured=False, is_published=True, status='available').select_related('location', 'category').prefetch_related('images')[:40]
    return render(request, 'portal/featured.html', {'lists': [('Featured now', feat, True), ('Available to feature', others, False)]})


category_crud = Crud(Category, 'category', 'Category', plural='Categories', fields=['name', 'name_bn', 'icon', 'image', 'description', 'order'],
                     list_display=[('Name', 'name'), ('বাংলা', 'name_bn'), ('Properties', lambda o: o.properties.count()), ('Order', 'order')],
                     search=['name'], thumb=lambda o: o.image.url if o.image else '')
location_crud = Crud(Location, 'location', 'Location', fields=['name', 'parent', 'image', 'is_popular', 'order'],
                     list_display=[('Name', 'name'), ('City', lambda o: o.parent.name if o.parent else '— (city)'),
                                   ('Popular', 'is_popular'), ('Properties', lambda o: o.properties.count())],
                     search=['name', 'parent__name'], filters=['parent', 'is_popular'], thumb=lambda o: o.image.url if o.image else '',
                     help_text='Create cities first (no parent), then areas inside each city. Properties are assigned to areas.')
agent_crud = Crud(Agent, 'agent', 'Agent', fields=['name', 'designation', 'photo', 'phone', 'whatsapp', 'email', 'bio', 'languages', 'specialties',
                                                   'years_experience', 'deals_closed', 'rating', 'is_active', 'order'],
                   list_display=[('Name', 'name'), ('Designation', 'designation'), ('Phone', 'phone'), ('Listings', lambda o: o.properties.count()), ('Active', 'is_active')],
                   search=['name', 'phone'], thumb=lambda o: o.photo.url if o.photo else '', row_actions=[('View', 'public')])


class ProjectCrud(Crud):
    def after_save(self, request, obj, form, created):
        n = save_images(request, ProjectImage, {'project': obj}, obj.images.count())
        if n:
            messages.info(request, f'{n} image(s) uploaded.')

    def extra_context(self, request, obj):
        return {'images': obj.images.all() if obj else []}


project_crud = ProjectCrud(Project, 'project', 'Project', form_template='portal/project_form.html',
                           fields=['name', 'developer', 'status', 'location', 'address', 'summary', 'description', 'price_from', 'price_to', 'unit_sizes',
                                   'total_units', 'floors', 'land_area', 'handover', 'progress', 'cover', 'brochure', 'video_url', 'latitude', 'longitude',
                                   'amenities', 'is_featured', 'is_published'],
                           widgets={'amenities': forms.CheckboxSelectMultiple, 'description': forms.Textarea(attrs={'rows': 6})},
                           list_display=[('Name', 'name'), ('Developer', 'developer'), ('Status', 'status'), ('Progress', lambda o: f'{o.progress}%'),
                                         ('Units listed', lambda o: o.units.count()), ('Featured', 'is_featured')],
                           search=['name', 'developer'], filters=['status', 'is_featured'], thumb=lambda o: o.cover.url if o.cover else '', row_actions=[('View', 'public')])


@staff_required('properties.change_project')
@require_POST
def project_image_delete(request, pk):
    img = get_object_or_404(ProjectImage, pk=pk)
    pid = img.project_id
    img.image.delete(save=False)
    img.delete()
    return redirect('portal:project_edit', pk=pid)


subscriber_crud = Crud(Subscriber, 'subscriber', 'Subscriber', fields=['name', 'email', 'phone', 'purpose', 'category', 'location', 'max_price', 'is_active'],
                       list_display=[('Joined', lambda o: o.created_at.strftime('%d %b %Y')), ('Email', 'email'), ('Phone', 'phone'), ('Alert for', lambda o: o.criteria()),
                                     ('New matches', lambda o: o.matching().count()), ('Active', 'is_active')],
                       search=['email', 'name', 'phone'], filters=['is_active', 'purpose'])

amenity_crud = Crud(Amenity, 'amenity', 'Amenity', plural='Amenities', fields=['name', 'icon'],
                    list_display=[('Name', 'name'), ('Icon', 'icon')], search=['name'])

# ---------------- Website content ----------------
banner_crud = Crud(Banner, 'banner', 'Homepage Banner', list_display=[('Title', 'title'), ('Eyebrow', 'eyebrow'), ('Order', 'order'), ('Active', 'is_active')],
                   thumb=lambda o: o.image.url if o.image else '', filters=['is_active'],
                   help_text='Banners rotate in the homepage hero. Use wide landscape images (at least 1920×1080).')
blog_crud = Crud(BlogPost, 'blog', 'Blog Post', fields=['title', 'category', 'cover', 'excerpt', 'body', 'author', 'is_published', 'meta_title', 'meta_description'],
                 widgets={'body': forms.Textarea(attrs={'data-richtext': '1', 'rows': 14})},
                 list_display=[('Title', 'title'), ('Category', 'category'), ('Published', 'is_published'), ('Date', lambda o: o.published_at.strftime('%d %b %Y'))],
                 search=['title', 'category'], filters=['is_published'], thumb=lambda o: o.cover.url if o.cover else '', row_actions=[('View', 'public')])
testimonial_crud = Crud(Testimonial, 'testimonial', 'Testimonial', list_display=[('Name', 'name'), ('Designation', 'designation'), ('Rating', 'rating'), ('Active', 'is_active')],
                        search=['name'], thumb=lambda o: o.photo.url if o.photo else '')
faq_crud = Crud(FAQ, 'faq', 'FAQ', plural='FAQs', list_display=[('Question', 'question'), ('On home', 'show_on_home'), ('Order', 'order'), ('Active', 'is_active')], search=['question'])
service_crud = Crud(Service, 'service', 'Service', list_display=[('Title', 'title'), ('Icon', 'icon'), ('Order', 'order'), ('Active', 'is_active')])


# ---------------- CRM ----------------
inquiry_crud = Crud(Inquiry, 'inquiry', 'Inquiry', plural='Inquiries', can_add=True,
                           fields=['property', 'name', 'phone', 'email', 'budget', 'message', 'source', 'status', 'assigned_to', 'notes'],
                           list_display=[('Date', lambda o: o.created_at.strftime('%d %b, %I:%M %p')), ('Name', 'name'), ('Phone', 'phone'),
                                         ('Property', lambda o: o.property or 'General'), ('Source', 'source'), ('Status', 'status'),
                                         ('Assigned', lambda o: o.assigned_to or '—')],
                           search=['name', 'phone', 'email', 'property__title'], filters=['status', 'assigned_to'])
class MessageCrud(Crud):
    def form_view(self, request, pk=None):
        m = get_object_or_404(ContactMessage, pk=pk)
        if not m.is_read:
            ContactMessage.objects.filter(pk=pk).update(is_read=True)
        return super().form_view(request, pk)


message_crud = MessageCrud(ContactMessage, 'message', 'Contact Message', can_add=False, fields=['is_read', 'replied'],
                    list_display=[('Date', lambda o: o.created_at.strftime('%d %b, %I:%M %p')), ('Name', 'name'), ('Phone', 'phone'),
                                  ('Subject', 'subject'), ('Read', 'is_read'), ('Replied', 'replied')],
                    search=['name', 'phone', 'email', 'subject', 'message'], filters=['is_read', 'replied'], form_template='portal/message_form.html')


appointment_crud = Crud(VisitAppointment, 'visit', 'Visit Appointment',
                        fields=['property', 'name', 'phone', 'email', 'date', 'time_slot', 'note', 'status', 'agent', 'internal_note'],
                        widgets={'date': forms.DateInput()},
                        list_display=[('Date', lambda o: o.date.strftime('%a, %d %b')), ('Time', 'time_slot'), ('Name', 'name'), ('Phone', 'phone'),
                                      ('Property', lambda o: o.property or 'General'), ('Agent', lambda o: o.agent or '—'), ('Status', 'status')],
                        search=['name', 'phone', 'property__title'], filters=['status', 'agent'], order=['-date', 'time_slot'])


@staff_required(['crm.change_visitappointment', 'crm.change_inquiry'])
@require_POST
def quick_status(request, kind, pk):
    Model = {'visit': VisitAppointment, 'inquiry': Inquiry}[kind]
    obj = get_object_or_404(Model, pk=pk)
    st = request.POST.get('status')
    if st in dict(Model.STATUS):
        old = obj.status
        obj.status = st
        obj.save(update_fields=['status'])
        ActivityLog.log(request, 'update', obj, {'status': [old, st]})
    return redirect(request.POST.get('next') or f'portal:{kind}_list')


# ---------------- Settings / users / audit ----------------
@staff_required('core.change_sitesetting')
def site_settings(request):
    obj = SiteSetting.get()
    Form = forms.modelform_factory(SiteSetting, form=TwForm, fields='__all__')
    form = Form(request.POST or None, request.FILES or None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        ActivityLog.log(request, 'update', obj, diff(form))
        form.save()
        messages.success(request, 'Website settings saved.')
        return redirect('portal:settings')
    sections = [('Brand', ['site_name', 'tagline', 'logo', 'favicon', 'footer_text']),
                ('Contact', ['phone', 'whatsapp', 'email', 'address', 'office_hours', 'map_embed_query']),
                ('Social', ['facebook', 'instagram', 'youtube', 'linkedin']),
                ('About & homepage numbers', ['about_title', 'about_text', 'years_experience', 'happy_clients', 'properties_sold']),
                ('SEO', ['meta_title', 'meta_description', 'meta_keywords', 'google_analytics_id'])]
    return render(request, 'portal/settings.html', {'form': form, 'sections': [(t, [form[f] for f in fs]) for t, fs in sections]})


class UserForm(TwForm):
    password = forms.CharField(widget=forms.PasswordInput, required=False, help_text='Leave blank to keep current password.')

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'username', 'email', 'password', 'groups', 'is_active', 'is_superuser']
        widgets = {'groups': forms.CheckboxSelectMultiple}
        help_texts = {'groups': 'Roles decide which portal sections this user can open.', 'is_superuser': 'Full access to everything.'}

    def clean(self):
        d = super().clean()
        if not self.instance.pk and not d.get('password'):
            self.add_error('password', 'Password is required for new users.')
        if d.get('password') and len(d['password']) < 8:
            self.add_error('password', 'Use at least 8 characters.')
        return d

    def save(self, commit=True):
        u = super().save(commit=False)
        u.is_staff = True
        if self.cleaned_data.get('password'):
            u.set_password(self.cleaned_data['password'])
        if commit:
            u.save()
            self.save_m2m()
        return u


user_crud = Crud(User, 'user', 'Staff User', form_class=UserForm,
                 list_display=[('Username', 'username'), ('Name', lambda o: o.get_full_name() or '—'),
                               ('Roles', lambda o: ', '.join(g.name for g in o.groups.all()) or ('Superuser' if o.is_superuser else '—')),
                               ('Active', 'is_active'), ('Last login', lambda o: o.last_login.strftime('%d %b %Y %H:%M') if o.last_login else 'Never')],
                 search=['username', 'first_name', 'email'], order=['username'])


@staff_required('core.view_activitylog')
def activity_log(request):
    qs = ActivityLog.objects.select_related('user')
    if request.GET.get('user'):
        qs = qs.filter(user_id=request.GET['user'])
    if request.GET.get('model'):
        qs = qs.filter(model=request.GET['model'])
    if request.GET.get('action'):
        qs = qs.filter(action=request.GET['action'])
    page = Paginator(qs, 40).get_page(request.GET.get('page'))
    return render(request, 'portal/activity_log.html', {
        'page': page, 'users': User.objects.filter(is_staff=True),
        'models': ActivityLog.objects.values_list('model', flat=True).distinct().order_by('model')})


# ---------------- Finance ----------------
customer_crud = Crud(Customer, 'customer', 'Customer', fields=['name', 'phone', 'email', 'nid', 'address', 'photo', 'notes'],
                     list_display=[('ID', 'code'), ('Name', 'name'), ('Phone', 'phone'), ('Deals', lambda o: o.sales.count())],
                     search=['name', 'phone', 'code', 'nid'], row_actions=[('Ledger', 'portal:customer_ledger')])


class SaleForm(TwForm):
    class Meta:
        model = Sale
        fields = ['type', 'customer', 'property', 'sale_date', 'total_price', 'discount', 'booking_amount',
                  'installment_count', 'frequency_months', 'installment_start', 'notes']
        widgets = {'sale_date': forms.DateInput(), 'installment_start': forms.DateInput()}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields['property'].queryset = Property.objects.filter(status='available')
        self.fields['installment_start'].help_text = 'Default: one period after the deal date'
        style_form(self)

    def clean(self):
        d = super().clean()
        tp, disc, book = d.get('total_price') or 0, d.get('discount') or 0, d.get('booking_amount') or 0
        if disc < 0 or disc > tp:
            self.add_error('discount', 'Discount must be between 0 and the total price.')
        if book < 0 or book > tp - disc:
            self.add_error('booking_amount', 'Booking amount cannot exceed the net price.')
        return d


@staff_required('finance.view_sale')
def sale_list(request):
    qs = Sale.objects.select_related('customer', 'property').prefetch_related('payments', 'refunds', 'installments')
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(sale_no__icontains=q) | Q(customer__name__icontains=q) | Q(customer__phone__icontains=q) | Q(property__title__icontains=q))
    rows = [(s, s.overdue_amount()) for s in qs[:300]]
    return render(request, 'portal/sale_list.html', {'rows': rows, 'statuses': Sale.STATUS, 'q': q, 'status': request.GET.get('status', '')})


@staff_required('finance.add_sale')
def sale_create(request):
    form = SaleForm(request.POST or None, initial={'customer': request.GET.get('customer'), 'property': request.GET.get('property')})
    if request.GET.get('property') and not request.POST:
        p = Property.objects.filter(pk=request.GET['property']).first()
        if p:
            form.initial['total_price'] = p.price
            form.initial['type'] = p.purpose
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            sale = form.save(commit=False)
            sale.created_by = request.user
            sale.save()
            sale.build_schedule()
            p = sale.property
            p.status = 'rented' if sale.type == 'rent' else 'booked'
            p.save(update_fields=['status'])
            ActivityLog.log(request, 'create', sale, {'net_price': ['', str(sale.net_price)]})
        messages.success(request, f'Deal {sale.sale_no} created with {sale.installments.count()} scheduled payment(s).')
        return redirect('portal:sale_detail', pk=sale.pk)
    return render(request, 'portal/sale_form.html', {'form': form})


class PaymentForm(TwForm):
    class Meta:
        model = Payment
        fields = ['date', 'amount', 'method', 'transaction_id', 'note']
        widgets = {'date': forms.DateInput()}

    def __init__(self, *a, sale=None, **kw):
        self.sale = sale
        super().__init__(*a, **kw)

    def clean_amount(self):
        a = self.cleaned_data['amount']
        if a <= 0:
            raise forms.ValidationError('Amount must be positive.')
        if self.sale and a > self.sale.due:
            raise forms.ValidationError(f'Amount exceeds the outstanding due ({self.sale.due:,.2f}).')
        return a

    def clean(self):
        d = super().clean()
        if d.get('method') and d['method'] != 'cash' and not d.get('transaction_id'):
            self.add_error('transaction_id', 'Transaction / cheque number is required for non-cash payments.')
        return d


class RefundForm(TwForm):
    class Meta:
        model = Refund
        fields = ['date', 'amount', 'method', 'transaction_id', 'reason']
        widgets = {'date': forms.DateInput()}

    def __init__(self, *a, sale=None, **kw):
        self.sale = sale
        super().__init__(*a, **kw)

    def clean_amount(self):
        a = self.cleaned_data['amount']
        if a <= 0 or (self.sale and a > self.sale.paid):
            raise forms.ValidationError(f'Refund must be between 0 and the amount paid ({self.sale.paid:,.2f}).')
        return a


@staff_required('finance.view_sale')
def sale_detail(request, pk):
    sale = get_object_or_404(Sale.objects.select_related('customer', 'property', 'created_by'), pk=pk)
    pform, rform = PaymentForm(sale=sale, prefix='pay'), RefundForm(sale=sale, prefix='ref')
    if request.method == 'POST':
        act = request.POST.get('action')
        if act == 'payment' and request.user.has_perm('finance.add_payment'):
            pform = PaymentForm(request.POST, sale=sale, prefix='pay')
            if sale.status != 'cancelled' and pform.is_valid():
                pay = pform.save(commit=False)
                pay.sale, pay.received_by = sale, request.user
                pay.save()
                sale.refresh_status()
                if sale.status == 'completed' and sale.type == 'sale':
                    Property.objects.filter(pk=sale.property_id).update(status='sold')
                ActivityLog.log(request, 'payment', pay, {'amount': ['', str(pay.amount)], 'method': ['', pay.method], 'txn': ['', pay.transaction_id]})
                messages.success(request, f'Payment {pay.receipt_no} recorded.')
                return redirect('portal:sale_detail', pk=pk)
        elif act == 'refund' and request.user.has_perm('finance.add_refund'):
            rform = RefundForm(request.POST, sale=sale, prefix='ref')
            if rform.is_valid():
                r = rform.save(commit=False)
                r.sale, r.refunded_by = sale, request.user
                r.save()
                sale.refresh_status()
                ActivityLog.log(request, 'refund', r, {'amount': ['', str(r.amount)], 'reason': ['', r.reason]})
                messages.success(request, 'Refund recorded.')
                return redirect('portal:sale_detail', pk=pk)
        elif act == 'cancel' and request.user.has_perm('finance.change_sale'):
            reason = request.POST.get('reason', '').strip()
            if not reason:
                messages.error(request, 'A cancellation reason is required.')
            else:
                sale.status, sale.cancel_reason, sale.cancelled_at = 'cancelled', reason, timezone.localdate()
                sale.save(update_fields=['status', 'cancel_reason', 'cancelled_at'])
                Property.objects.filter(pk=sale.property_id).update(status='available')
                ActivityLog.log(request, 'cancel', sale, {'status': ['active', 'cancelled'], 'reason': ['', reason]})
                messages.success(request, 'Deal cancelled. The property is available again. Record a refund if money must be returned.')
                return redirect('portal:sale_detail', pk=pk)
    summary = [('Total price', sale.total_price, ''), ('Discount', sale.discount, 'text-ink/50'), ('Net price', sale.net_price, ''),
               ('Paid', sale.paid, 'text-emerald-700'), ('Due', sale.due, 'text-red-600' if sale.due else '')]
    return render(request, 'portal/sale_detail.html', {
        'sale': sale, 'summary': summary, 'schedule': sale.schedule(), 'payments': sale.payments.select_related('received_by'),
        'refunds': sale.refunds.select_related('refunded_by'), 'pform': pform, 'rform': rform,
        'logs': ActivityLog.objects.filter(Q(model='Sale', object_id=str(sale.pk)) |
                                           Q(model='Payment', object_id__in=[str(i) for i in sale.payments.values_list('id', flat=True)]))[:20]})


@staff_required('finance.view_payment')
def receipt(request, pk):
    pay = get_object_or_404(Payment.objects.select_related('sale__customer', 'sale__property', 'received_by'), pk=pk)
    return render(request, 'portal/receipt.html', {'pay': pay, 'sale': pay.sale})


@staff_required('finance.view_customer')
def customer_ledger(request, pk):
    c = get_object_or_404(Customer, pk=pk)
    sales = c.sales.select_related('property').prefetch_related('payments', 'refunds', 'installments')
    entries = []
    for s in sales:
        entries.append((s.sale_date, 0, f'{s.sale_no} · {s.property.title} (net price)', s.net_price, ZERO, s))
        for p in s.payments.all():
            entries.append((p.date, 1, f'Payment {p.receipt_no} · {p.get_method_display()} {p.transaction_id}', ZERO, p.amount, s))
        for r in s.refunds.all():
            entries.append((r.date, 2, f'Refund paid to customer · {r.reason}', r.amount, ZERO, s))
        if s.status == 'cancelled':
            entries.append((s.cancelled_at or s.sale_date, 3, f'{s.sale_no} cancelled — price reversed · {s.cancel_reason}', -s.net_price, ZERO, s))
    entries.sort(key=lambda e: (e[0], e[1]))
    bal, rows = ZERO, []
    for d, _, text, debit, credit, s in entries:
        bal += debit - credit
        rows.append({'date': d, 'text': text, 'debit': debit, 'credit': credit, 'balance': bal, 'sale': s})
    t = c.totals()
    tiles = [('Net purchase value', t['net'], ''), ('Total paid', t['paid'], 'text-emerald-700'), ('Outstanding', t['due'], 'text-red-600' if t['due'] else '')]
    return render(request, 'portal/customer_ledger.html', {'c': c, 'sales': sales, 'rows': rows, 'tiles': tiles})


def _range(request):
    today = timezone.localdate()
    return request.GET.get('from') or str(today.replace(day=1)), request.GET.get('to') or str(today)


@staff_required('finance.view_payment')
def report_collections(request):
    d1, d2 = _range(request)
    pays = Payment.objects.filter(date__range=[d1, d2]).select_related('sale__customer', 'sale__property', 'received_by')
    refs = Refund.objects.filter(date__range=[d1, d2]).select_related('sale__customer')
    if request.GET.get('method'):
        pays, refs = pays.filter(method=request.GET['method']), refs.filter(method=request.GET['method'])
    gross = pays.aggregate(s=Sum('amount'))['s'] or ZERO
    refunded = refs.aggregate(s=Sum('amount'))['s'] or ZERO
    by_method = {k: [v, ZERO, ZERO] for k, v in METHODS}
    for r in pays.values('method').annotate(s=Sum('amount')):
        by_method[r['method']][1] = r['s']
    for r in refs.values('method').annotate(s=Sum('amount')):
        by_method[r['method']][2] = r['s']
    by_method = [(v[0], v[1], v[2], v[1] - v[2]) for v in by_method.values() if v[1] or v[2]]
    return render(request, 'portal/report_collections.html', {'pays': pays, 'refs': refs, 'gross': gross, 'refunded': refunded,
                                                              'net': gross - refunded, 'by_method': by_method, 'd1': d1, 'd2': d2,
                                                              'methods': METHODS, 'method': request.GET.get('method', '')})


@staff_required('finance.view_sale')
def report_dues(request):
    today = timezone.localdate()
    rows = []
    for s in Sale.objects.filter(status='active').select_related('customer', 'property').prefetch_related('installments', 'payments', 'refunds'):
        sched = s.schedule(today)
        nxt = next((r for r in sched if r['status'] in ('upcoming', 'partial')), None)
        rows.append({'s': s, 'due': s.due, 'overdue': sum((r['balance'] for r in sched if r['status'] == 'overdue'), ZERO),
                     'overdue_n': sum(1 for r in sched if r['status'] == 'overdue'), 'next': nxt})
    if request.GET.get('only') == 'overdue':
        rows = [r for r in rows if r['overdue'] > 0]
    rows.sort(key=lambda r: -r['overdue'])
    return render(request, 'portal/report_dues.html', {'rows': rows, 'total_due': sum((r['due'] for r in rows), ZERO),
                                                       'total_overdue': sum((r['overdue'] for r in rows), ZERO), 'today': today,
                                                       'only': request.GET.get('only', '')})
