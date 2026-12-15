"""Customer money tracking: sale/rent agreements, installment schedules, payments, refunds.

Accounting rules (one place, used by every report):
  net_price      = total_price - discount
  paid           = sum(payments) - sum(refunds)
  due            = net_price - paid                (cancelled sales: due = 0)
  installment    = schedule rows; payments are applied oldest-first (FIFO) to decide paid / partial / overdue
  collection(d)  = payments dated d - refunds dated d     (cash basis, by transaction date)
"""
from datetime import date
from decimal import Decimal

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils import timezone

ZERO = Decimal('0')
computed = property  # alias: Sale has a field named `property` that shadows the builtin
METHODS = [('cash', 'Cash'), ('bank', 'Bank Transfer'), ('cheque', 'Cheque'), ('bkash', 'bKash'),
           ('nagad', 'Nagad'), ('rocket', 'Rocket'), ('card', 'Card')]


class Customer(models.Model):
    code = models.CharField(max_length=20, unique=True, blank=True)
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30, db_index=True)
    email = models.EmailField(blank=True)
    nid = models.CharField('NID / Passport', max_length=40, blank=True)
    address = models.TextField(blank=True)
    photo = models.FileField(upload_to='customers/', blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']

    def save(self, *a, **kw):
        super().save(*a, **kw)
        if not self.code:
            self.code = f'C{self.pk:05d}'
            super().save(update_fields=['code'])

    def __str__(self):
        return f'{self.name} ({self.phone})'

    def totals(self):
        sales = [s for s in self.sales.all() if s.status != 'cancelled']
        net = sum((s.net_price for s in sales), ZERO)
        paid = sum((s.paid for s in self.sales.all()), ZERO)
        return {'net': net, 'paid': paid, 'due': sum((s.due for s in sales), ZERO)}


class Sale(models.Model):
    TYPES = [('sale', 'Sale'), ('rent', 'Rent agreement')]
    STATUS = [('active', 'Active'), ('completed', 'Fully paid'), ('cancelled', 'Cancelled')]
    FREQ = [(1, 'Monthly'), (3, 'Quarterly'), (6, 'Half-yearly'), (12, 'Yearly')]
    sale_no = models.CharField('Deal No', max_length=20, unique=True, blank=True)
    type = models.CharField(max_length=5, choices=TYPES, default='sale')
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name='sales')
    property = models.ForeignKey('properties.Property', on_delete=models.PROTECT, related_name='sales')
    sale_date = models.DateField(default=timezone.localdate)
    total_price = models.DecimalField(max_digits=14, decimal_places=2)
    discount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    booking_amount = models.DecimalField('Booking / down payment', max_digits=14, decimal_places=2, default=0)
    installment_count = models.PositiveIntegerField(default=0, help_text='Number of installments after booking (0 = one-time)')
    installment_start = models.DateField(null=True, blank=True)
    frequency_months = models.PositiveSmallIntegerField(choices=FREQ, default=1)
    status = models.CharField(max_length=10, choices=STATUS, default='active', db_index=True)
    cancel_reason = models.TextField(blank=True)
    cancelled_at = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']

    def __str__(self):
        return f'{self.sale_no} – {self.customer.name}'

    def save(self, *a, **kw):
        super().save(*a, **kw)
        if not self.sale_no:
            self.sale_no = f'DL{self.sale_date:%y}{self.pk:04d}'
            super().save(update_fields=['sale_no'])

    # ----- money -----
    @computed
    def net_price(self):
        return self.total_price - self.discount

    @computed
    def paid(self):
        p = self.payments.aggregate(s=Sum('amount'))['s'] or ZERO
        r = self.refunds.aggregate(s=Sum('amount'))['s'] or ZERO
        return p - r

    @computed
    def due(self):
        return ZERO if self.status == 'cancelled' else max(ZERO, self.net_price - self.paid)

    @computed
    def progress(self):
        return 0 if not self.net_price else min(100, int(self.paid / self.net_price * 100))

    def build_schedule(self):
        """(Re)generate installments: #0 booking, then equal installments; last one absorbs rounding."""
        self.refresh_from_db()
        self.installments.all().delete()
        rows = []
        if self.booking_amount > 0:
            rows.append(Installment(sale=self, number=0, title='Booking money', due_date=self.sale_date, amount=self.booking_amount))
        rest = self.net_price - self.booking_amount
        n = self.installment_count
        if rest > 0 and n == 0:
            rows.append(Installment(sale=self, number=1, title='Full payment', due_date=self.installment_start or self.sale_date, amount=rest))
        elif rest > 0:
            each = (rest / n).quantize(Decimal('1'))
            start = self.installment_start or (self.sale_date + relativedelta(months=self.frequency_months))
            for i in range(n):
                amt = each if i < n - 1 else rest - each * (n - 1)
                rows.append(Installment(sale=self, number=i + 1, title=f'Installment {i + 1}',
                                        due_date=start + relativedelta(months=self.frequency_months * i), amount=amt))
        Installment.objects.bulk_create(rows)

    def schedule(self, today=None):
        """Installments annotated with FIFO-allocated paid amount and status."""
        today = today or timezone.localdate()
        pool = self.paid
        out = []
        for ins in self.installments.all():
            applied = min(pool, ins.amount) if pool > 0 else ZERO
            pool -= applied
            if applied >= ins.amount:
                st = 'paid'
            elif ins.due_date < today:
                st = 'overdue'
            elif applied > 0:
                st = 'partial'
            else:
                st = 'upcoming'
            out.append({'i': ins, 'paid': applied, 'balance': ins.amount - applied, 'status': st})
        return out

    def overdue_amount(self, today=None):
        if self.status == 'cancelled':
            return ZERO
        return sum((r['balance'] for r in self.schedule(today) if r['status'] == 'overdue'), ZERO)

    def refresh_status(self):
        if self.status != 'cancelled':
            self.status = 'completed' if self.due <= 0 else 'active'
            self.save(update_fields=['status'])


class Installment(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='installments')
    number = models.PositiveIntegerField()
    title = models.CharField(max_length=60)
    due_date = models.DateField(db_index=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        ordering = ['number']


class Payment(models.Model):
    receipt_no = models.CharField(max_length=20, unique=True, blank=True)
    sale = models.ForeignKey(Sale, on_delete=models.PROTECT, related_name='payments')
    date = models.DateField(default=timezone.localdate, db_index=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=10, choices=METHODS, default='cash')
    transaction_id = models.CharField('Transaction / cheque no', max_length=80, blank=True)
    note = models.CharField(max_length=255, blank=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']

    def save(self, *a, **kw):
        super().save(*a, **kw)
        if not self.receipt_no:
            self.receipt_no = f'MR{self.date:%y%m}{self.pk:05d}'
            super().save(update_fields=['receipt_no'])

    def __str__(self):
        return self.receipt_no


class Refund(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.PROTECT, related_name='refunds')
    date = models.DateField(default=timezone.localdate, db_index=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=10, choices=METHODS, default='cash')
    transaction_id = models.CharField(max_length=80, blank=True)
    reason = models.CharField(max_length=255)
    refunded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']

    def __str__(self):
        return f'Refund {self.amount} – {self.sale.sale_no}'
