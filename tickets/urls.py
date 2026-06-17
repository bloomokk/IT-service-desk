from django.urls import path
from . import views

app_name = 'tickets'

urlpatterns = [
    path('', views.ticket_list, name='list'),
    path('new/', views.ticket_create, name='create'),
    path('<int:pk>/', views.ticket_detail, name='detail'),
    path('<int:pk>/update/', views.ticket_update_status, name='update_status'),
    path('<int:pk>/assign-me/', views.ticket_assign_me, name='assign_me'),
    path('<int:pk>/comment/', views.add_comment, name='add_comment'),
    path('kanban/', views.kanban_view, name='kanban'),
    path('<int:pk>/kanban-move/', views.kanban_move, name='kanban_move'),
]
