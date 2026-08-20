from django.contrib import admin
from .models import College, Course, Student, StudentIDCard


class StudentIDCardInline(admin.StackedInline):
    model = StudentIDCard
    extra = 1


@admin.register(College)
class CollegeAdmin(admin.ModelAdmin):
    list_display = ("name", "location")
    search_fields = ("name", "location")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "code")
    search_fields = ("title", "code")


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("name", "age", "college", "course_list")
    list_filter = ("college",)
    search_fields = ("name", "college__name", "courses__title")
    filter_horizontal = ("courses",)
    inlines = [StudentIDCardInline]

    @admin.display(description="Courses")
    def course_list(self, obj):
        return ", ".join(course.title for course in obj.courses.all())


@admin.register(StudentIDCard)
class StudentIDCardAdmin(admin.ModelAdmin):
    list_display = ("student", "card_number", "issue_date")
    search_fields = ("card_number", "student__name")
