import os
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

class Command(BaseCommand):
    help='Optionally create the first admin from ADMIN_USERNAME/ADMIN_PASSWORD. Never resets existing users.'
    def handle(self,*args,**options):
        name=os.environ.get('ADMIN_USERNAME','')
        pw=os.environ.get('ADMIN_PASSWORD','')
        if not name and not pw:
            self.stdout.write('Admin bootstrap skipped. Use createsuperuser to create a user.')
            return
        if not name:
            raise CommandError('ADMIN_USERNAME is required when ADMIN_PASSWORD is set.')
        User=get_user_model()
        if User.objects.filter(username=name).exists():
            self.stdout.write('Bootstrap username already exists; account unchanged.')
            return
        if not pw:
            raise CommandError('ADMIN_PASSWORD is required for initial creation.')
        user=User(username=name,email=os.environ.get('ADMIN_EMAIL',''),is_superuser=True,is_staff=True)
        try:
            user.full_clean(exclude=['password'])
            validate_password(pw,user)
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages))
        user.set_password(pw)
        user.save()
        self.stdout.write(self.style.SUCCESS('Initial admin created. Remove ADMIN_PASSWORD from deployment variables.'))
