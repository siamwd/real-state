from django.urls import path

from . import views as v

app_name = 'portal'

urlpatterns = [
    path('login/', v.login_view, name='login'),
    path('logout/', v.logout_view, name='logout'),
    path('', v.dashboard, name='dashboard'),
    path('featured/', v.featured, name='featured'),
    path('property-image/<int:pk>/', v.property_image_action, name='property_image'),
    path('property/<int:pk>/quick/', v.property_quick, name='property_quick'),
    path('status/<str:kind>/<int:pk>/', v.quick_status, name='quick_status'),
    path('project-image/<int:pk>/delete/', v.project_image_delete, name='project_image_delete'),
    path('settings/', v.site_settings, name='settings'),
    path('activity/', v.activity_log, name='activity'),
    path('deals/', v.sale_list, name='sale_list'),
    path('deals/new/', v.sale_create, name='sale_add'),
    path('deals/<int:pk>/', v.sale_detail, name='sale_detail'),
    path('receipt/<int:pk>/', v.receipt, name='receipt'),
    path('customer/<int:pk>/ledger/', v.customer_ledger, name='customer_ledger'),
    path('reports/collections/', v.report_collections, name='report_collections'),
    path('reports/dues/', v.report_dues, name='report_dues'),
]
for c in (v.property_crud, v.agent_crud, v.project_crud, v.subscriber_crud, v.category_crud, v.location_crud, v.amenity_crud, v.banner_crud, v.blog_crud, v.testimonial_crud,
          v.faq_crud, v.service_crud, v.inquiry_crud, v.message_crud, v.appointment_crud, v.user_crud, v.customer_crud):
    urlpatterns += c.urls()
