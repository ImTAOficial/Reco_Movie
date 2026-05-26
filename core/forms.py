from django import forms
from django.contrib.auth.models import User

from .models import UserProfile


class UserAccountForm(forms.Form):
    username = forms.CharField(label='Usuario', max_length=150)
    first_name = forms.CharField(label='Nombres', max_length=150, required=False)
    last_name = forms.CharField(label='Apellidos', max_length=150, required=False)
    email = forms.EmailField(label='Correo', required=False)
    role = forms.ChoiceField(label='Perfil', choices=UserProfile.ROLE_CHOICES)
    password = forms.CharField(
        label='Clave',
        required=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        help_text='Dejalo vacio si no deseas cambiar la clave.',
    )
    is_active = forms.BooleanField(label='Usuario activo', required=False, initial=True)

    def __init__(self, *args, instance=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance = instance

        if instance:
            profile = getattr(instance, 'profile', None)
            self.fields['username'].initial = instance.username
            self.fields['first_name'].initial = instance.first_name
            self.fields['last_name'].initial = instance.last_name
            self.fields['email'].initial = instance.email
            self.fields['role'].initial = profile.role if profile else UserProfile.ROLE_CLIENT
            self.fields['is_active'].initial = instance.is_active
        else:
            self.fields['password'].required = True
            self.fields['password'].help_text = 'Necesaria para crear el usuario.'

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        queryset = User.objects.filter(username__iexact=username)

        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)

        if queryset.exists():
            raise forms.ValidationError('Ya existe un usuario con ese nombre.')

        return username

    def clean_password(self):
        password = self.cleaned_data.get('password', '')

        if not self.instance and not password:
            raise forms.ValidationError('La clave es obligatoria para usuarios nuevos.')

        if password and len(password) < 6:
            raise forms.ValidationError('La clave debe tener al menos 6 caracteres.')

        return password

    def save(self):
        user = self.instance or User()
        user.username = self.cleaned_data['username']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.email = self.cleaned_data['email']
        user.is_active = self.cleaned_data['is_active']

        password = self.cleaned_data.get('password')
        if password:
            user.set_password(password)

        user.save()
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = self.cleaned_data['role']
        profile.save()

        return user
