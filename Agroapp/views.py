from django.shortcuts import render
from django.contrib.auth.models import User, Group
from django.contrib import messages
from django.shortcuts import render, get_object_or_404, redirect

def registro_view(request):
    if request.method == 'POST':
        # Aquí puedes manejar la lógica de registro, como guardar los datos del usuario en la base de datos
        # Por ejemplo:
        # username = request.POST['username']
        # password = request.POST['password']
        # email = request.POST['email']
        # ...
        usuario = request.POST['usuario']
        password = request.POST['password']
        
        if User.objects.filter(username=usuario).exists():
            messages.error(request, 'El nombre de usuario ya está en uso')
            return render(request, 'registro.html')
        

        user = User.objects.create_user(username=usuario, password=password)
        
        user.save()
        return redirect('login')  # Redirige a la página de inicio de sesión después del registro exitoso
    return render(request, 'registro.html')  # Redirige a una página de éxito después del registro

def login_view(request):
    if request.method == 'POST':
        # Aquí puedes manejar la lógica de inicio de sesión, como verificar las credenciales del usuario
        # Por ejemplo:
        # username = request.POST['username']
        # password = request.POST['password']
        # ...
        return redirect('home')  # Redirige a la página principal después del inicio de sesión exitoso
    
    return render(request, 'login.html')  # Redirige a una página de éxito después del registro


def home_view(request):
    return render(request, 'home.html')  # Redirige a la página principal después del inicio de sesión exitoso

#Adios