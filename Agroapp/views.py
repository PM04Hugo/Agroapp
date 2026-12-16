import json

from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.core.mail import send_mail
from django.urls import reverse
from datetime import timedelta
from django.utils import timezone
from django.conf import settings
from django.http import JsonResponse

from .tokens import account_activation_token


Usuario = get_user_model()

from rag.responder import generar_respuesta

from rag.responder import (
    SISTEMA,
    MODELO_LLM,
    cliente,
    construir_contexto,
    fuentes_legibles,
    recuperar,
)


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
        
        ##################################################################################################################
        limite = timezone.now() - timedelta(seconds=settings.PASSWORD_RESET_TIMEOUT)
        Usuario.objects.filter(
            is_active=False,
            date_joined__lt=limite,
            is_staff=False,
            is_superuser=False,
        ).delete()
        ## Esto de cara a futuro se podría cambiar a un daemon que corra por detras de todo el sistema, por ahora es una comprobación
        ## Si hay dos simultaneos podría haber problemas, por ello mejor de cara a futuro el daemon, por ahora sirve
        ## Tener en cuenta que solo se muere el usuario en registro, aunque caduque el token sigue existiendo el user
        usuario = request.POST.get('usuario', '').strip().lower()
        nombre = request.POST.get('nombre', 'usuario').strip()
        apellido = request.POST.get('apellido', '').strip()
        telefono = request.POST.get('telefono', '').strip()
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        password2 = request.POST.get('password2')

        if password != password2:
            messages.error(request, "Las contraseñas no coinciden.")
            return redirect('registro')

        if Usuario.objects.filter(username=usuario).exists():
            messages.error(request, 'El nombre de usuario ya está en uso')
            return render(request, 'registro.html')

        if Usuario.objects.filter(email__iexact=email).exists():
            messages.error(request, 'Ya existe una cuenta con este correo')
            return render(request, 'registro.html')

        # Se crea inactivo: no podrá iniciar sesión hasta confirmar el correo
        user = Usuario.objects.create_user(
            username=usuario,
            email=email,
            password=password,
            nombre=nombre,
            apellido=apellido,
            telefono=telefono,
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
    user = Usuario.objects.filter(pk=user_id).first()

    if user and account_activation_token.check_token(user, token):
        user.is_active = True
        user.save()
        messages.success(request, 'Cuenta activada. Ya puedes iniciar sesión.')
        return redirect('login')

    messages.error(request, 'El enlace no es válido o ha caducado.')
    return redirect('login')


def login_view(request):
    if request.method == 'POST':
        usuario = request.POST['usuario'].strip().lower()
        password = request.POST['password']
        
        user = authenticate(request, username=usuario, password=password)
        
        if user is not None:
            if user.is_active:
                login(request, user)
                return redirect('home')
            else:
                messages.error(request, 'Tu cuenta no está activada. Revisa tu correo.')
        else:
            messages.error(request, 'Usuario o contraseña incorrectos.')
        return redirect('login') 
    
    return render(request, 'login.html') 

def logout_view(request):
    logout(request)
    messages.success(request, 'Has cerrado sesión correctamente.')
    return redirect('login')


@login_required
def home_view(request):
    return render(request, 'home.html')

#Adios

@login_required
def rag_view(request):
    return render(request, 'rag.html')

@login_required
@require_POST
def chatapi_view(request):
    try:
        datos = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Petición no válida."}, status=400)

    pregunta = (datos.get("pregunta") or "").strip()
    if not pregunta:
        return JsonResponse({"error": "La pregunta está vacía."}, status=400)
    if len(pregunta) > 1000:
        return JsonResponse({"error": "La pregunta es demasiado larga."}, status=400)

    try:
        respuesta, fuentes = generar_respuesta(pregunta)
    except Exception:
        return JsonResponse({"error": "El asistente no está disponible ahora mismo."}, status=502)

    return JsonResponse({"respuesta": respuesta, "fuentes": fuentes})


def generar_respuesta(pregunta: str):
    """Misma lógica que `responder()`, pero devuelve el texto en vez de imprimirlo."""
    fragmentos = recuperar(pregunta)
    mensaje = f"<contexto>\n{construir_contexto(fragmentos)}\n</contexto>\n\nPregunta: {pregunta}"

    completion = cliente.chat.completions.create(
        model=MODELO_LLM,
        temperature=0.1,
        max_tokens=1200,
        messages=[
            {"role": "system", "content": SISTEMA},
            {"role": "user", "content": mensaje},
        ],
    )
    texto = completion.choices[0].message.content or ""
    return texto, fuentes_legibles(fragmentos)