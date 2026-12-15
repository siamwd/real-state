from django.db import models
from django.urls import reverse

from core.models import unique_slug


class Category(models.Model):
    name = models.CharField(max_length=60)
    name_bn = models.CharField('Name (Bangla)', max_length=60, blank=True)
    slug = models.SlugField(max_length=80, unique=True, blank=True)
    icon = models.CharField(max_length=30, default='home')
    image = models.FileField(upload_to='categories/', blank=True)
    description = models.CharField(max_length=200, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']
        verbose_name_plural = 'Categories'

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*a, **kw)

    def __str__(self):
        return self.name


class Location(models.Model):
    """Two levels: City (no parent) → Area (parent = city)."""
    name = models.CharField(max_length=80)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='children',
                               help_text='Leave empty for a city; choose a city for an area')
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    image = models.FileField(upload_to='locations/', blank=True)
    is_popular = models.BooleanField(default=False, help_text='Show on homepage')
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['parent__name', 'order', 'name']

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = unique_slug(self, f'{self.name} {self.parent.name}' if self.parent else self.name)
        super().save(*a, **kw)

    def __str__(self):
        return f'{self.name}, {self.parent.name}' if self.parent else self.name


class Amenity(models.Model):
    name = models.CharField(max_length=60, unique=True)
    icon = models.CharField(max_length=30, default='check')

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Amenities'

    def __str__(self):
        return self.name


class Agent(models.Model):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    designation = models.CharField(max_length=120, default='Senior Property Advisor')
    photo = models.FileField(upload_to='agents/', blank=True)
    phone = models.CharField(max_length=30)
    whatsapp = models.CharField(max_length=30, blank=True, help_text='International format, digits only')
    email = models.EmailField(blank=True)
    bio = models.TextField(blank=True)
    languages = models.CharField(max_length=120, default='Bangla, English')
    specialties = models.CharField(max_length=200, blank=True, help_text='e.g. Luxury flats, Gulshan & Banani')
    years_experience = models.PositiveSmallIntegerField(default=5)
    deals_closed = models.PositiveIntegerField(default=0)
    rating = models.DecimalField(max_digits=2, decimal_places=1, default=4.9)
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*a, **kw)

    def get_absolute_url(self):
        return reverse('agent_detail', args=[self.slug])

    TONES = ['from-forest to-ink', 'from-brass to-forest', 'from-ink-3 to-ink', 'from-forest-light to-forest', 'from-brass-light to-brass']

    def tone(self):
        return self.TONES[(self.pk or 0) % len(self.TONES)]

    def initials(self):
        return ''.join(w[0] for w in self.name.replace('.', ' ').split()[:2]).upper()

    def __str__(self):
        return self.name


class Project(models.Model):
    """A development (building / township) that can contain many unit listings."""
    STATUS = [('upcoming', 'Upcoming'), ('ongoing', 'Under construction'), ('ready', 'Ready to move')]
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    developer = models.CharField(max_length=120)
    status = models.CharField(max_length=10, choices=STATUS, default='ongoing', db_index=True)
    location = models.ForeignKey(Location, on_delete=models.PROTECT, related_name='projects')
    address = models.CharField(max_length=255)
    summary = models.CharField(max_length=255)
    description = models.TextField()
    price_from = models.DecimalField(max_digits=14, decimal_places=2)
    price_to = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    unit_sizes = models.CharField(max_length=120, blank=True, help_text='e.g. 1,450 – 3,200 sqft')
    total_units = models.PositiveIntegerField(default=0)
    floors = models.PositiveSmallIntegerField(null=True, blank=True)
    land_area = models.CharField(max_length=60, blank=True, help_text='e.g. 22 katha')
    handover = models.CharField(max_length=40, blank=True)
    progress = models.PositiveSmallIntegerField(default=0, help_text='Construction progress %')
    cover = models.FileField(upload_to='projects/')
    brochure = models.FileField(upload_to='brochures/', blank=True)
    video_url = models.URLField(blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    amenities = models.ManyToManyField(Amenity, blank=True)
    is_featured = models.BooleanField(default=True)
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_featured', '-created_at']

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*a, **kw)

    def get_absolute_url(self):
        return reverse('project_detail', args=[self.slug])

    @property
    def youtube_id(self):
        import re
        m = re.search(r'(?:v=|youtu\.be/|embed/|shorts/)([\w-]{11})', self.video_url or '')
        return m.group(1) if m else ''

    def __str__(self):
        return self.name


class ProjectImage(models.Model):
    KIND = [('photo', 'Photo'), ('floor', 'Floor plan')]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='images')
    image = models.FileField(upload_to='projects/')
    kind = models.CharField(max_length=5, choices=KIND, default='photo')
    caption = models.CharField(max_length=120, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['kind', 'order', 'id']


class PropertyQuerySet(models.QuerySet):
    def public(self):
        return self.filter(is_published=True).select_related('category', 'location__parent')


class Property(models.Model):
    PURPOSE = [('sale', 'For Sale'), ('rent', 'For Rent')]
    STATUS = [('available', 'Available'), ('booked', 'Booked'), ('sold', 'Sold'), ('rented', 'Rented')]
    PRICE_UNIT = [('total', 'Total'), ('month', 'per month'), ('katha', 'per katha'), ('sqft', 'per sqft')]
    AREA_UNIT = [('sqft', 'sqft'), ('katha', 'katha'), ('decimal', 'decimal'), ('bigha', 'bigha')]
    FACING = [('', '—'), ('north', 'North'), ('south', 'South'), ('east', 'East'), ('west', 'West'),
              ('south-east', 'South-East'), ('north-east', 'North-East')]

    code = models.CharField('Property ID', max_length=20, unique=True, blank=True)
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='properties')
    purpose = models.CharField(max_length=10, choices=PURPOSE, default='sale', db_index=True)
    status = models.CharField(max_length=10, choices=STATUS, default='available', db_index=True)
    location = models.ForeignKey(Location, on_delete=models.PROTECT, related_name='properties', help_text='Choose the area')
    address = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=14, decimal_places=2, db_index=True)
    price_unit = models.CharField(max_length=10, choices=PRICE_UNIT, default='total')
    is_negotiable = models.BooleanField(default=True)
    area_size = models.DecimalField(max_digits=10, decimal_places=2, db_index=True)
    area_unit = models.CharField(max_length=10, choices=AREA_UNIT, default='sqft')
    bedrooms = models.PositiveSmallIntegerField(default=0)
    bathrooms = models.PositiveSmallIntegerField(default=0)
    balconies = models.PositiveSmallIntegerField(default=0)
    parking = models.PositiveSmallIntegerField(default=0)
    floor = models.CharField(max_length=20, blank=True, help_text='e.g. 7th')
    total_floors = models.PositiveSmallIntegerField(null=True, blank=True)
    facing = models.CharField(max_length=12, choices=FACING, blank=True)
    handover = models.CharField('Handover / built', max_length=40, blank=True, help_text='e.g. Ready, Dec 2027')
    road_width = models.CharField(max_length=30, blank=True, help_text='For land, e.g. 30 ft')
    summary = models.CharField(max_length=255, blank=True, help_text='One line shown on cards')
    description = models.TextField()
    amenities = models.ManyToManyField(Amenity, blank=True)
    agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.SET_NULL, related_name='properties')
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.SET_NULL, related_name='units',
                                help_text='If this is a unit in one of your projects')
    nearby = models.TextField('Nearby places', blank=True,
                              help_text='One per line:  Type | Name | Distance   (types: school, hospital, mall, mosque, transport, park, bank)')
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    cover = models.FileField(upload_to='properties/', blank=True)
    video_url = models.URLField(blank=True, help_text='YouTube link')
    video_file = models.FileField(upload_to='videos/', blank=True)
    is_featured = models.BooleanField(default=False, db_index=True)
    is_published = models.BooleanField(default=True, db_index=True)
    views = models.PositiveIntegerField(default=0)
    meta_title = models.CharField(max_length=70, blank=True)
    meta_description = models.CharField(max_length=170, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = PropertyQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Properties'

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        super().save(*a, **kw)
        if not self.code:
            self.code = f'DPE-{self.pk:05d}'
            super().save(update_fields=['code'])

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('property_detail', args=[self.slug])

    @property
    def cover_url(self):
        if self.cover:
            return self.cover.url
        img = next((i for i in self.images.all() if i.kind == 'photo'), None)
        return img.image.url if img else ''

    def photos(self):
        return [i for i in self.images.all() if i.kind == 'photo']

    def floor_plans(self):
        return [i for i in self.images.all() if i.kind == 'floor']

    @property
    def youtube_id(self):
        import re
        m = re.search(r'(?:v=|youtu\.be/|embed/|shorts/)([\w-]{11})', self.video_url or '')
        return m.group(1) if m else ''

    NEARBY_ICONS = {'school': 'file', 'hospital': 'plus', 'mall': 'tag', 'mosque': 'home', 'transport': 'car', 'park': 'land', 'bank': 'wallet'}

    def nearby_list(self):
        out = []
        for line in (self.nearby or '').splitlines():
            parts = [x.strip() for x in line.split('|')]
            if len(parts) >= 2 and parts[1]:
                kind = parts[0].lower()
                out.append({'kind': kind.title(), 'icon': self.NEARBY_ICONS.get(kind, 'pin'), 'name': parts[1],
                            'distance': parts[2] if len(parts) > 2 else ''})
        return out

    @property
    def map_query(self):
        if self.latitude and self.longitude:
            return f'{self.latitude},{self.longitude}'
        return f'{self.address}, {self.location}'


class PropertyImage(models.Model):
    KIND = [('photo', 'Photo'), ('floor', 'Floor plan')]
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='images')
    image = models.FileField(upload_to='properties/')
    kind = models.CharField(max_length=5, choices=KIND, default='photo')
    caption = models.CharField(max_length=120, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']
