from django.conf import settings
from django.db import models


class Inquiry(models.Model):
    STATUS = [('new', 'New'), ('contacted', 'Contacted'), ('negotiating', 'Negotiating'), ('won', 'Converted'), ('lost', 'Closed / Lost')]
    property = models.ForeignKey('properties.Property', null=True, blank=True, on_delete=models.SET_NULL, related_name='inquiries')
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    message = models.TextField(blank=True)
    budget = models.CharField(max_length=60, blank=True)
    source = models.CharField(max_length=30, default='website')
    status = models.CharField(max_length=15, choices=STATUS, default='new', db_index=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    notes = models.TextField(blank=True, help_text='Internal follow-up notes')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Inquiries'

    def __str__(self):
        return f'{self.name} – {self.property or "General"}'


class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    subject = models.CharField(max_length=160, blank=True)
    message = models.TextField()
    is_read = models.BooleanField(default=False, db_index=True)
    replied = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name}: {self.subject or self.message[:40]}'


class VisitAppointment(models.Model):
    STATUS = [('pending', 'Pending'), ('confirmed', 'Confirmed'), ('completed', 'Visited'), ('cancelled', 'Cancelled'), ('no_show', 'No-show')]
    TIME_SLOTS = [('10:00', '10:00 AM'), ('11:30', '11:30 AM'), ('13:00', '1:00 PM'), ('15:00', '3:00 PM'), ('16:30', '4:30 PM'), ('18:00', '6:00 PM')]
    property = models.ForeignKey('properties.Property', null=True, blank=True, on_delete=models.SET_NULL, related_name='visits')
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    date = models.DateField(db_index=True)
    time_slot = models.CharField(max_length=5, choices=TIME_SLOTS, default='11:30')
    note = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default='pending', db_index=True)
    agent = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    internal_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', 'time_slot']

    def __str__(self):
        return f'{self.name} – {self.date} {self.get_time_slot_display()}'


class Subscriber(models.Model):
    """Newsletter + property alert: notify when a listing matching these criteria is published."""
    name = models.CharField(max_length=120, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    purpose = models.CharField(max_length=10, blank=True, choices=[('', 'Any'), ('sale', 'Buy'), ('rent', 'Rent')])
    category = models.ForeignKey('properties.Category', null=True, blank=True, on_delete=models.SET_NULL)
    location = models.ForeignKey('properties.Location', null=True, blank=True, on_delete=models.SET_NULL)
    max_price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.email

    def criteria(self):
        bits = [self.get_purpose_display() if self.purpose else '', self.category.name if self.category else '',
                f'in {self.location}' if self.location else '', f'under ৳{self.max_price:,.0f}' if self.max_price else '']
        return ' '.join(b for b in bits if b) or 'All new listings'

    def matching(self):
        from properties.models import Property
        qs = Property.objects.public().filter(created_at__gte=self.created_at)
        if self.purpose:
            qs = qs.filter(purpose=self.purpose)
        if self.category_id:
            qs = qs.filter(category_id=self.category_id)
        if self.location_id:
            qs = qs.filter(models.Q(location_id=self.location_id) | models.Q(location__parent_id=self.location_id))
        if self.max_price:
            qs = qs.filter(price__lte=self.max_price)
        return qs
