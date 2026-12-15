from .models import SiteSetting


def site(request):
    from properties.models import Category
    s = SiteSetting.get()
    compare = request.session.get('compare', []) if hasattr(request, 'session') else []
    social = [(n, getattr(s, n)) for n in ('facebook', 'instagram', 'youtube', 'linkedin') if getattr(s, n)]
    nav_counts = {}
    if request.path.startswith('/portal/') and request.user.is_authenticated and request.user.is_staff:
        from crm.models import ContactMessage, Inquiry, VisitAppointment
        nav_counts = {'inq': Inquiry.objects.filter(status='new').count(),
                      'visit': VisitAppointment.objects.filter(status='pending').count(),
                      'msg': ContactMessage.objects.filter(is_read=False).count()}
    saved = request.session.get('saved', []) if hasattr(request, 'session') else []
    from django.urls import reverse
    drawer = [(reverse('property_list') + '?purpose=sale', 'Buy'), (reverse('property_list') + '?purpose=rent', 'Rent'),
              (reverse('property_list') + '?view=map', 'Map search'), (reverse('projects'), 'New projects'), (reverse('agents'), 'Advisors'),
              (reverse('saved'), 'Saved'), (reverse('blog_list'), 'Journal'), (reverse('contact'), 'Contact')]
    return {'site': s, 'nav_counts': nav_counts, 'drawer_links': drawer, 'saved_ids': [int(i) for i in saved], 'saved_count': len(saved), 'compare_ids': [int(i) for i in compare], 'compare_count': len(compare),
            'nav_categories': Category.objects.all(), 'social_links': social}
