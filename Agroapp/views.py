from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.core.mail import send_mail
from django.urls import reverse

from .tokens import account_activation_token





####################################################################################

''' if request.method == 'POST':
        usuario = request.POST['usuario']
        password = request.POST['password']
        
        if User.objects.filter(username=usuario).exists():
            messages.error(request, 'El nombre de usuario ya está en uso')
            return render(request, 'registro.html')
        

        user = User.objects.create_user(username=usuario, password=password)
        
        user.save()
        return redirect('login')  
    return render(request, 'registro.html')  '''

####################################################################################

def registro_view(request):
    if request.method == 'POST':
        usuario = request.POST['usuario']
        email = request.POST['email'].lower()
        password = request.POST['password']

        if User.objects.filter(username=usuario).exists():
            messages.error(request, 'El nombre de usuario ya está en uso')
            return render(request, 'registro.html')

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, 'Ya existe una cuenta con este correo')
            return render(request, 'registro.html')

        # Se crea inactivo: no podrá iniciar sesión hasta confirmar el correo
        user = User.objects.create_user(
            username=usuario,
            email=email,
            password=password,
            is_active=False,
        )

        token = account_activation_token.make_token(user)
        enlace = request.build_absolute_uri(reverse('activar', args=[user.pk, token]))

        send_mail(
            "Confirma tu cuenta",
            f"Hola {user.username},\n\nActiva tu cuenta aquí:\n{enlace}\n\nSi no has sido tú, ignora este mensaje.",
            None,
            [user.email],
        )

        messages.success(request, 'Te hemos enviado un correo para confirmar tu cuenta.')
        return redirect('login')

    return render(request, 'registro.html')

def activar_view(request, user_id, token):
    user = User.objects.filter(pk=user_id).first()

    if user and account_activation_token.check_token(user, token):
        user.is_active = True
        user.save()
        messages.success(request, 'Cuenta activada. Ya puedes iniciar sesión.')
        return redirect('login')

    messages.error(request, 'El enlace no es válido o ha caducado.')
    return redirect('login')


def login_view(request):
    if request.method == 'POST':
        usuario = request.POST['usuario']
        password = request.POST['password']
        
        User = authenticate(request, username=usuario, password=password)
        
        if User is not None:
            if User.is_active:
                login(request, User)
                return redirect('home')
            else:
                messages.error(request, 'Tu cuenta no está activada. Revisa tu correo.')
        else:
            messages.error(request, 'Usuario o contraseña incorrectos.')
        return redirect('login') 
    
    return render(request, 'login.html') 


def home_view(request):
    return render(request, 'home.html')

#Adios