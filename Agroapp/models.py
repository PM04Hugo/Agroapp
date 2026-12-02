from django.contrib.auth.models import AbstractUser
from django.db import models


class AbstractUsuario(AbstractUser):
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
    email = models.EmailField(unique=True)   
    telefono = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        abstract = True


class Usuario(AbstractUsuario):
    pass