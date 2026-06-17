from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.utils import timezone
import datetime

from tickets.models import Ticket, Category


@login_required
def dashboard_index(request):
    user = request.user

    if user.is_it_admin:
        return _admin_dashboard(request)
    return _employee_dashboard(request)


def _employee_dashboard(request):
    user = request.user
    my_tickets = Ticket.objects.filter(author=user).select_related('category', 'assignee')

    stats = {
        'total': my_tickets.count(),
        'new': my_tickets.filter(status='new').count(),
        'in_progress': my_tickets.filter(status='in_progress').count(),
        'resolved': my_tickets.filter(status='resolved').count(),
        'overdue': sum(1 for t in my_tickets if t.is_overdue),
    }

    recent_tickets = my_tickets.order_by('-created_at')[:5]

    return render(request, 'dashboard/employee.html', {
        'stats': stats,
        'recent_tickets': recent_tickets,
    })


def _admin_dashboard(request):
    all_tickets = Ticket.objects.select_related('author', 'assignee', 'category')
    now = timezone.now()
    week_ago = now - datetime.timedelta(days=7)

    stats = {
        'total': all_tickets.count(),
        'new': all_tickets.filter(status='new').count(),
        'in_progress': all_tickets.filter(status='in_progress').count(),
        'waiting': all_tickets.filter(status='waiting').count(),
        'resolved_today': all_tickets.filter(
            resolved_at__date=now.date(), status__in=['resolved', 'closed']
        ).count(),
        'overdue': sum(1 for t in all_tickets if t.is_overdue),
        'this_week': all_tickets.filter(created_at__gte=week_ago).count(),
        'my_assigned': all_tickets.filter(assignee=request.user).count(),
    }

    # Срочные (critical + new/in_progress)
    urgent_tickets = all_tickets.filter(
        priority='critical',
        status__in=['new', 'in_progress']
    ).order_by('-created_at')[:5]

    # Непросмотренные (new, не назначены)
    unassigned_tickets = all_tickets.filter(
        status='new', assignee__isnull=True
    ).order_by('-created_at')[:5]

    # Мои заявки
    my_tickets = all_tickets.filter(assignee=request.user).exclude(
        status__in=['resolved', 'closed']
    ).order_by('-created_at')[:5]

    # По категориям
    by_category = Category.objects.annotate(
        count=Count('tickets')
    ).filter(count__gt=0).order_by('-count')

    return render(request, 'dashboard/admin.html', {
        'stats': stats,
        'urgent_tickets': urgent_tickets,
        'unassigned_tickets': unassigned_tickets,
        'my_tickets': my_tickets,
        'by_category': by_category,
    })
