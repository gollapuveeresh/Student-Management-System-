from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.db import IntegrityError, transaction
from django.db.models import Q
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import College, Course, Student, StudentIDCard
from django.core.paginator import Paginator
from django.http import JsonResponse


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

    paginator = Paginator(students, 10)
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


def delete_student(request, id):
    student = get_object_or_404(Student, id=id)

    if request.method == "POST":
        student.delete()

    return redirect("home")
def hello_api(request):
    data = {
        "msg":"hello"
    }
    return JsonResponse(data)

class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        return Response({
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
        })