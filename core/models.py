from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


def unique_slug(instance, value, field='slug'):
    base = slugify(value)[:180] or 'item'
    slug, n = base, 2
    Model = type(instance)
    while Model.objects.filter(**{field: slug}).exclude(pk=instance.pk).exists():
        slug, n = f'{base}-{n}', n + 1
    return slug


class SiteSetting(models.Model):
    """Singleton: branding, contact, SEO and homepage numbers."""
    site_name = models.CharField(max_length=120, default='Dhaka Prime Estates')
    tagline = models.CharField(max_length=200, default='Find a place that feels like home')
    logo = models.FileField(upload_to='site/', blank=True)
    favicon = models.FileField(upload_to='site/', blank=True)
    phone = models.CharField(max_length=30, default='+8801700000000')
    whatsapp = models.CharField(max_length=30, default='8801700000000', help_text='International format, digits only')
    email = models.EmailField(default='hello@example.com')
    address = models.TextField(default='Level 9, Gulshan Avenue, Dhaka 1212')
    office_hours = models.CharField(max_length=120, default='Sat – Thu, 10:00 AM – 7:00 PM')
    map_embed_query = models.CharField(max_length=200, default='Gulshan Avenue, Dhaka',
                                       help_text='Address or "lat,lng" for the office map on Contact page')
    facebook = models.URLField(blank=True)
    instagram = models.URLField(blank=True)
    youtube = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    # About / homepage
    about_title = models.CharField(max_length=200, default='Two decades of finding the right address')
    about_text = models.TextField(blank=True)
    years_experience = models.PositiveIntegerField(default=18)
    happy_clients = models.PositiveIntegerField(default=2400)
    properties_sold = models.PositiveIntegerField(default=1350)
    # SEO
    meta_title = models.CharField(max_length=70, default='Dhaka Prime Estates – Flats, Land, Houses & Offices in Bangladesh')
    meta_description = models.CharField(max_length=170, default='Buy or rent verified flats, land, houses and office space across Dhaka. Book a visit in minutes.')
    meta_keywords = models.CharField(max_length=255, blank=True, default='flat for sale dhaka, land for sale, apartment rent gulshan')
    google_analytics_id = models.CharField(max_length=30, blank=True, help_text='e.g. G-XXXXXXX')
    footer_text = models.CharField(max_length=255, blank=True, default='Verified listings. Transparent deals. Lifelong service.')

    def __str__(self):
        return self.site_name

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Banner(models.Model):
    eyebrow = models.CharField(max_length=120, blank=True)
    title = models.CharField(max_length=160)
    highlight = models.CharField(max_length=60, blank=True, help_text='Word(s) in the title shown in accent italic')
    subtitle = models.CharField(max_length=255, blank=True)
    image = models.FileField(upload_to='banners/')
    button_text = models.CharField(max_length=40, blank=True)
    button_link = models.CharField(max_length=255, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.title

    def title_parts(self):
        if self.highlight and self.highlight in self.title:
            a, b = self.title.split(self.highlight, 1)
            return a, self.highlight, b
        return self.title, '', ''


class Service(models.Model):
    title = models.CharField(max_length=120)
    icon = models.CharField(max_length=30, default='home', help_text='Icon name: home, key, scale, chart, shield, hammer, map, file')
    summary = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.title


class Testimonial(models.Model):
    name = models.CharField(max_length=100)
    designation = models.CharField(max_length=120, blank=True)
    photo = models.FileField(upload_to='testimonials/', blank=True)
    quote = models.TextField()
    rating = models.PositiveSmallIntegerField(default=5)
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', '-id']

    def __str__(self):
        return self.name


class FAQ(models.Model):
    question = models.CharField(max_length=255)
    answer = models.TextField()
    show_on_home = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'id']
        verbose_name = 'FAQ'

    def __str__(self):
        return self.question


class BlogPost(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    category = models.CharField(max_length=60, default='Buying Guide')
    cover = models.FileField(upload_to='blog/', blank=True)
    excerpt = models.CharField(max_length=300)
    body = models.TextField(help_text='HTML allowed (bold, headings, lists)')
    author = models.CharField(max_length=100, default='Editorial Team')
    is_published = models.BooleanField(default=True)
    published_at = models.DateTimeField(auto_now_add=True)
    meta_title = models.CharField(max_length=70, blank=True)
    meta_description = models.CharField(max_length=170, blank=True)

    class Meta:
        ordering = ['-published_at']

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        super().save(*a, **kw)

    def get_absolute_url(self):
        return reverse('blog_detail', args=[self.slug])

    def read_minutes(self):
        return max(1, len(self.body.split()) // 200)

    def __str__(self):
        return self.title


class ActivityLog(models.Model):
    """Audit trail for every create / update / delete / payment in the admin portal."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=20)
    model = models.CharField(max_length=60)
    object_id = models.CharField(max_length=40, blank=True)
    object_repr = models.CharField(max_length=255, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-id']

    @classmethod
    def log(cls, request, action, obj, changes=None):
        ip = (request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip() or request.META.get('REMOTE_ADDR')) if request else None
        return cls.objects.create(user=request.user if request and request.user.is_authenticated else None, action=action,
                                  model=obj._meta.verbose_name.title(), object_id=str(obj.pk or ''), object_repr=str(obj)[:255],
                                  changes=changes or {}, ip=ip or None)
