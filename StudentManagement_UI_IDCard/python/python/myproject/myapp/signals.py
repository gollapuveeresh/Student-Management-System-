import threading
import json
from django.db.models.signals import pre_save, post_save, post_delete
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import Student, AuditLog

# Thread local to store the current user (actor) from middleware
_thread_locals = threading.local()

def set_current_user(user):
    _thread_locals.user = user

def get_current_user():
    return getattr(_thread_locals, 'user', None)


@receiver(pre_save, sender=User)
def capture_user_old_state(sender, instance, **kwargs):
    if instance.pk:
        try:
            old_instance = User.objects.get(pk=instance.pk)
            instance._old_state = {
                'is_staff': old_instance.is_staff,
                'is_superuser': old_instance.is_superuser,
                'is_active': old_instance.is_active,
                'user_permissions': list(old_instance.user_permissions.values_list('id', flat=True)),
                'groups': list(old_instance.groups.values_list('id', flat=True)),
            }
        except User.DoesNotExist:
            instance._old_state = None


@receiver(post_save, sender=User)
def audit_user_changes(sender, instance, created, **kwargs):
    actor = get_current_user()
    
    if created:
        AuditLog.objects.create(
            actor=actor if (actor and actor.is_authenticated) else None,
            action="CREATED",
            target_model="User",
            target_object_id=str(instance.id),
            new_value={'username': instance.username}
        )
    else:
        old_state = getattr(instance, '_old_state', None)
        if old_state:
            new_state = {
                'is_staff': instance.is_staff,
                'is_superuser': instance.is_superuser,
                'is_active': instance.is_active,
                # Note: m2m fields (groups, user_permissions) might not be fully updated at post_save of the instance,
                # but we'll track the core fields for rollback.
            }
            
            # Check Role change
            if (old_state['is_staff'] != new_state['is_staff'] or 
                old_state['is_superuser'] != new_state['is_superuser']):
                
                # Check if this change is actually a rollback being performed
                is_rollback = getattr(instance, '_is_rollback', False)
                
                if not is_rollback:
                    AuditLog.objects.create(
                        actor=actor if (actor and actor.is_authenticated) else None,
                        action="ROLE_CHANGED",
                        target_model="User",
                        target_object_id=str(instance.id),
                        previous_value={'is_staff': old_state['is_staff'], 'is_superuser': old_state['is_superuser']},
                        new_value={'is_staff': new_state['is_staff'], 'is_superuser': new_state['is_superuser']},
                        rollback_available=True,
                        rollback_type="ROLE"
                    )

            # Check Status change
            if old_state['is_active'] != new_state['is_active']:
                
                is_rollback = getattr(instance, '_is_rollback', False)
                
                if not is_rollback:
                    AuditLog.objects.create(
                        actor=actor if (actor and actor.is_authenticated) else None,
                        action="STATUS_CHANGED",
                        target_model="User",
                        target_object_id=str(instance.id),
                        previous_value={'is_active': old_state['is_active']},
                        new_value={'is_active': new_state['is_active']},
                        rollback_available=True,
                        rollback_type="STATUS"
                    )


@receiver(post_save, sender=Student)
def audit_student_save(sender, instance, created, **kwargs):
    actor = get_current_user()
    action = "CREATED" if created else "UPDATED"
    
    AuditLog.objects.create(
        actor=actor if (actor and actor.is_authenticated) else None,
        action=action,
        target_model="Student",
        target_object_id=str(instance.id),
        new_value={'name': instance.name, 'age': instance.age}
    )

@receiver(post_delete, sender=Student)
def audit_student_delete(sender, instance, **kwargs):
    actor = get_current_user()
    
    AuditLog.objects.create(
        actor=actor if (actor and actor.is_authenticated) else None,
        action="DELETED",
        target_model="Student",
        target_object_id=str(instance.id),
        previous_value={'name': instance.name, 'age': instance.age}
    )
