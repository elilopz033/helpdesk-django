"""Roles del helpdesk.

- Usuario: cualquier persona registrada (sin grupo).
- Técnico: pertenece al grupo "Técnicos".
- Administrador: usuario con is_staff o is_superuser.
"""
from functools import wraps

from django.core.exceptions import PermissionDenied

GRUPO_TECNICOS = "Técnicos"


def es_administrador(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def es_tecnico(user):
    """Un administrador también cuenta como técnico."""
    if not user.is_authenticated:
        return False
    return es_administrador(user) or user.groups.filter(name=GRUPO_TECNICOS).exists()


def rol_de(user):
    if es_administrador(user):
        return "Administrador"
    if es_tecnico(user):
        return "Técnico"
    return "Usuario"


def tecnico_requerido(vista):
    """Decorador: solo técnicos y administradores pueden entrar."""

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not es_tecnico(request.user):
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return envoltura