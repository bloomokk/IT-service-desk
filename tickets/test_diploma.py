import json
from datetime import timedelta
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth import get_user_model
from tickets.models import Category, Ticket, StatusHistory, Comment
from django.conf import settings

User = get_user_model()

class DiplomaScenariosTests(TestCase):
    def setUp(self):
        # Начальные данные для тестов
        self.category = Category.objects.create(name="Оборудование", icon="bi-printer")
        
        # Создаем пользователей
        self.employee1_data = {
            'username': 'emp1',
            'password': 'password123',
            'email': 'emp1@izhbs.ru',
            'first_name': 'Сотрудник',
            'last_name': 'Первый',
            'role': 'employee',
            'department': 'Цех №1'
        }
        self.employee1 = User.objects.create_user(**self.employee1_data)
        
        self.employee2 = User.objects.create_user(
            username='emp2', password='password123', role='employee'
        )
        
        self.admin1 = User.objects.create_user(
            username='admin1', password='password123', role='it_admin', is_staff=True
        )

        # Создаем тестовую заявку
        self.ticket1 = Ticket.objects.create(
            title="Тестовая заявка 1",
            description="Описание 1",
            category=self.category,
            priority='medium',
            author=self.employee1
        )

    # ---------------------------------------------------------
    # Сценарий 1. Регистрация и авторизация
    # ---------------------------------------------------------
    def test_scenario_1_registration(self):
        """Проверка регистрации, автоматического входа и редиректа."""
        response = self.client.post(reverse('accounts:register'), {
            'username': 'newuser',
            'password1': 'newpassword123',
            'password2': 'newpassword123',
            'first_name': 'Новый',
            'last_name': 'Пользователь',
            'email': 'new@izhbs.ru',
            'department': 'Цех №2',
            'phone': '12345'
        })
        
        # Ожидаем редирект на дашборд
        self.assertRedirects(response, reverse('dashboard:index'))
        
        # Проверяем, что аккаунт создан
        self.assertTrue(User.objects.filter(username='newuser').exists())
        
        # Проверяем авторизацию
        user = User.objects.get(username='newuser')
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    # ---------------------------------------------------------
    # Сценарий 2. Создание IT-заявки
    # ---------------------------------------------------------
    def test_scenario_2_create_ticket(self):
        """Создание заявки и автоматический расчёт SLA-дедлайна."""
        self.client.login(username='emp1', password='password123')
        
        response = self.client.post(reverse('tickets:create'), {
            'title': 'Не работает принтер в цехе №3',
            'description': 'Ошибка при печати.',
            'category': self.category.pk,
            'priority': 'high',
        })
        
        # Проверяем создание в базе
        ticket = Ticket.objects.filter(title='Не работает принтер в цехе №3').first()
        self.assertIsNotNone(ticket)
        
        # Ожидаем перенаправление на страницу заявки
        self.assertRedirects(response, reverse('tickets:detail', args=[ticket.pk]))
        
        # Проверяем расчет SLA (по умолчанию high = 8 часов, задано в settings или models)
        sla_hours = getattr(settings, 'SLA_HOURS', {}).get('high', 8)
        expected_deadline = ticket.created_at + timedelta(hours=sla_hours)
        self.assertAlmostEqual(ticket.sla_deadline, expected_deadline, delta=timedelta(seconds=5))

    # ---------------------------------------------------------
    # Сценарий 3. Обработка заявки администратором
    # ---------------------------------------------------------
    def test_scenario_3_admin_processing(self):
        """Проверка взятия в работу и изменения статуса администратором."""
        self.client.login(username='admin1', password='password123')
        
        # 1. Взять в работу
        response = self.client.post(reverse('tickets:assign_me', args=[self.ticket1.pk]))
        self.ticket1.refresh_from_db()
        self.assertEqual(self.ticket1.assignee, self.admin1)
        self.assertEqual(self.ticket1.status, 'in_progress')
        
        # Проверка истории статусов
        history_count = StatusHistory.objects.filter(ticket=self.ticket1, new_status='in_progress').count()
        self.assertEqual(history_count, 1)
        
        # 2. Смена статуса на "Решена"
        response = self.client.post(reverse('tickets:update_status', args=[self.ticket1.pk]), {
            'status': 'resolved',
            'priority': 'medium',
            'assignee': self.admin1.pk
        })
        self.ticket1.refresh_from_db()
        self.assertEqual(self.ticket1.status, 'resolved')
        self.assertIsNotNone(self.ticket1.resolved_at)

    # ---------------------------------------------------------
    # Сценарий 4. Разграничение прав доступа
    # ---------------------------------------------------------
    def test_scenario_4_permissions(self):
        """Проверка того, что сотрудник не имеет доступа к чужим заявкам и Kanban."""
        self.client.login(username='emp2', password='password123')
        
        # Попытка открыть заявку первого сотрудника
        response = self.client.get(reverse('tickets:detail', args=[self.ticket1.pk]))
        # Либо 403, либо 404, либо редирект с ошибкой
        self.assertNotEqual(response.status_code, 200)
        
        # Попытка открыть Kanban-доску
        kanban_response = self.client.get(reverse('tickets:kanban'))
        self.assertNotEqual(kanban_response.status_code, 200)

    # ---------------------------------------------------------
    # Сценарий 5. Kanban-доска (перетаскивание карточки)
    # ---------------------------------------------------------
    def test_scenario_5_kanban_move(self):
        """Проверка AJAX POST-запроса для перемещения карточки."""
        self.client.login(username='admin1', password='password123')
        
        url = reverse('tickets:kanban_move', args=[self.ticket1.pk])
        
        response = self.client.post(url, data={'status': 'in_progress'})
        self.assertEqual(response.status_code, 200)
        
        response_data = response.json()
        self.assertTrue(response_data.get('success'))
        
        self.ticket1.refresh_from_db()
        self.assertEqual(self.ticket1.status, 'in_progress')

    # ---------------------------------------------------------
    # Сценарий 6. Фильтрация, поиск и сортировка
    # ---------------------------------------------------------
    def test_scenario_6_filter_search(self):
        """Проверка работы GET-параметров фильтрации списка заявок."""
        # Создаем вторую заявку для тестов
        Ticket.objects.create(
            title="Другая заявка",
            description="Всё сломалось",
            category=self.category,
            priority='critical',
            status='in_progress',
            author=self.employee1
        )
        
        self.client.login(username='emp1', password='password123')
        
        # Поиск по слову "Другая"
        response = self.client.get(reverse('tickets:list') + '?q=Другая')
        tickets_in_context = response.context['page_obj']
        self.assertEqual(len(tickets_in_context), 1)
        self.assertEqual(tickets_in_context[0].title, "Другая заявка")
        
        # Фильтр по статусу "in_progress"
        response2 = self.client.get(reverse('tickets:list') + '?status=in_progress')
        self.assertEqual(len(response2.context['page_obj']), 1)
        self.assertEqual(response2.context['page_obj'][0].status, 'in_progress')

    # ---------------------------------------------------------
    # Сценарий 7. Просроченные заявки
    # ---------------------------------------------------------
    def test_scenario_7_sla_overdue(self):
        """Проверка индикатора просрочки SLA."""
        self.client.login(username='admin1', password='password123')
        
        # Меняем SLA-дедлайн в прошлое
        self.ticket1.sla_deadline = timezone.now() - timedelta(hours=1)
        self.ticket1.save()
        
        # Проверяем свойство модели
        self.assertTrue(self.ticket1.is_overdue)
        
        # Проверяем, что на дашборде администратора учитывается просрочка
        response = self.client.get(reverse('dashboard:index'))
        self.assertIn('stats', response.context)
        self.assertGreaterEqual(response.context['stats']['overdue'], 1)
