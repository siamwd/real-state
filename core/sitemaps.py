from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from properties.models import Property

from .models import BlogPost


class StaticSitemap(Sitemap):
    priority = 0.6

    def items(self):
        return ['home', 'property_list', 'projects', 'agents', 'about', 'services', 'blog_list', 'faq', 'contact']

    def location(self, item):
        return reverse(item)


class PropertySitemap(Sitemap):
    changefreq, priority = 'weekly', 0.9

    def items(self):
        return Property.objects.filter(is_published=True)

    def lastmod(self, o):
        return o.updated_at


class BlogSitemap(Sitemap):
    priority = 0.5

    def items(self):
        return BlogPost.objects.filter(is_published=True)


class ProjectSitemap(Sitemap):
    priority = 0.8

    def items(self):
        from properties.models import Project
        return Project.objects.filter(is_published=True)


class AgentSitemap(Sitemap):
    priority = 0.4

    def items(self):
        from properties.models import Agent
        return Agent.objects.filter(is_active=True)
