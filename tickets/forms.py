from django import forms
from django.contrib.auth.models import User
from django.db.models import Q

from accounts.roles import GRUPO_TECNICOS

from .models import Comentario, Ticket


class TicketForm(forms.ModelForm):
    """Formulario para crear un ticket (lo usa cualquier usuario)."""

    class Meta:
        model = Ticket
        fields = ("titulo", "descripcion", "categoria", "prioridad")
        labels = {
            "titulo": "Título",
            "descripcion": "Descripción del problema",
            "categoria": "Categoría",
            "prioridad": "Prioridad",
        }
        widgets = {
            "titulo": forms.TextInput(attrs={"placeholder": "Resumen breve"}),
            "descripcion": forms.Textarea(attrs={"rows": 5}),
        }


class ComentarioForm(forms.ModelForm):
    """Comentario en un ticket. Solo los técnicos pueden marcarlo como interno."""

    class Meta:
        model = Comentario
        fields = ("texto", "interno")
        labels = {
            "texto": "Escribe un comentario",
            "interno": "Comentario interno (solo lo ve el equipo técnico)",
        }
        widgets = {"texto": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, puede_interno=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not puede_interno:
            del self.fields["interno"]


class GestionTicketForm(forms.ModelForm):
    """Cambiar estado y asignar técnico (solo técnicos y administradores)."""

    class Meta:
        model = Ticket
        fields = ("estado", "tecnico")
        labels = {"estado": "Estado", "tecnico": "Técnico asignado"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tecnico"].queryset = (
            User.objects.filter(Q(groups__name=GRUPO_TECNICOS) | Q(is_staff=True))
            .distinct()
            .order_by("username")
        )
        self.fields["tecnico"].empty_label = "Sin asignar"
        self.fields["tecnico"].required = False