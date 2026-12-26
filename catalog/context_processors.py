from .models import Book


def library_navigation(request):
    """Provide lightweight global navigation visibility flags."""
    admin_pwd_reset_count = 0
    user = getattr(request, 'user', None)
    if user and user.is_authenticated and (
        user.is_superuser
        or user.is_staff
        or getattr(user, 'role', '') in ('librarian', 'teacher')
    ):
        try:
            admin_pwd_reset_count = user.notifications.filter(
                is_read=False, title__startswith='🔑'
            ).count()
        except Exception:
            admin_pwd_reset_count = 0

    return {
        'has_teacher_books': Book.objects.filter(
            approved=True, is_teacher_book=True
        ).exists(),
        'admin_pwd_reset_count': admin_pwd_reset_count,
    }
