"""
LeaveFlow Test Suite
====================
This file contains all test cases for the LeaveFlow application.
Run tests with: python manage.py test accounts
"""

from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from .models import LeaveType, LeaveRequest, LeaveBalance, ChatMessage
from datetime import date, timedelta

User = get_user_model()


class UserModelTests(TestCase):
    """Test cases for User model"""
    
    def setUp(self):
        """Set up test data"""
        self.admin = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            full_name='Test Admin',
            role='admin'
        )
        self.manager = User.objects.create_user(
            email='manager@test.com',
            password='testpass123',
            full_name='Test Manager',
            role='manager'
        )
        self.employee = User.objects.create_user(
            email='employee@test.com',
            password='testpass123',
            full_name='Test Employee',
            role='employee',
            manager=self.manager
        )
    
    def test_user_creation(self):
        """Test user is created correctly"""
        self.assertEqual(self.employee.email, 'employee@test.com')
        self.assertEqual(self.employee.role, 'employee')
        self.assertTrue(self.employee.check_password('testpass123'))
    
    def test_user_str_representation(self):
        """Test user string representation"""
        self.assertEqual(str(self.employee), 'employee@test.com')
    
    def test_superuser_creation(self):
        """Test superuser creation"""
        superuser = User.objects.create_superuser(
            email='super@test.com',
            password='superpass123'
        )
        self.assertTrue(superuser.is_staff)
        self.assertTrue(superuser.is_superuser)
        self.assertEqual(superuser.role, 'admin')
    
    def test_manager_assignment(self):
        """Test manager is assigned to employee"""
        self.assertEqual(self.employee.manager, self.manager)
    
    def test_user_roles(self):
        """Test different user roles"""
        self.assertEqual(self.admin.role, 'admin')
        self.assertEqual(self.manager.role, 'manager')
        self.assertEqual(self.employee.role, 'employee')


class LeaveTypeModelTests(TestCase):
    """Test cases for LeaveType model"""
    
    def setUp(self):
        self.leave_type = LeaveType.objects.create(
            name='Casual Leave',
            description='Short-term personal leave',
            default_days=12
        )
    
    def test_leave_type_creation(self):
        """Test leave type is created correctly"""
        self.assertEqual(self.leave_type.name, 'Casual Leave')
        self.assertEqual(self.leave_type.default_days, 12)
    
    def test_leave_type_str(self):
        """Test leave type string representation"""
        self.assertEqual(str(self.leave_type), 'Casual Leave')


class LeaveRequestModelTests(TestCase):
    """Test cases for LeaveRequest model"""
    
    def setUp(self):
        self.manager = User.objects.create_user(
            email='manager@test.com',
            password='testpass123',
            role='manager'
        )
        self.employee = User.objects.create_user(
            email='employee@test.com',
            password='testpass123',
            role='employee',
            manager=self.manager
        )
        self.leave_type = LeaveType.objects.create(
            name='Sick Leave',
            default_days=10
        )
        self.leave_request = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.leave_type,
            start_date=date.today(),
            end_date=date.today() + timedelta(days=2),
            total_days=3,
            reason='Not feeling well',
            status='pending'
        )
    
    def test_leave_request_creation(self):
        """Test leave request is created correctly"""
        self.assertEqual(self.leave_request.employee, self.employee)
        self.assertEqual(self.leave_request.status, 'pending')
        self.assertEqual(self.leave_request.total_days, 3)
    
    def test_leave_request_approval(self):
        """Test leave request approval"""
        self.leave_request.status = 'approved'
        self.leave_request.approved_by = self.manager
        self.leave_request.save()
        self.assertEqual(self.leave_request.status, 'approved')
        self.assertEqual(self.leave_request.approved_by, self.manager)
    
    def test_leave_request_rejection(self):
        """Test leave request rejection"""
        self.leave_request.status = 'rejected'
        self.leave_request.save()
        self.assertEqual(self.leave_request.status, 'rejected')


class LeaveBalanceModelTests(TestCase):
    """Test cases for LeaveBalance model"""
    
    def setUp(self):
        self.employee = User.objects.create_user(
            email='employee@test.com',
            password='testpass123',
            role='employee'
        )
        self.leave_type = LeaveType.objects.create(
            name='Casual Leave',
            default_days=12
        )
        self.balance = LeaveBalance.objects.create(
            employee=self.employee,
            leave_type=self.leave_type,
            year=2025,
            total_days=12,
            used_days=3
        )
    
    def test_remaining_days_calculation(self):
        """Test remaining days property"""
        self.assertEqual(self.balance.remaining_days, 9)
    
    def test_balance_update(self):
        """Test balance update after leave approval"""
        self.balance.used_days = 5
        self.balance.save()
        self.assertEqual(self.balance.remaining_days, 7)


class ChatMessageModelTests(TestCase):
    """Test cases for ChatMessage model"""
    
    def setUp(self):
        self.manager = User.objects.create_user(
            email='manager@test.com',
            password='testpass123',
            role='manager'
        )
        self.employee = User.objects.create_user(
            email='employee@test.com',
            password='testpass123',
            role='employee'
        )
        self.message = ChatMessage.objects.create(
            sender=self.employee,
            receiver=self.manager,
            message='Hello, I need to discuss my leave request.'
        )
    
    def test_message_creation(self):
        """Test chat message is created correctly"""
        self.assertEqual(self.message.sender, self.employee)
        self.assertEqual(self.message.receiver, self.manager)
        self.assertFalse(self.message.is_read)
    
    def test_message_read_status(self):
        """Test message read status update"""
        self.message.is_read = True
        self.message.save()
        self.assertTrue(self.message.is_read)


class AuthenticationViewTests(TestCase):
    """Test cases for authentication views"""
    
    def setUp(self):
        self.client = Client()
        self.employee = User.objects.create_user(
            email='employee@test.com',
            password='testpass123',
            full_name='Test Employee',
            role='employee'
        )
    
    def test_login_page_loads(self):
        """Test login page loads correctly"""
        response = self.client.get('/accounts/login/')
        self.assertEqual(response.status_code, 200)
    
    def test_signup_page_loads(self):
        """Test signup page loads correctly"""
        response = self.client.get('/accounts/signup/')
        self.assertEqual(response.status_code, 200)
    
    def test_employee_login_redirect(self):
        """Test employee login redirects to employee dashboard"""
        self.client.login(username='employee@test.com', password='testpass123')
        response = self.client.get('/')
        self.assertEqual(response.status_code, 302)


class AuthenticationFlowTests(TestCase):
    def test_signup_login_logout_and_remember_me(self):
        response = self.client.post('/accounts/signup/', {
            'email': 'new@example.com', 'full_name': 'New Employee',
            'role': 'employee', 'password1': 'Strong-password-832!',
            'password2': 'Strong-password-832!',
        })
        self.assertEqual(response.status_code, 302, response.content.decode()[:500])
        user = User.objects.get(email='new@example.com')
        self.assertEqual(user.full_name, 'New Employee')
        self.assertEqual(user.role, 'employee')
        self.assertFalse(user.is_staff)
        self.client.get('/accounts/logout/')
        response = self.client.post('/accounts/login/', {
            'login': 'new@example.com', 'password': 'Strong-password-832!',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.client.session.get('_auth_user_id'))

    def test_public_signup_cannot_create_admin(self):
        response = self.client.post('/accounts/signup/', {
            'email': 'attacker@example.com', 'full_name': 'Attacker',
            'role': 'admin', 'password1': 'Strong-password-832!',
            'password2': 'Strong-password-832!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email='attacker@example.com').exists())

    def test_admin_command_requires_explicit_credentials(self):
        from django.core.management import call_command
        from unittest.mock import patch
        with patch.dict('os.environ', {}, clear=True):
            call_command('create_admin')
        self.assertFalse(User.objects.filter(role='admin').exists())

    def test_profile_page_loads(self):
        user = User.objects.create_user(email='profile@example.com', password='Strong-password-832!')
        self.client.force_login(user)
        self.assertEqual(self.client.get('/profile/').status_code, 200)

    def test_duplicate_profile_email_shows_form_error_without_crashing(self):
        user = User.objects.create_user(email='profile@example.com', password='Strong-password-832!')
        User.objects.create_user(email='taken@example.com', password='Strong-password-832!')
        self.client.force_login(user)
        response = self.client.post('/profile/', {'email': 'taken@example.com', 'full_name': 'Example', 'phone': '1234567890'})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'already exists', status_code=400)
        user.refresh_from_db()
        self.assertEqual(user.email, 'profile@example.com')

    def test_weak_profile_password_is_rejected(self):
        user = User.objects.create_user(email='profile@example.com', password='Strong-password-832!')
        self.client.force_login(user)
        self.client.post('/profile/', {'current_password': 'Strong-password-832!', 'new_password': '12345678', 'confirm_password': '12345678'})
        user.refresh_from_db()
        self.assertTrue(user.check_password('Strong-password-832!'))


class DashboardViewTests(TestCase):
    """Test cases for dashboard views"""
    
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            role='admin',
            is_staff=True
        )
        self.manager = User.objects.create_user(
            email='manager@test.com',
            password='testpass123',
            role='manager'
        )
        self.employee = User.objects.create_user(
            email='employee@test.com',
            password='testpass123',
            role='employee',
            manager=self.manager
        )
    
    def test_admin_dashboard_access(self):
        """Test admin can access admin dashboard"""
        self.client.login(username='admin@test.com', password='testpass123')
        response = self.client.get('/dashboard/admin/')
        self.assertEqual(response.status_code, 200)
    
    def test_manager_dashboard_access(self):
        """Test manager can access manager dashboard"""
        self.client.login(username='manager@test.com', password='testpass123')
        response = self.client.get('/dashboard/manager/')
        self.assertEqual(response.status_code, 200)
    
    def test_employee_dashboard_access(self):
        """Test employee can access employee dashboard"""
        self.client.login(username='employee@test.com', password='testpass123')
        response = self.client.get('/dashboard/employee/')
        self.assertEqual(response.status_code, 200)
    
    def test_unauthorized_dashboard_access(self):
        """Test unauthorized access is denied"""
        self.client.login(username='employee@test.com', password='testpass123')
        response = self.client.get('/dashboard/admin/')
        self.assertEqual(response.status_code, 302)  # Redirect

    def test_dashboard_totals_include_requests_beyond_recent_list(self):
        leave_type = LeaveType.objects.create(name='Annual', default_days=20)
        for index in range(12):
            LeaveRequest.objects.create(
                employee=self.employee, leave_type=leave_type,
                start_date=date.today() + timedelta(days=index),
                end_date=date.today() + timedelta(days=index),
                total_days=1, reason='Time off',
                status='approved' if index < 3 else 'pending',
            )

        self.client.force_login(self.admin)
        admin = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(admin.context['total_leaves'], 12)
        self.assertEqual(admin.context['approved_leaves'], 3)
        self.assertEqual(len(admin.context['recent_leaves']), 10)
        self.assertNotContains(admin, 'All systems operational')

        self.client.force_login(self.manager)
        manager = self.client.get(reverse('manager_dashboard'))
        self.assertEqual(manager.context['team_requests_count'], 12)
        self.assertEqual(len(manager.context['team_leaves']), 10)


class LeaveRequestViewTests(TestCase):
    """Test cases for leave request views"""
    
    def setUp(self):
        self.client = Client()
        self.manager = User.objects.create_user(
            email='manager@test.com',
            password='testpass123',
            role='manager'
        )
        self.employee = User.objects.create_user(
            email='employee@test.com',
            password='testpass123',
            role='employee',
            manager=self.manager
        )
        self.leave_type = LeaveType.objects.create(
            name='Casual Leave',
            default_days=12
        )
    
    def test_request_leave_page_loads(self):
        """Test request leave page loads for employee"""
        self.client.login(username='employee@test.com', password='testpass123')
        response = self.client.get('/leaves/request/')
        self.assertEqual(response.status_code, 200)
    
    def test_my_leaves_page_loads(self):
        """Test my leaves page loads"""
        self.client.login(username='employee@test.com', password='testpass123')
        response = self.client.get('/leaves/my-leaves/')
        self.assertEqual(response.status_code, 200)

    def test_leave_duration_is_calculated_on_server(self):
        self.client.force_login(self.employee)
        response = self.client.post('/leaves/request/', {
            'manager': self.manager.pk, 'leave_type': self.leave_type.pk,
            'start_date': '2026-10-01', 'end_date': '2026-10-03',
            'total_days': 999, 'reason': 'Travel',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(LeaveRequest.objects.get(employee=self.employee).total_days, 3)

    def test_overlapping_leave_is_not_submitted_twice(self):
        LeaveRequest.objects.create(employee=self.employee, leave_type=self.leave_type,
                                    start_date=date(2026, 10, 1), end_date=date(2026, 10, 3),
                                    total_days=3, reason='Travel')
        self.client.force_login(self.employee)
        response = self.client.post('/leaves/request/', {
            'manager': self.manager.pk, 'leave_type': self.leave_type.pk,
            'start_date': '2026-10-02', 'end_date': '2026-10-04', 'reason': 'Another trip',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already have a leave request')
        self.assertEqual(LeaveRequest.objects.count(), 1)

    def test_cross_year_leave_requires_separate_requests(self):
        self.client.force_login(self.employee)
        response = self.client.post('/leaves/request/', {
            'manager': self.manager.pk, 'leave_type': self.leave_type.pk,
            'start_date': '2026-12-31', 'end_date': '2027-01-02', 'reason': 'Holiday',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'separate request for each calendar year')
        self.assertFalse(LeaveRequest.objects.exists())

    def test_repeated_approval_does_not_double_count_balance(self):
        leave = LeaveRequest.objects.create(
            employee=self.employee, leave_type=self.leave_type,
            start_date=date(2026, 10, 1), end_date=date(2026, 10, 3),
            total_days=3, reason='Travel',
        )
        balance = LeaveBalance.objects.create(
            employee=self.employee, leave_type=self.leave_type,
            year=2026, total_days=12,
        )
        self.client.force_login(self.manager)
        url = reverse('approve_leave', args=[leave.pk])
        self.assertEqual(self.client.post(url, {'action': 'approve'}).status_code, 302)
        self.assertEqual(self.client.post(url, {'action': 'approve'}).status_code, 302)
        balance.refresh_from_db()
        self.assertEqual(balance.used_days, 3)
        self.assertEqual(self.client.get(url).status_code, 405)


class ChatViewTests(TestCase):
    """Test cases for chat views"""
    
    def setUp(self):
        self.client = Client()
        self.manager = User.objects.create_user(
            email='manager@test.com',
            password='testpass123',
            role='manager'
        )
        self.employee = User.objects.create_user(
            email='employee@test.com',
            password='testpass123',
            role='employee',
            manager=self.manager
        )
    
    def test_chat_page_loads(self):
        """Test chat page loads"""
        self.client.login(username='employee@test.com', password='testpass123')
        response = self.client.get('/chat/')
        self.assertEqual(response.status_code, 200)
    
    def test_get_chat_users(self):
        """Test get chat users API"""
        self.client.login(username='employee@test.com', password='testpass123')
        response = self.client.get('/chat/users/')
        self.assertEqual(response.status_code, 200)

    def test_chat_is_limited_to_assigned_team(self):
        outsider = User.objects.create_user(email='outsider@test.com', password='testpass123', role='manager')
        self.client.force_login(self.employee)
        self.assertEqual([user['id'] for user in self.client.get('/chat/users/').json()['users']], [self.manager.pk])
        self.assertEqual(self.client.get(reverse('get_messages', args=[outsider.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('check_new_messages', args=[outsider.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('send_message'), {'receiver_id': outsider.pk, 'message': 'hello'}).status_code, 404)
        self.assertEqual(ChatMessage.objects.count(), 0)

    def test_chat_with_assigned_manager_works(self):
        self.client.force_login(self.employee)
        response = self.client.post(reverse('send_message'), {'receiver_id': self.manager.pk, 'message': 'hello'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(reverse('get_messages', args=[self.manager.pk])).json()['messages'][0]['message'], 'hello')

    def test_chat_history_is_paged_newest_first(self):
        ChatMessage.objects.bulk_create([
            ChatMessage(sender=self.employee, receiver=self.manager, message=f'Message {index}')
            for index in range(105)
        ])
        self.client.force_login(self.employee)
        url = reverse('get_messages', args=[self.manager.pk])
        newest = self.client.get(url).json()
        self.assertEqual(len(newest['messages']), 100)
        self.assertTrue(newest['has_more'])
        self.assertEqual(newest['messages'][-1]['message'], 'Message 104')
        older = self.client.get(url, {'before': newest['messages'][0]['id']}).json()
        self.assertEqual(len(older['messages']), 5)
        self.assertFalse(older['has_more'])
        self.assertEqual(older['messages'][0]['message'], 'Message 0')
        self.assertEqual(self.client.get(url, {'before': 'bad'}).status_code, 400)

    def test_invalid_chat_payload_returns_bad_request(self):
        self.client.force_login(self.employee)
        self.assertEqual(self.client.post(reverse('send_message'), data='{', content_type='application/json').status_code, 400)

    def test_chat_rejects_wrong_json_shapes_and_message_types(self):
        self.client.force_login(self.employee)
        for payload in ('[]', 'null', '{"receiver_id": 1, "message": 42}',
                        '{"receiver_id": 1, "message": null}'):
            with self.subTest(payload=payload):
                response = self.client.post(reverse('send_message'), data=payload, content_type='application/json')
                self.assertEqual(response.status_code, 400)
        self.assertEqual(ChatMessage.objects.count(), 0)

    def test_chat_poll_rejects_invalid_cursor(self):
        self.client.force_login(self.employee)
        url = reverse('check_new_messages', args=[self.manager.pk])
        for cursor in ('abc', '-1', '1.5'):
            with self.subTest(cursor=cursor):
                self.assertEqual(self.client.get(url, {'last_id': cursor}).status_code, 400)


class DatabaseIntegrityTests(TestCase):
    """Test cases for database integrity"""
    
    def test_cascade_delete_user_leaves(self):
        """Test leave requests are deleted when user is deleted"""
        manager = User.objects.create_user(
            email='manager@test.com',
            password='testpass123',
            role='manager'
        )
        employee = User.objects.create_user(
            email='employee@test.com',
            password='testpass123',
            role='employee'
        )
        leave_type = LeaveType.objects.create(name='Test Leave', default_days=5)
        LeaveRequest.objects.create(
            employee=employee,
            leave_type=leave_type,
            start_date=date.today(),
            end_date=date.today(),
            total_days=1,
            reason='Test'
        )
        
        employee_id = employee.id
        employee.delete()
        
        # Verify leave requests are deleted
        self.assertEqual(LeaveRequest.objects.filter(employee_id=employee_id).count(), 0)
    
    def test_unique_email_constraint(self):
        """Test unique email constraint"""
        User.objects.create_user(
            email='unique@test.com',
            password='testpass123'
        )
        with self.assertRaises(Exception):
            User.objects.create_user(
                email='unique@test.com',
                password='testpass456'
            )
    
    def test_leave_balance_unique_constraint(self):
        """Test unique constraint on leave balance"""
        employee = User.objects.create_user(
            email='employee@test.com',
            password='testpass123',
            role='employee'
        )
        leave_type = LeaveType.objects.create(name='Test Leave', default_days=5)
        
        LeaveBalance.objects.create(
            employee=employee,
            leave_type=leave_type,
            year=2025,
            total_days=10,
            used_days=0
        )
        
        with self.assertRaises(Exception):
            LeaveBalance.objects.create(
                employee=employee,
                leave_type=leave_type,
                year=2025,
                total_days=10,
                used_days=0
            )
