from django.db import models


class College(models.Model):
    name = models.CharField(max_length=120)
    location = models.CharField(max_length=120)

    def __str__(self):
        return f"{self.name} ({self.location})"


class Course(models.Model):
    title = models.CharField(max_length=120)
    code = models.CharField(max_length=20, unique=True)

    def __str__(self):
        return f"{self.code} - {self.title}"


class Student(models.Model):
    name = models.CharField(max_length=100)
    age = models.IntegerField()
    college = models.ForeignKey(College, on_delete=models.CASCADE, related_name="students", null=True, blank=True)
    courses = models.ManyToManyField(Course, related_name="students", blank=True)
    photo = models.ImageField(upload_to="students/", null=True, blank=True)

    def __str__(self):
        return self.name


class StudentIDCard(models.Model):
    student = models.OneToOneField(Student, on_delete=models.CASCADE, related_name="id_card")
    card_number = models.CharField(max_length=30, unique=True)
    issue_date = models.DateField()

    def __str__(self):
        return f"{self.card_number} ({self.student.name})"


class AuditLog(models.Model):
    actor = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs_actor')
    action = models.CharField(max_length=50)
    target_model = models.CharField(max_length=100)
    target_object_id = models.CharField(max_length=255, null=True, blank=True)
    previous_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    rollback_available = models.BooleanField(default=False)
    rollback_type = models.CharField(max_length=50, null=True, blank=True)
    rollback_performed = models.BooleanField(default=False)
    rollback_performed_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs_rollback')
    rollback_timestamp = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.actor} - {self.action} on {self.target_model}"
