import re

from django import forms
from django.utils import timezone

from .models import ContactMessage, Inquiry, Subscriber, VisitAppointment

FIELD = ('w-full rounded-xl border border-stone-300 bg-white px-4 py-3 text-[15px] text-ink placeholder-stone-400 '
         'outline-none transition focus:border-brass focus:ring-4 focus:ring-brass/15')


def _style(form):
    for f in form.fields.values():
        f.widget.attrs.setdefault('class', FIELD)
        if f.label:
            f.widget.attrs.setdefault('placeholder', f.label + (' *' if f.required else ''))


def clean_bd_phone(raw):
    p = re.sub(r'[^\d+]', '', raw or '')
    if len(re.sub(r'\D', '', p)) < 10:
        raise forms.ValidationError('Please enter a valid phone number.')
    return p


class HoneypotMixin(forms.Form):
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={'tabindex': '-1', 'autocomplete': 'off'}))

    def clean_website(self):
        if self.cleaned_data.get('website'):
            raise forms.ValidationError('Spam detected.')
        return ''


class InquiryForm(HoneypotMixin, forms.ModelForm):
    class Meta:
        model = Inquiry
        fields = ['name', 'phone', 'email', 'budget', 'message']
        widgets = {'message': forms.Textarea(attrs={'rows': 3})}
        labels = {'name': 'Your name', 'phone': 'Phone number', 'email': 'Email', 'budget': 'Budget (optional)', 'message': 'Message'}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        _style(self)

    def clean_phone(self):
        return clean_bd_phone(self.cleaned_data['phone'])


class AppointmentForm(HoneypotMixin, forms.ModelForm):
    class Meta:
        model = VisitAppointment
        fields = ['name', 'phone', 'email', 'date', 'time_slot', 'note']
        widgets = {'date': forms.DateInput(attrs={'type': 'date'}), 'note': forms.Textarea(attrs={'rows': 2})}
        labels = {'name': 'Your name', 'phone': 'Phone number', 'email': 'Email', 'date': 'Preferred date',
                  'time_slot': 'Time', 'note': 'Anything we should know?'}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        _style(self)
        self.fields['date'].widget.attrs['min'] = str(timezone.localdate())

    def clean_phone(self):
        return clean_bd_phone(self.cleaned_data['phone'])

    def clean_date(self):
        d = self.cleaned_data['date']
        if d < timezone.localdate():
            raise forms.ValidationError('Please choose today or a future date.')
        if d.weekday() == 4:  # Friday
            raise forms.ValidationError('We are closed on Fridays. Please choose another day.')
        return d


class ContactForm(HoneypotMixin, forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ['name', 'phone', 'email', 'subject', 'message']
        widgets = {'message': forms.Textarea(attrs={'rows': 5})}
        labels = {'name': 'Your name', 'phone': 'Phone', 'email': 'Email', 'subject': 'Subject', 'message': 'How can we help?'}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        _style(self)
        self.fields['phone'].required = True

    def clean_phone(self):
        return clean_bd_phone(self.cleaned_data['phone'])


class SubscribeForm(forms.ModelForm):
    class Meta:
        model = Subscriber
        fields = ['name', 'email', 'phone', 'purpose', 'category', 'location', 'max_price']
