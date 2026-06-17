from django.db import models
from django.conf import settings
from django.utils import timezone
import datetime


class Category(models.Model):
    name = models.CharField(max_length=100, verbose_name='Название')
    description = models.TextField(blank=True, verbose_name='Описание')
    icon = models.CharField(
        max_length=50,
        default='bi-question-circle',
        verbose_name='Bootstrap Icon класс',
    )

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['name']

    def __str__(self):
        return self.name


class Ticket(models.Model):
    PRIORITY_CHOICES = [
        ('low', 'Низкий'),
        ('medium', 'Средний'),
        ('high', 'Высокий'),
        ('critical', 'Критический'),
    ]
    STATUS_CHOICES = [
        ('new', 'Новая'),
        ('in_progress', 'В работе'),
        ('waiting', 'Ожидание'),
        ('resolved', 'Решена'),
        ('closed', 'Закрыта'),
    ]

    title = models.CharField(max_length=200, verbose_name='Тема')
    description = models.TextField(verbose_name='Описание проблемы')
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        related_name='tickets',
        verbose_name='Категория',
    )
    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default='medium',
        verbose_name='Приоритет',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='new',
        verbose_name='Статус',
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='authored_tickets',
        verbose_name='Автор',
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tickets',
        verbose_name='Исполнитель',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создана')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлена')
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name='Решена')
    sla_deadline = models.DateTimeField(null=True, blank=True, verbose_name='Срок SLA')

    class Meta:
        verbose_name = 'Заявка'
        verbose_name_plural = 'Заявки'
        ordering = ['-created_at']

    def __str__(self):
        return f'#{self.pk} — {self.title}'

    def save(self, *args, **kwargs):
        if not self.pk and not self.sla_deadline:
            sla_map = settings.SLA_HOURS
            hours = sla_map.get(self.priority, 24)
            self.sla_deadline = timezone.now() + datetime.timedelta(hours=hours)
        if self.status in ('resolved', 'closed') and not self.resolved_at:
            self.resolved_at = timezone.now()
        super().save(*args, **kwargs)

    @property
    def is_overdue(self):
        if self.sla_deadline and self.status not in ('resolved', 'closed'):
            return timezone.now() > self.sla_deadline
        return False

    @property
    def sla_remaining_hours(self):
        if self.sla_deadline and self.status not in ('resolved', 'closed'):
            delta = self.sla_deadline - timezone.now()
            return max(0, delta.total_seconds() / 3600)
        return None

    @property
    def priority_color(self):
        return {
            'low': 'success',
            'medium': 'info',
            'high': 'warning',
            'critical': 'danger',
        }.get(self.priority, 'secondary')

    @property
    def status_color(self):
        return {
            'new': 'primary',
            'in_progress': 'warning',
            'waiting': 'info',
            'resolved': 'success',
            'closed': 'secondary',
        }.get(self.status, 'secondary')


class TicketAttachment(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='attachments',
        verbose_name='Заявка',
    )
    file = models.FileField(upload_to='attachments/', verbose_name='Файл')
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='Загрузил',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name='Загружен')

    class Meta:
        verbose_name = 'Вложение'
        verbose_name_plural = 'Вложения'

    def __str__(self):
        return self.file.name

    @property
    def filename(self):
        import os
        return os.path.basename(self.file.name)


class Comment(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name='Заявка',
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        verbose_name='Автор',
    )
    body = models.TextField(verbose_name='Текст')
    is_internal = models.BooleanField(
        default=False,
        verbose_name='Внутренний комментарий (только для IT)',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата')

    class Meta:
        verbose_name = 'Комментарий'
        verbose_name_plural = 'Комментарии'
        ordering = ['created_at']

    def __str__(self):
        return f'Комментарий {self.author} к #{self.ticket_id}'


class StatusHistory(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='history',
        verbose_name='Заявка',
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='Изменил',
    )
    old_status = models.CharField(max_length=20, verbose_name='Статус (было)')
    new_status = models.CharField(max_length=20, verbose_name='Статус (стало)')
    changed_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата изменения')

    class Meta:
        verbose_name = 'История статусов'
        verbose_name_plural = 'Истории статусов'
        ordering = ['changed_at']

    def __str__(self):
        return f'#{self.ticket_id}: {self.old_status} → {self.new_status}'

    @property
    def get_old_status_display(self):
        return dict(Ticket.STATUS_CHOICES).get(self.old_status, self.old_status)

    @property
    def get_new_status_display(self):
        return dict(Ticket.STATUS_CHOICES).get(self.new_status, self.new_status)
