from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken
from .serializers import RegisterSerializer, CustomTokenObtainPairSerializer, UserSerializer
from .permissions import IsAdmin
from .models import College, Course, Student, StudentIDCard, AuditLog
from django.core.paginator import Paginator
from django.http import JsonResponse

def is_admin(user):
    return user.is_staff or user.is_superuser


@login_required(login_url='/login/')
@user_passes_test(is_admin, login_url='/admin-login/')
def home(request):
    colleges = College.objects.all()
    courses = Course.objects.all()
    form_error = None

    if request.method == "POST":
        name = request.POST.get("name")
        age_str = request.POST.get("age")
        college_id_str = request.POST.get("college")
        course_ids = request.POST.getlist("courses")
        photo = request.FILES.get("photo")
        card_number = request.POST.get("card_number", "").strip()

        try:
            age = int(age_str) if age_str else None
        except ValueError:
            age = None
            
        try:
            college_id = int(college_id_str) if college_id_str and college_id_str.isdigit() else None
        except ValueError:
            college_id = None

        if not card_number:
            form_error = "ID card number is required."
        elif not age:
            form_error = "Please enter a valid age."
        elif StudentIDCard.objects.filter(card_number=card_number).exists():
            form_error = f"ID card number '{card_number}' already exists."
        else:
            with transaction.atomic():
                student = Student.objects.create(
                    name=name,
                    age=age,
                    college_id=college_id,
                    photo=photo,
                )
                if course_ids:
                    valid_courses = [int(cid) for cid in course_ids if str(cid).isdigit()]
                    student.courses.set(valid_courses)
                StudentIDCard.objects.create(
                    student=student,
                    card_number=card_number,
                    issue_date=timezone.localdate(),
                )
            return redirect("home")

    search = request.GET.get("search", "").strip()
    college_filter = request.GET.get("college", "")
    course_filter = request.GET.get("course", "")
    sort_param = request.GET.get("sort", "-id")
    page_number = request.GET.get("page", 1)

    students = Student.objects.select_related("college").prefetch_related("courses", "id_card")

    if search:
        students = students.filter(
            Q(name__icontains=search)
            | Q(college__name__icontains=search)
            | Q(courses__title__icontains=search)
            | Q(id_card__card_number__icontains=search)
        ).distinct()

    if college_filter and str(college_filter).isdigit():
        students = students.filter(college_id=int(college_filter))
    if course_filter and str(course_filter).isdigit():
        students = students.filter(courses__id=int(course_filter))

    valid_sort_fields = {
        'name': 'name',
        '-name': '-name',
        'age': 'age',
        '-age': '-age',
        'college': 'college__name',
        '-college': '-college__name',
        'id_card': 'id_card__card_number',
        '-id_card': '-id_card__card_number',
    }
    
    if sort_param in valid_sort_fields:
        students = students.order_by(valid_sort_fields[sort_param])
    else:
        students = students.order_by("-id")

    paginator = Paginator(students, 5)
    page_obj = paginator.get_page(page_number)

    query_params_sort = request.GET.copy()
    if 'page' in query_params_sort:
        del query_params_sort['page']
    if 'sort' in query_params_sort:
        del query_params_sort['sort']
    url_params_sort = query_params_sort.urlencode()

    query_params_page = request.GET.copy()
    if 'page' in query_params_page:
        del query_params_page['page']
    url_params_page = query_params_page.urlencode()

    return render(
        request,
        "home.html",
        {
            "students": page_obj,
            "page_obj": page_obj,
            "search": search,
            "college_filter": college_filter,
            "course_filter": course_filter,
            "current_sort": sort_param,
            "url_params_sort": url_params_sort,
            "url_params_page": url_params_page,
            "colleges": colleges,
            "courses": courses,
            "total_students": Student.objects.count(),
            "total_colleges": College.objects.count(),
            "total_courses": Course.objects.count(),
            "form_error": form_error,
        },
    )


@login_required(login_url='/login/')
@user_passes_test(is_admin, login_url='/admin-login/')
def update_student(request, id):
    student = get_object_or_404(Student, id=id)
    colleges = College.objects.all()
    courses = Course.objects.all()
    form_error = None

    if request.method == "POST":
        student.name = request.POST.get("name")
        age_str = request.POST.get("age")
        college_id_str = request.POST.get("college")
        card_number = request.POST.get("card_number", "").strip()
        
        try:
            student.age = int(age_str) if age_str else 0
        except ValueError:
            form_error = "Please enter a valid age."
            student.age = 0
            
        try:
            student.college_id = int(college_id_str) if college_id_str and str(college_id_str).isdigit() else None
        except ValueError:
            student.college_id = None

        if not card_number:
            form_error = "ID card number is required."

        if not form_error:
            duplicate = StudentIDCard.objects.filter(card_number=card_number).exclude(student=student).exists()
            if duplicate:
                form_error = f"ID card number '{card_number}' already exists."

        if not form_error:
            if request.FILES.get("photo"):
                student.photo = request.FILES.get("photo")

            student.save()
            
            course_ids = request.POST.getlist("courses")
            valid_courses = [int(cid) for cid in course_ids if str(cid).isdigit()]
            student.courses.set(valid_courses)

            StudentIDCard.objects.update_or_create(
                student=student,
                defaults={
                    "card_number": card_number,
                    "issue_date": student.id_card.issue_date if hasattr(student, "id_card") else timezone.localdate(),
                },
            )

            return redirect("home")

    return render(
        request,
        "update.html",
        {
            "student": student,
            "colleges": colleges,
            "courses": courses,
            "selected_courses": student.courses.all(),
            "form_error": form_error,
        },
    )


@login_required(login_url='/login/')
@user_passes_test(is_admin, login_url='/admin-login/')
def delete_student(request, id):
    student = get_object_or_404(Student, id=id)

    if request.method == "POST":
        student.delete()

    return redirect("home")
# ========================
# UI Authentication Views
# ========================

def register_view(request):
    error = None
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        password = request.POST.get("password")
        confirm_password = request.POST.get("confirm_password")

        if not username or not email or not password or not confirm_password:
            error = "All fields are required."
        elif password != confirm_password:
            error = "Passwords do not match."
        elif User.objects.filter(username=username).exists():
            error = "Username already exists."
        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name
            )
            return redirect('login')
            
    return render(request, "register.html", {"error": error})

def login_view(request):
    error = None
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            if user.is_staff or user.is_superuser:
                return redirect('home')
            return redirect('user_dashboard')
        else:
            error = "Invalid credentials."
    return render(request, "login.html", {"error": error})

def admin_login_view(request):
    error = None
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            if user.is_staff or user.is_superuser:
                login(request, user)
                return redirect('home')
            else:
                error = "Access Denied: You do not have admin permissions."
        else:
            error = "Invalid credentials."
    return render(request, "admin_login.html", {"error": error})

@login_required(login_url='/login/')
def user_dashboard_view(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect('home')
    return render(request, "user_dashboard.html")

def logout_view(request):
    logout(request)
    return redirect('login')

# ========================
# API JWT Views
# ========================

class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer

class RegisterAPIView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer

class LogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        return Response({"message": "Successfully logged out."}, status=status.HTTP_200_OK)

class ProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)

class RollbackRoleAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]

    def post(self, request):
        user_id = request.data.get("user_id")
        if not user_id:
            return Response({"detail": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            target_user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"detail": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        log = AuditLog.objects.filter(
            target_model="User",
            target_object_id=str(user_id),
            rollback_available=True,
            rollback_type="ROLE",
            rollback_performed=False
        ).order_by('-timestamp').first()

        if not log or not log.previous_value:
            return Response({"detail": "No role rollback available for this user"}, status=status.HTTP_400_BAD_REQUEST)

        # Restore previous state
        target_user._is_rollback = True
        
        if 'is_staff' in log.previous_value:
            target_user.is_staff = log.previous_value['is_staff']
        if 'is_superuser' in log.previous_value:
            target_user.is_superuser = log.previous_value['is_superuser']
            
        target_user.save()

        # Update log
        log.rollback_performed = True
        log.rollback_performed_by = request.user
        log.rollback_timestamp = timezone.now()
        log.save()

        # Create new audit log for the rollback action itself
        AuditLog.objects.create(
            actor=request.user,
            action="ROLE_ROLLED_BACK",
            target_model="User",
            target_object_id=str(target_user.id),
            previous_value=log.new_value,
            new_value=log.previous_value,
            rollback_available=False
        )

        return Response({"detail": "Role rollback successful"}, status=status.HTTP_200_OK)


class RollbackStatusAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]

    def post(self, request):
        user_id = request.data.get("user_id")
        if not user_id:
            return Response({"detail": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            target_user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"detail": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        log = AuditLog.objects.filter(
            target_model="User",
            target_object_id=str(user_id),
            rollback_available=True,
            rollback_type="STATUS",
            rollback_performed=False
        ).order_by('-timestamp').first()

        if not log or not log.previous_value:
            return Response({"detail": "No status rollback available for this user"}, status=status.HTTP_400_BAD_REQUEST)

        # Restore previous state
        target_user._is_rollback = True
        
        if 'is_active' in log.previous_value:
            target_user.is_active = log.previous_value['is_active']
            
        target_user.save()

        # Update log
        log.rollback_performed = True
        log.rollback_performed_by = request.user
        log.rollback_timestamp = timezone.now()
        log.save()

        # Create new audit log for the rollback action itself
        AuditLog.objects.create(
            actor=request.user,
            action="STATUS_ROLLED_BACK",
            target_model="User",
            target_object_id=str(target_user.id),
            previous_value=log.new_value,
            new_value=log.previous_value,
            rollback_available=False
        )

        return Response({"detail": "Status rollback successful"}, status=status.HTTP_200_OK)