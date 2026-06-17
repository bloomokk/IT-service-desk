from django.contrib import admin
from .models import Category, Ticket, Comment, TicketAttachment, StatusHistory


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'icon', 'description')
    search_fields = ('name',)


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0
    readonly_fields = ('created_at',)


class AttachmentInline(admin.TabularInline):
    model = TicketAttachment
    extra = 0
    readonly_fields = ('uploaded_at',)


class StatusHistoryInline(admin.TabularInline):
    model = StatusHistory
    extra = 0
    readonly_fields = ('changed_at', 'changed_by', 'old_status', 'new_status')
    can_delete = False


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ('pk', 'title', 'status', 'priority', 'category', 'author', 'assignee', 'created_at', 'sla_deadline')
    list_filter = ('status', 'priority', 'category')
    search_fields = ('title', 'description', 'author__username')
    readonly_fields = ('created_at', 'updated_at', 'resolved_at', 'sla_deadline')
    inlines = [CommentInline, AttachmentInline, StatusHistoryInline]
    date_hierarchy = 'created_at'


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('ticket', 'author', 'is_internal', 'created_at')
    list_filter = ('is_internal',)


@admin.register(StatusHistory)
class StatusHistoryAdmin(admin.ModelAdmin):
    list_display = ('ticket', 'changed_by', 'old_status', 'new_status', 'changed_at')
    readonly_fields = ('changed_at',)
