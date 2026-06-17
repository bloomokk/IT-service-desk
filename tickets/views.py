from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .models import Ticket, Comment, TicketAttachment, StatusHistory, Category
from .forms import TicketCreateForm, TicketUpdateForm, CommentForm, AttachmentForm
from .utils import send_ticket_notification


@login_required
def ticket_list(request):
    user = request.user

    if user.is_it_admin:
        qs = Ticket.objects.select_related('author', 'assignee', 'category').all()
    else:
        qs = Ticket.objects.select_related('author', 'assignee', 'category').filter(author=user)

    # Фильтрация
    status_filter = request.GET.get('status', '')
    priority_filter = request.GET.get('priority', '')
    category_filter = request.GET.get('category', '')
    search_query = request.GET.get('q', '')

    if status_filter:
        qs = qs.filter(status=status_filter)
    if priority_filter:
        qs = qs.filter(priority=priority_filter)
    if category_filter:
        qs = qs.filter(category_id=category_filter)
    if search_query:
        query_filter = (
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(author__first_name__icontains=search_query) |
            Q(author__last_name__icontains=search_query)
        )
        if search_query.isdigit():
            query_filter |= Q(id=search_query)
        qs = qs.filter(query_filter)

    # Сортировка
    sort = request.GET.get('sort', '-created_at')
    allowed_sorts = ['created_at', '-created_at', 'priority', '-priority', 'status', '-status']
    if sort in allowed_sorts:
        qs = qs.order_by(sort)

    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    categories = Category.objects.all()

    context = {
        'page_obj': page_obj,
        'categories': categories,
        'status_choices': Ticket.STATUS_CHOICES,
        'priority_choices': Ticket.PRIORITY_CHOICES,
        'current_status': status_filter,
        'current_priority': priority_filter,
        'current_category': category_filter,
        'current_sort': sort,
        'search_query': search_query,
    }
    return render(request, 'tickets/list.html', context)


@login_required
def ticket_create(request):
    if request.method == 'POST':
        form = TicketCreateForm(request.POST)
        attachment_form = AttachmentForm(request.POST, request.FILES)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.author = request.user
            ticket.save()

            # Сохраняем вложения
            files = request.FILES.getlist('files')
            for f in files:
                TicketAttachment.objects.create(
                    ticket=ticket,
                    file=f,
                    uploaded_by=request.user,
                )

            send_ticket_notification('created', ticket)
            messages.success(request, f'Заявка #{ticket.pk} успешно создана.')
            return redirect('tickets:detail', pk=ticket.pk)
        else:
            messages.error(request, 'Исправьте ошибки в форме.')
    else:
        form = TicketCreateForm()
        attachment_form = AttachmentForm()

    return render(request, 'tickets/create.html', {
        'form': form,
        'attachment_form': attachment_form,
    })


@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    user = request.user

    # Проверка доступа: сотрудник видит только свои заявки
    if not user.is_it_admin and ticket.author != user:
        messages.error(request, 'У вас нет доступа к этой заявке.')
        return redirect('tickets:list')

    comment_form = CommentForm()
    update_form = TicketUpdateForm(instance=ticket) if user.is_it_admin else None
    attachment_form = AttachmentForm()

    # История
    history = ticket.history.select_related('changed_by').all()

    # Комментарии (внутренние — только для IT)
    comments = ticket.comments.select_related('author').all()
    if not user.is_it_admin:
        comments = comments.filter(is_internal=False)

    context = {
        'ticket': ticket,
        'comments': comments,
        'history': history,
        'comment_form': comment_form,
        'update_form': update_form,
        'attachment_form': attachment_form,
    }
    return render(request, 'tickets/detail.html', context)


@login_required
@require_POST
def ticket_update_status(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    user = request.user

    if not user.is_it_admin:
        messages.error(request, 'Нет прав для изменения статуса.')
        return redirect('tickets:detail', pk=pk)

    old_status = ticket.status
    form = TicketUpdateForm(request.POST, instance=ticket)
    if form.is_valid():
        updated = form.save()
        new_status = updated.status

        # Записываем историю
        if old_status != new_status:
            StatusHistory.objects.create(
                ticket=ticket,
                changed_by=user,
                old_status=old_status,
                new_status=new_status,
            )
            send_ticket_notification('status_changed', ticket, old_status=old_status)

        messages.success(request, 'Заявка обновлена.')
    else:
        messages.error(request, 'Ошибка при обновлении заявки.')

    return redirect('tickets:detail', pk=pk)


@login_required
@require_POST
def ticket_assign_me(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    user = request.user

    if not user.is_it_admin:
        messages.error(request, 'Нет прав.')
        return redirect('tickets:detail', pk=pk)

    old_status = ticket.status
    ticket.assignee = user
    if ticket.status == 'new':
        ticket.status = 'in_progress'
        StatusHistory.objects.create(
            ticket=ticket,
            changed_by=user,
            old_status=old_status,
            new_status='in_progress',
        )
        send_ticket_notification('status_changed', ticket, old_status=old_status)
    ticket.save()
    messages.success(request, f'Заявка #{pk} назначена на вас.')
    return redirect('tickets:detail', pk=pk)


@login_required
@require_POST
def add_comment(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    user = request.user

    if not user.is_it_admin and ticket.author != user:
        messages.error(request, 'Нет доступа.')
        return redirect('tickets:list')

    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.ticket = ticket
        comment.author = user
        # Сотрудник не может ставить внутренний комментарий
        if not user.is_it_admin:
            comment.is_internal = False
        comment.save()

        # Сохраняем вложения к комментарию
        files = request.FILES.getlist('files')
        for f in files:
            TicketAttachment.objects.create(
                ticket=ticket,
                file=f,
                uploaded_by=user,
            )

        send_ticket_notification('comment_added', ticket, comment=comment)
        messages.success(request, 'Комментарий добавлен.')
    else:
        messages.error(request, 'Ошибка при добавлении комментария.')

    return redirect('tickets:detail', pk=pk)


@login_required
def kanban_view(request):
    if not request.user.is_it_admin:
        messages.error(request, 'Доступ только для IT-администраторов.')
        return redirect('dashboard:index')

    tickets_by_status = {}
    for status_key, status_label in Ticket.STATUS_CHOICES:
        tickets_by_status[status_key] = {
            'label': status_label,
            'tickets': Ticket.objects.filter(status=status_key)
                          .select_related('author', 'assignee', 'category'),
        }

    return render(request, 'tickets/kanban.html', {
        'tickets_by_status': tickets_by_status,
        'status_choices': Ticket.STATUS_CHOICES,
    })


@login_required
@require_POST
def kanban_move(request, pk):
    """AJAX: переместить заявку в другой столбец"""
    if not request.user.is_it_admin:
        return JsonResponse({'error': 'Forbidden'}, status=403)

    ticket = get_object_or_404(Ticket, pk=pk)
    new_status = request.POST.get('status')
    valid_statuses = [s[0] for s in Ticket.STATUS_CHOICES]

    if new_status not in valid_statuses:
        return JsonResponse({'error': 'Invalid status'}, status=400)

    old_status = ticket.status
    if old_status != new_status:
        ticket.status = new_status
        ticket.save()
        StatusHistory.objects.create(
            ticket=ticket,
            changed_by=request.user,
            old_status=old_status,
            new_status=new_status,
        )
        send_ticket_notification('status_changed', ticket, old_status=old_status)

    return JsonResponse({'success': True, 'new_status': new_status})
