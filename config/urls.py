from django.conf import settings
from django.conf.urls.static import static
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from core import views as cv
from core.sitemaps import AgentSitemap, BlogSitemap, ProjectSitemap, PropertySitemap, StaticSitemap
from properties import views as pv

urlpatterns = [
    path('', cv.home, name='home'),
    path('properties/', pv.property_list, name='property_list'),
    path('property/<slug:slug>/', pv.property_detail, name='property_detail'),
    path('compare/', pv.compare, name='compare'),
    path('compare/toggle/<int:pk>/', pv.compare_toggle, name='compare_toggle'),
    path('saved/', pv.saved, name='saved'),
    path('saved/toggle/<int:pk>/', pv.saved_toggle, name='saved_toggle'),
    path('agents/', pv.agents, name='agents'),
    path('agent/<slug:slug>/', pv.agent_detail, name='agent_detail'),
    path('projects/', pv.projects, name='projects'),
    path('project/<slug:slug>/', pv.project_detail, name='project_detail'),
    path('api/search/', pv.api_search, name='api_search'),
    path('api/map/', pv.api_map, name='api_map'),
    path('subscribe/', pv.subscribe, name='subscribe'),
    path('about/', cv.about, name='about'),
    path('services/', cv.services, name='services'),
    path('blog/', cv.blog_list, name='blog_list'),
    path('blog/<slug:slug>/', cv.blog_detail, name='blog_detail'),
    path('faq/', cv.faq, name='faq'),
    path('contact/', cv.contact, name='contact'),
    path('robots.txt', cv.robots),
    path('sitemap.xml', sitemap, {'sitemaps': {'static': StaticSitemap, 'properties': PropertySitemap, 'projects': ProjectSitemap, 'agents': AgentSitemap, 'blog': BlogSitemap}},
         name='django.contrib.sitemaps.views.sitemap'),
    path('portal/', include('portal.urls')),
]
handler404 = 'core.views.not_found'

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Serve uploaded media in production (Render)
from django.urls import re_path
from django.views.static import serve as media_serve
urlpatterns += [re_path(r'^media/(?P<path>.*)$', media_serve, {'document_root': settings.MEDIA_ROOT})]
