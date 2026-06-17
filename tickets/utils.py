from django.core.mail import send_mail
from django.conf import settings


def send_ticket_notification(event, ticket, **kwargs):
    """
    Отправляет email-уведомления при событиях по заявке.
    В режиме разработки письма выводятся в консоль.
    """
    try:
        if event == 'created':
            _notify_created(ticket)
        elif event == 'status_changed':
            _notify_status_changed(ticket, kwargs.get('old_status'))
        elif event == 'comment_added':
            _notify_comment(ticket, kwargs.get('comment'))
    except Exception as e:
        print(f'[Email Error] {e}')


def _notify_created(ticket):
    from accounts.models import CustomUser

    subject = f'[IT Service Desk] Новая заявка #{ticket.pk}: {ticket.title}'
    message = (
        f'Создана новая заявка #{ticket.pk}.\n\n'
        f'Тема: {ticket.title}\n'
        f'Автор: {ticket.author.display_name} ({ticket.author.department})\n'
        f'Приоритет: {ticket.get_priority_display()}\n'
        f'Категория: {ticket.category}\n\n'
        f'Описание:\n{ticket.description}\n\n'
        f'SLA-дедлайн: {ticket.sla_deadline.strftime("%d.%m.%Y %H:%M") if ticket.sla_deadline else "—"}\n'
    )

    # Уведомляем всех IT-Admin
    it_emails = list(
        CustomUser.objects.filter(role='it_admin', is_active=True)
        .exclude(email='')
        .values_list('email', flat=True)
    )
    # + автор получает подтверждение
    author_email = ticket.author.email

    recipients = list(set(it_emails))
    if recipients:
        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=True)

    if author_email:
        author_subject = f'[IT Service Desk] Ваша заявка #{ticket.pk} принята'
        author_msg = (
            f'Уважаемый(ая) {ticket.author.display_name},\n\n'
            f'Ваша заявка #{ticket.pk} «{ticket.title}» успешно создана.\n'
            f'Мы приступим к её обработке в ближайшее время.\n\n'
            f'Ожидаемый срок решения: {ticket.sla_deadline.strftime("%d.%m.%Y %H:%M") if ticket.sla_deadline else "—"}'
        )
        send_mail(author_subject, author_msg, settings.DEFAULT_FROM_EMAIL, [author_email], fail_silently=True)


def _notify_status_changed(ticket, old_status):
    author_email = ticket.author.email
    if not author_email:
        return

    status_labels = dict(ticket.STATUS_CHOICES)
    subject = f'[IT Service Desk] Заявка #{ticket.pk}: статус изменён'
    message = (
        f'Уважаемый(ая) {ticket.author.display_name},\n\n'
        f'Статус вашей заявки #{ticket.pk} «{ticket.title}» изменён:\n'
        f'{status_labels.get(old_status, old_status)} → {ticket.get_status_display()}\n\n'
        f'Исполнитель: {ticket.assignee.display_name if ticket.assignee else "Не назначен"}'
    )
    send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [author_email], fail_silently=True)


def _notify_comment(ticket, comment):
    if not comment:
        return
    if comment.is_internal:
        return  # Внутренние комментарии не уведомляют автора

    recipients = set()
    if ticket.author.email:
        recipients.add(ticket.author.email)
    if ticket.assignee and ticket.assignee.email and ticket.assignee != comment.author:
        recipients.add(ticket.assignee.email)
    # Не уведомляем самого автора комментария
    if comment.author.email in recipients:
        recipients.discard(comment.author.email)

    if not recipients:
        return

    subject = f'[IT Service Desk] Новый комментарий к заявке #{ticket.pk}'
    message = (
        f'К заявке #{ticket.pk} «{ticket.title}» добавлен комментарий:\n\n'
        f'— {comment.author.display_name}:\n'
        f'{comment.body}'
    )
    send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, list(recipients), fail_silently=True)
