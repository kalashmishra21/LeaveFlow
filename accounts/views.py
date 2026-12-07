from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout
from django.contrib import messages
from django.utils import timezone
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from django.db import transaction
from django.db.models import Count, Q
from django.db.models import F
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
import json
from .forms import LeaveRequestForm, ProfileUpdateForm
from .models import User, LeaveRequest, LeaveBalance, LeaveType, ChatMessage


def health(request):
    return HttpResponse('ok', content_type='text/plain')


def home(request):
    if request.user.is_authenticated:
        if request.user.role == 'admin':
            return redirect('admin_dashboard')
        elif request.user.role == 'manager':
            return redirect('manager_dashboard')
        else:
            return redirect('employee_dashboard')
    return redirect('account_login')





@login_required
def admin_dashboard(request):
    if request.user.role != 'admin':
        messages.error(request, 'Access denied. Admin only.')
        return redirect('account_login')

    user_counts = User.objects.aggregate(
        total=Count('id'),
        employees=Count('id', filter=Q(role='employee')),
        managers=Count('id', filter=Q(role='manager')),
    )
    leave_counts = LeaveRequest.objects.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='pending')),
        approved=Count('id', filter=Q(status='approved')),
    )
    
    recent_leaves = LeaveRequest.objects.select_related('employee', 'leave_type')[:10]
    recent_users = User.objects.all()[:5]
    
    context = {
        'total_users': user_counts['total'],
        'total_employees': user_counts['employees'],
        'total_managers': user_counts['managers'],
        'pending_leaves': leave_counts['pending'],
        'approved_leaves': leave_counts['approved'],
        'total_leaves': leave_counts['total'],
        'recent_leaves': recent_leaves,
        'recent_users': recent_users,
    }
    return render(request, 'dashboards/admin_dashboard.html', context)


@login_required
def manager_dashboard(request):
    if request.user.role != 'manager':
        messages.error(request, 'Access denied. Manager only.')
        return redirect('account_login')
    
    team_members = User.objects.filter(manager=request.user)
    pending_leaves = LeaveRequest.objects.filter(
        employee__manager=request.user,
        status='pending'
    ).select_related('employee', 'leave_type')
    
    team_leaves = LeaveRequest.objects.filter(
        employee__manager=request.user
    ).select_related('employee', 'leave_type')
    
    context = {
        'team_members': team_members,
        'pending_leaves': pending_leaves,
        'team_leaves': team_leaves[:10],
        'team_requests_count': team_leaves.count(),
        'pending_count': pending_leaves.count(),
        'team_count': team_members.count(),
    }
    return render(request, 'dashboards/manager_dashboard.html', context)


@login_required
def employee_dashboard(request):
    if request.user.role != 'employee':
        messages.error(request, 'Access denied. Employee only.')
        return redirect('home')
    
    my_leaves = LeaveRequest.objects.filter(employee=request.user).select_related('leave_type')
    leave_balances = LeaveBalance.objects.filter(
        employee=request.user,
        year=timezone.now().year
    ).select_related('leave_type')
    
    for balance in leave_balances:
        if balance.total_days > 0:
            balance.percentage = int((balance.remaining_days / balance.total_days) * 100)
        else:
            balance.percentage = 0
    
    counts = my_leaves.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='pending')),
        approved=Count('id', filter=Q(status='approved')),
    )
    
    context = {
        'my_leaves': my_leaves[:10],
        'leave_balances': leave_balances,
        'pending_count': counts['pending'],
        'approved_count': counts['approved'],
        'total_requests': counts['total'],
    }
    return render(request, 'dashboards/employee_dashboard.html', context)


@login_required
def request_leave(request):
    if request.user.role != 'employee':
        return redirect('home')
    if request.method == 'POST':
        form = LeaveRequestForm(request.POST)
        if form.is_valid():
            start = form.cleaned_data['start_date']
            end = form.cleaned_data['end_date']
            if LeaveRequest.objects.filter(
                employee=request.user, status__in=['pending', 'approved'],
                start_date__lte=end, end_date__gte=start,
            ).exists():
                form.add_error('start_date', 'You already have a leave request covering these dates.')
            else:
                leave_request = form.save(commit=False)
                leave_request.employee = request.user
                manager = form.cleaned_data['manager']
                if request.user.manager_id != manager.pk:
                    request.user.manager = manager
                    request.user.save(update_fields=['manager'])
                leave_request.save()
                messages.success(request, 'Leave request submitted successfully!')
                return redirect('employee_dashboard')
    else:
        form = LeaveRequestForm()
    
    return render(request, 'leaves/request_leave.html', {'form': form})


@login_required
def my_leaves(request):
    leaves = LeaveRequest.objects.filter(employee=request.user).select_related('leave_type')
    return render(request, 'leaves/my_leaves.html', {'leaves': leaves})


@login_required
def all_leaves(request):
    if request.user.role not in ['admin', 'manager']:
        messages.error(request, 'Access denied.')
        return redirect('account_login')
    
    status_filter = request.GET.get('status', '')
    
    if request.user.role == 'admin':
        leaves = LeaveRequest.objects.all()
    else:
        leaves = LeaveRequest.objects.filter(employee__manager=request.user)
    
    if status_filter:
        leaves = leaves.filter(status=status_filter)
    
    leaves = leaves.select_related('employee', 'leave_type').order_by('-created_at')
    
    context = {
        'leaves': leaves,
        'status_filter': status_filter,
    }
    return render(request, 'leaves/all_leaves.html', context)


@login_required
@require_POST
def approve_leave(request, leave_id):
    # Only managers can approve/reject leaves, not admin
    if request.user.role != 'manager':
        messages.error(request, 'Only managers can approve or reject leave requests.')
        if request.user.role == 'admin':
            return redirect('admin_dashboard')
        return redirect('account_login')
    
    leave_request = get_object_or_404(LeaveRequest.objects.select_related('employee'), id=leave_id)
    
    # Verify the leave request is from manager's team
    if leave_request.employee.manager != request.user:
        messages.error(request, 'You can only approve leaves from your team members.')
        return redirect('manager_dashboard')
    
    with transaction.atomic():
        leave_request = LeaveRequest.objects.select_for_update().get(pk=leave_id)
        if leave_request.status != 'pending':
            messages.error(request, 'This leave request has already been reviewed.')
            return redirect('manager_dashboard')
        action = request.POST.get('action')
        if action not in ('approve', 'reject'):
            messages.error(request, 'Choose approve or reject.')
            return redirect('manager_dashboard')
        
        if action == 'approve':
            balance, _ = LeaveBalance.objects.get_or_create(
                employee=leave_request.employee,
                leave_type=leave_request.leave_type,
                year=leave_request.start_date.year,
                defaults={'total_days': leave_request.leave_type.default_days},
            )
            if balance.remaining_days < leave_request.total_days:
                messages.error(request, 'There is not enough leave balance for this request.')
                return redirect('manager_dashboard')
            leave_request.status = 'approved'
            leave_request.approved_by = request.user
            leave_request.save()
            messages.success(request, f'Leave request approved for {leave_request.employee.full_name}')
            
            LeaveBalance.objects.filter(pk=balance.pk).update(used_days=F('used_days') + leave_request.total_days)
        
        elif action == 'reject':
            leave_request.status = 'rejected'
            leave_request.approved_by = request.user
            leave_request.save()
            messages.success(request, f'Leave request rejected for {leave_request.employee.full_name}')
        
        return redirect('manager_dashboard')
    
    return redirect('manager_dashboard')


@login_required
@require_POST
def cancel_leave(request, leave_id):
    leave_request = get_object_or_404(LeaveRequest, id=leave_id, employee=request.user)
    
    if leave_request.status == 'pending':
        leave_request.delete()
        messages.success(request, 'Leave request cancelled and removed!')
    else:
        messages.error(request, 'Only pending requests can be cancelled.')
    
    return redirect('my_leaves')


@login_required
def team_history(request):
    if request.user.role != 'manager':
        messages.error(request, 'Access denied. Manager only.')
        return redirect('account_login')
    
    status_filter = request.GET.get('status', '')
    
    team_leaves = LeaveRequest.objects.filter(
        employee__manager=request.user
    ).select_related('employee', 'leave_type').order_by('-created_at')
    
    if status_filter:
        team_leaves = team_leaves.filter(status=status_filter)
    
    context = {
        'team_leaves': team_leaves,
        'status_filter': status_filter,
    }
    return render(request, 'leaves/team_history.html', context)


@login_required
def all_users(request):
    if request.user.role != 'admin':
        messages.error(request, 'Access denied.')
        return redirect('account_login')
    
    users = User.objects.all()
    return render(request, 'admin/all_users.html', {'users': users})


@login_required
def custom_logout(request):
    logout(request)
    return redirect('account_login')


@login_required
def profile(request):
    if request.method == 'POST':
        current_password = request.POST.get('current_password', '').strip()
        new_password = request.POST.get('new_password', '').strip()
        confirm_password = request.POST.get('confirm_password', '').strip()
        
        # Check if any password field is filled (password change attempt)
        password_fields_filled = current_password or new_password or confirm_password
        
        if password_fields_filled:
            # This is a password change request - validate all fields
            if not current_password:
                messages.error(request, 'Please enter your current password!')
            elif not new_password:
                messages.error(request, 'Please enter a new password!')
            elif not confirm_password:
                messages.error(request, 'Please confirm your new password!')
            elif not request.user.check_password(current_password):
                messages.error(request, 'Current password is incorrect!')
            elif new_password != confirm_password:
                messages.error(request, 'New passwords do not match!')
            elif request.user.check_password(new_password):
                messages.error(request, 'Do not use your old password! Please choose a different password.')
            else:
                try:
                    validate_password(new_password, request.user)
                except ValidationError as error:
                    messages.error(request, ' '.join(error.messages))
                else:
                    request.user.set_password(new_password)
                    request.user.save(update_fields=['password'])
                    from django.contrib.auth import update_session_auth_hash
                    update_session_auth_hash(request, request.user)
                    messages.success(request, 'Password changed successfully!')
        else:
            form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
            if form.is_valid():
                form.save()
                messages.success(request, 'Profile updated successfully!')
            else:
                return render(request, 'account/profile.html', {'form': form, 'user': request.user}, status=400)
        
        # Redirect based on role
        if request.user.role == 'employee':
            return redirect('employee_dashboard')
        elif request.user.role == 'manager':
            return redirect('manager_dashboard')
        else:
            return redirect('admin_dashboard')
    else:
        form = ProfileUpdateForm(instance=request.user)
    
    context = {
        'form': form,
        'user': request.user,
    }
    return render(request, 'account/profile.html', context)


# ============================================
# CHAT FEATURE - Real-time messaging with AJAX
# ============================================

@login_required
def get_chat_users(request):
    """
    CHAT API 1: Get list of users available for chat
    Returns JSON with user list and unread message count
    """
    # Role-based chat access: Employees see managers, Managers see their team
    users = available_chat_users(request.user)
    
    user_list = []
    users = users.annotate(unread_count=Count(
        'sent_messages', filter=Q(sent_messages__receiver=request.user, sent_messages__is_read=False)
    ))
    for user in users:
        user_list.append({
            'id': user.id,
            'name': user.full_name or user.email,
            'email': user.email,
            'role': user.role,
            'unread': user.unread_count
        })
    
    return JsonResponse({'users': user_list})


def available_chat_users(user):
    if user.role == 'employee':
        return User.objects.filter(pk=user.manager_id, role='manager', is_active=True)
    if user.role == 'manager':
        return User.objects.filter(manager=user, role='employee', is_active=True)
    return User.objects.none()


def chat_partner_or_404(user, user_id):
    return get_object_or_404(available_chat_users(user), pk=user_id)


@login_required
def get_messages(request, user_id):
    """
    CHAT API 2: Load chat history between two users
    Returns a recent page of messages with attachment info (images/PDFs)
    """
    other_user = chat_partner_or_404(request.user, user_id)
    before_id = request.GET.get('before')
    if before_id is not None and (not before_id.isdecimal() or int(before_id) < 1):
        return JsonResponse({'error': 'Invalid message cursor.'}, status=400)
    
    # Complex query: Get messages where BOTH users are sender OR receiver
    # This gets the full conversation between two people
    messages_qs = ChatMessage.objects.filter(
        sender__in=[request.user, other_user],
        receiver__in=[request.user, other_user]
    ).select_related('sender')
    if before_id is not None:
        messages_qs = messages_qs.filter(id__lt=before_id)
    recent_messages = list(messages_qs.order_by('-id')[:101])
    has_more = len(recent_messages) > 100
    
    # Mark all received messages as read (removes unread badge)
    ChatMessage.objects.filter(sender=other_user, receiver=request.user, is_read=False).update(is_read=True)
    
    message_list = []
    for msg in reversed(recent_messages[:100]):
        msg_data = {
            'id': msg.id,
            'sender_id': msg.sender.id,
            'sender_name': msg.sender.full_name or msg.sender.email,
            'message': msg.message,
            'is_mine': msg.sender == request.user,
            'time': msg.created_at.strftime('%I:%M %p'),
            'date': msg.created_at.strftime('%b %d, %Y'),
            'has_attachment': bool(msg.attachment),
            'attachment_url': msg.attachment.url if msg.attachment else None,
            'attachment_name': msg.attachment_name or '',
            'is_image': msg.is_image,
            'is_pdf': msg.is_pdf,
        }
        message_list.append(msg_data)
    
    return JsonResponse({'messages': message_list, 'has_more': has_more})


@login_required
def send_message(request):
    """
    CHAT API 3: Send message with optional file attachment (IMAGE/PDF UPLOAD)
    Handles both text messages and file uploads using multipart/form-data
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        # FILE UPLOAD DETECTION: Check if request contains files
        # multipart/form-data = file upload, application/json = text only
        if request.content_type and 'multipart/form-data' in request.content_type:
            receiver_id = request.POST.get('receiver_id')
            message_text = request.POST.get('message', '').strip()
            attachment = request.FILES.get('attachment')  # Get uploaded file
        else:
            data = json.loads(request.body)
            if not isinstance(data, dict):
                return JsonResponse({'error': 'Invalid message data.'}, status=400)
            receiver_id = data.get('receiver_id')
            message_text = data.get('message', '')
            attachment = None

        if not isinstance(message_text, str):
            return JsonResponse({'error': 'Message must be text.'}, status=400)
        message_text = message_text.strip()
        if not isinstance(receiver_id, (str, int)) or isinstance(receiver_id, bool) or not str(receiver_id).isdecimal():
            return JsonResponse({'error': 'Valid receiver ID required.'}, status=400)
        
        if not receiver_id:
            return JsonResponse({'error': 'Receiver ID required'}, status=400)
        
        if not message_text and not attachment:
            return JsonResponse({'error': 'Message or attachment required'}, status=400)
        
        receiver = chat_partner_or_404(request.user, receiver_id)
        if attachment:
            from django.core.validators import FileExtensionValidator
            from django.core.exceptions import ValidationError
            try:
                FileExtensionValidator(['png', 'jpg', 'jpeg', 'gif', 'webp', 'pdf'])(attachment)
            except ValidationError:
                return JsonResponse({'error': 'Only images and PDFs are supported.'}, status=400)
            if attachment.size > 5 * 1024 * 1024:
                return JsonResponse({'error': 'Attachments must be under 5 MB.'}, status=400)
        
        # SAVE MESSAGE WITH ATTACHMENT: Pillow handles image processing
        # Files saved to media/chat_attachments/ folder
        msg = ChatMessage.objects.create(
            sender=request.user,
            receiver=receiver,
            message=message_text,
            attachment=attachment,  # FileField handles upload
            attachment_name=attachment.name if attachment else ''
        )
        
        return JsonResponse({
            'success': True,
            'message': {
                'id': msg.id,
                'sender_id': msg.sender.id,
                'sender_name': msg.sender.full_name or msg.sender.email,
                'message': msg.message,
                'is_mine': True,
                'time': msg.created_at.strftime('%I:%M %p'),
                'date': msg.created_at.strftime('%b %d, %Y'),
                'has_attachment': bool(msg.attachment),
                'attachment_url': msg.attachment.url if msg.attachment else None,
                'attachment_name': msg.attachment_name or '',
                'is_image': msg.is_image,
                'is_pdf': msg.is_pdf,
            }
        })
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid message data.'}, status=400)


@login_required
def check_new_messages(request, user_id):
    """
    CHAT API 4: AJAX POLLING - Check for new messages every 2 seconds
    This is called repeatedly by JavaScript to get real-time updates
    """
    last_id = request.GET.get('last_id', 0)  # Track last message ID to avoid duplicates
    other_user = chat_partner_or_404(request.user, user_id)
    if not str(last_id).isdecimal():
        return JsonResponse({'error': 'Invalid message cursor.'}, status=400)
    
    # Get only NEW messages (id greater than last_id)
    # This prevents re-fetching old messages
    new_messages = ChatMessage.objects.filter(
        sender=other_user,
        receiver=request.user,
        id__gt=last_id  # Only messages after last_id
    ).order_by('created_at')
    
    # Mark new messages as read
    new_messages.update(is_read=True)
    
    message_list = []
    for msg in new_messages:
        message_list.append({
            'id': msg.id,
            'sender_id': msg.sender.id,
            'sender_name': msg.sender.full_name or msg.sender.email,
            'message': msg.message,
            'is_mine': False,
            'time': msg.created_at.strftime('%I:%M %p'),
            'date': msg.created_at.strftime('%b %d, %Y'),
            'has_attachment': bool(msg.attachment),
            'attachment_url': msg.attachment.url if msg.attachment else None,
            'attachment_name': msg.attachment_name or '',
            'is_image': msg.is_image,
            'is_pdf': msg.is_pdf,
        })
    
    return JsonResponse({'messages': message_list})


@login_required
def chat_page(request):
    """Dedicated chat page"""
    return render(request, 'chat/chat.html')


@login_required
def delete_user(request, user_id):
    """Delete a user (admin only)"""
    if request.user.role != 'admin':
        messages.error(request, 'Access denied.')
        return redirect('home')
    
    if request.method == 'POST':
        user_to_delete = get_object_or_404(User, id=user_id)
        if user_to_delete == request.user:
            messages.error(request, 'You cannot delete yourself!')
        else:
            user_to_delete.delete()
            messages.success(request, f'User {user_to_delete.email} deleted successfully!')
    
    return redirect('all_users')
