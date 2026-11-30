from django.contrib import admin

from .models import Categoria, Comentario, Ticket


class ComentarioInline(admin.TabularInline):
    model = Comentario
    extra = 0


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre",)
    search_fields = ("nombre",)


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "titulo",
        "categoria",
        "prioridad",
        "estado",
        "solicitante",
        "tecnico",
        "creado",
    )
    list_filter = ("estado", "prioridad", "categoria")
    search_fields = ("titulo", "descripcion")
    inlines = [ComentarioInline]


@admin.register(Comentario)
class ComentarioAdmin(admin.ModelAdmin):
    list_display = ("ticket", "autor", "interno", "creado")
    list_filter = ("interno",)