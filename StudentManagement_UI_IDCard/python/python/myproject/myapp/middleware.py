from django.http import HttpResponseForbidden, JsonResponse
from .signals import set_current_user
import re

class AccessAuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        
        # Paths that shouldn't be audited or blocked by middleware
        self.exempt_paths = [
            re.compile(r'^/admin/'),
            re.compile(r'^/static/'),
            re.compile(r'^/media/'),
            re.compile(r'^/login/'),
            re.compile(r'^/logout/'),
            re.compile(r'^/admin-login/'),
            re.compile(r'^/api/token/'),
        ]

    def is_exempt(self, path):
        return any(pattern.match(path) for pattern in self.exempt_paths)

    def __call__(self, request):
        # 1. REQUEST HOOK
        user = request.user
        set_current_user(user)

        # Check account status for authenticated non-exempt requests
        if user.is_authenticated and not self.is_exempt(request.path):
            if not user.is_active:
                if request.path.startswith('/api/'):
                    return JsonResponse({"detail": "Your account has been suspended."}, status=403)
                else:
                    return HttpResponseForbidden("Your account has been suspended.")

        # Continue execution
        response = self.get_response(request)

        # 2. RESPONSE HOOK
        # We can perform safe audit processing here if required, without logging sensitive data.
        # Currently, signal-based audit handles model changes, but we could log API access if needed.
        
        return response
