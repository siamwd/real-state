"""Generic CRUD screens for the admin portal: permission-checked, searchable, filterable, audit-logged."""
from functools import wraps

from django import forms
from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.paginator import Paginator
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path

from core.models import ActivityLog

INPUT = ('w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm outline-none '
         'focus:border-brass focus:ring-2 focus:ring-brass/20')


def style_form(form):
    for f in form.fields.values():
        w = f.widget
        if isinstance(w, forms.CheckboxInput):
            w.attrs['class'] = 'h-4 w-4 rounded border-stone-300 accent-[#a8743a]'
        elif isinstance(w, forms.CheckboxSelectMultiple):
            w.attrs['class'] = 'cbgrid'
        elif isinstance(w, forms.ClearableFileInput) or isinstance(w, forms.FileInput):
            w.attrs['class'] = 'block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-ink file:px-3 file:py-2 file:text-white'
        else:
            w.attrs['class'] = INPUT
        if isinstance(w, forms.Textarea):
            w.attrs.setdefault('rows', 3)
        if isinstance(w, forms.DateInput):
            w.input_type = 'date'
    return form


class TwForm(forms.ModelForm):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        style_form(self)


def staff_required(perm=None):
    """Logged-in staff only; optionally require a Django model permission like 'properties.view_property'."""
    def deco(view):
        @wraps(view)
        def wrapper(request, *a, **kw):
            u = request.user
            if not u.is_authenticated or not u.is_staff:
                return redirect_to_login(request.get_full_path(), 'portal:login')
            perms = [perm] if isinstance(perm, str) else (perm or [])
            if perms and not any(u.has_perm(p) for p in perms):
                messages.error(request, 'You do not have permission to open that page.')
                return redirect('portal:dashboard')
            return view(request, *a, **kw)
        return wrapper
    return deco


def diff(form):
    out = {}
    for name in form.changed_data:
        if name in form.cleaned_data:
            old = form.initial.get(name)
            new = form.cleaned_data[name]
            out[name] = [str(old)[:120] if old is not None else '', str(new)[:120] if new is not None else '']
    return out


class Crud:
    template_list = 'portal/crud_list.html'
    template_form = 'portal/crud_form.html'

    def __init__(self, model, name, title, fields='__all__', list_display=(), search=(), filters=(), form_class=None,
                 row_actions=(), order=None, thumb=None, help_text='', can_add=True, plural=None, form_template=None,
                 widgets=None):
        self.model, self.name, self.title, self.plural = model, name, title, plural or title + 's'
        self.list_display, self.search, self.filters, self.row_actions = list_display, search, filters, row_actions
        self.order, self.thumb, self.help_text, self.can_add = order, thumb, help_text, can_add
        self.form_class = form_class or forms.modelform_factory(model, form=TwForm, fields=fields, widgets=widgets)
        if form_template:
            self.template_form = form_template
        m = model._meta
        self.perm = {a: f'{m.app_label}.{a}_{m.model_name}' for a in ('view', 'add', 'change', 'delete')}

    def cell(self, obj, attr):
        if callable(attr):
            return attr(obj)
        v = getattr(obj, attr)
        disp = getattr(obj, f'get_{attr}_display', None)
        if disp:
            return disp()
        if isinstance(v, bool):
            return '✓' if v else '—'
        return '' if v is None else v

    def get_queryset(self, request):
        qs = self.model.objects.all()
        qs = qs.order_by(*self.order) if self.order else (qs if qs.ordered else qs.order_by('-pk'))
        q = request.GET.get('q', '').strip()
        if q and self.search:
            cond = Q()
            for s in self.search:
                cond |= Q(**{f'{s}__icontains': q})
            qs = qs.filter(cond)
        for f in self.filters:
            val = request.GET.get(f)
            if val not in (None, ''):
                qs = qs.filter(**{f: {'1': True, '0': False}.get(val, val)} if self._is_bool(f) else {f: val})
        return qs

    def _is_bool(self, f):
        from django.db.models import BooleanField
        try:
            return isinstance(self.model._meta.get_field(f), BooleanField)
        except Exception:
            return False

    def filter_options(self):
        out = []
        for f in self.filters:
            field = self.model._meta.get_field(f)
            if field.choices:
                opts = [(str(k), v) for k, v in field.choices if k != '']
            elif self._is_bool(f):
                opts = [('1', 'Yes'), ('0', 'No')]
            elif field.is_relation:
                opts = [(str(o.pk), str(o)) for o in field.related_model.objects.all()[:200]]
            else:
                continue
            out.append((f, field.verbose_name.title(), opts))
        return out

    def list_view(self, request):
        page = Paginator(self.get_queryset(request), 20).get_page(request.GET.get('page'))
        rows = [(o, [self.cell(o, a) for _, a in self.list_display], self.thumb(o) if self.thumb else None) for o in page]
        return render(request, self.template_list, {
            'c': self, 'cols': [l for l, _ in self.list_display], 'rows': rows, 'page': page,
            'q': request.GET.get('q', ''), 'filter_opts': self.filter_options(), 'sel': request.GET,
            'can_add': self.can_add and request.user.has_perm(self.perm['add']),
            'can_change': request.user.has_perm(self.perm['change']), 'can_delete': request.user.has_perm(self.perm['delete'])})

    def after_save(self, request, obj, form, created):
        pass

    def form_view(self, request, pk=None):
        obj = get_object_or_404(self.model, pk=pk) if pk else None
        if not request.user.has_perm(self.perm['change' if obj else 'add']):
            messages.error(request, f'You do not have permission to {"edit" if obj else "add"} {self.plural.lower()}.')
            return redirect(f'portal:{self.name}_list')
        form = self.form_class(request.POST or None, request.FILES or None, instance=obj)
        if request.method == 'POST' and form.is_valid():
            changes = diff(form) if obj else {}
            saved = form.save()
            self.after_save(request, saved, form, obj is None)
            ActivityLog.log(request, 'update' if obj else 'create', saved, changes)
            messages.success(request, f'{self.title} saved.')
            if request.POST.get('_continue'):
                return redirect(f'portal:{self.name}_edit', pk=saved.pk)
            return redirect(f'portal:{self.name}_list')
        return render(request, self.template_form, {'c': self, 'form': form, 'obj': obj, **self.extra_context(request, obj)})

    def extra_context(self, request, obj):
        return {}

    def delete_view(self, request, pk):
        obj = get_object_or_404(self.model, pk=pk)
        if not request.user.has_perm(self.perm['delete']):
            messages.error(request, f'You do not have permission to delete {self.plural.lower()}.')
            return redirect(f'portal:{self.name}_list')
        if request.method == 'POST':
            try:
                rep = str(obj)
                ActivityLog.log(request, 'delete', obj, {'deleted': rep})
                obj.delete()
                messages.success(request, f'{self.title} deleted.')
            except ProtectedError:
                messages.error(request, 'Cannot delete — this record is linked to other records.')
            return redirect(f'portal:{self.name}_list')
        return render(request, 'portal/confirm_delete.html', {'c': self, 'obj': obj})

    def urls(self):
        v = staff_required(self.perm['view'])
        n = self.name
        return [path(f'{n}/', v(self.list_view), name=f'{n}_list'),
                path(f'{n}/add/', v(self.form_view), name=f'{n}_add'),
                path(f'{n}/<int:pk>/', v(self.form_view), name=f'{n}_edit'),
                path(f'{n}/<int:pk>/delete/', v(self.delete_view), name=f'{n}_delete')]
