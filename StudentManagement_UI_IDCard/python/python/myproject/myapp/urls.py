# from django.urls import path
# from . import views

# urlpatterns = [
#     path("", views.home, name="home"),
# ]

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from . import views

urlpatterns = [
    # UI Auth
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('admin-login/', views.admin_login_view, name='admin_login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.user_dashboard_view, name='user_dashboard'),
    
    # UI Protected
    path("", views.home, name="home"),
    path("update/<int:id>/", views.update_student, name="update_student"),
    path("delete/<int:id>/", views.delete_student, name="delete_student"),
    path("edit/<int:id>/", views.update_student, name="edit_student"),

    # JWT API
    path('api/auth/register/', views.RegisterAPIView.as_view(), name='api_register'),
    path('api/auth/login/', views.CustomTokenObtainPairView.as_view(), name='api_login'),
    path('api/auth/token/refresh/', TokenRefreshView.as_view(), name='api_token_refresh'),
    path('api/auth/logout/', views.LogoutAPIView.as_view(), name='api_logout'),
    path('api/auth/profile/', views.ProfileAPIView.as_view(), name='api_profile'),
    
    # Access Rollback APIs
    path('api/access/rollback-role/', views.RollbackRoleAPIView.as_view(), name='api_rollback_role'),
    path('api/access/rollback-status/', views.RollbackStatusAPIView.as_view(), name='api_rollback_status'),
]