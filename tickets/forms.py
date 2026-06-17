from django import forms
from .models import Ticket, Comment


class TicketCreateForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ('title', 'category', 'priority', 'description')
        labels = {
            'title': 'Тема заявки',
            'category': 'Категория',
            'priority': 'Приоритет',
            'description': 'Описание проблемы',
        }
        widgets = {
            'title': forms.TextInput(attrs={
                'placeholder': 'Кратко опишите проблему...',
                'class': 'form-control',
            }),
            'description': forms.Textarea(attrs={
                'rows': 5,
                'placeholder': 'Подробно опишите проблему: что произошло, когда, какие сообщения об ошибках...',
                'class': 'form-control',
            }),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
        }


class TicketUpdateForm(forms.ModelForm):
    """Форма для IT-Admin: смена статуса, приоритета, назначение"""
    class Meta:
        model = Ticket
        fields = ('status', 'priority', 'assignee')
        labels = {
            'status': 'Статус',
            'priority': 'Приоритет',
            'assignee': 'Назначить на',
        }
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'assignee': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from accounts.models import CustomUser
        self.fields['assignee'].queryset = CustomUser.objects.filter(role='it_admin')
        self.fields['assignee'].required = False
        self.fields['assignee'].empty_label = '— Не назначен —'


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ('body', 'is_internal')
        labels = {
            'body': '',
            'is_internal': 'Внутренний комментарий (виден только IT-сотрудникам)',
        }
        widgets = {
            'body': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Напишите комментарий...',
                'class': 'form-control',
            }),
        }


class AttachmentForm(forms.Form):
    """Форма для загрузки вложений. multiple обрабатывается на уровне шаблона."""
    pass

