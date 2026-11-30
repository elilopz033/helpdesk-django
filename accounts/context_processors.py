from .roles import es_tecnico, rol_de


def roles(request):
    """Variables disponibles en todas las plantillas: es_tecnico y rol_usuario."""
    user = request.user
    return {"es_tecnico": es_tecnico(user), "rol_usuario": rol_de(user)}