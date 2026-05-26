from django.contrib.auth.hashers import make_password
from django.db import migrations


def create_demo_admin(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    UserProfile = apps.get_model('core', 'UserProfile')

    user, created = User.objects.get_or_create(
        username='demo',
        defaults={
            'first_name': 'Demo',
            'last_name': 'Admin',
            'email': 'demo@local.test',
            'is_staff': True,
            'is_superuser': True,
            'is_active': True,
            'password': make_password('demo123'),
        },
    )

    if not created:
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.save(update_fields=['is_staff', 'is_superuser', 'is_active'])

    UserProfile.objects.update_or_create(
        user=user,
        defaults={'role': 'administrador'},
    )


def remove_demo_admin(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    User.objects.filter(username='demo').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(create_demo_admin, remove_demo_admin),
    ]
