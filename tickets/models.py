from django.conf import settings
from django.db import models
from django.utils import timezone


class Categoria(models.Model):
    nombre = models.CharField(max_length=60, unique=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name_plural = "categorías"

    def __str__(self):
        return self.nombre


class Ticket(models.Model):
    class Prioridad(models.TextChoices):
        BAJA = "BAJA", "Baja"
        MEDIA = "MEDIA", "Media"
        ALTA = "ALTA", "Alta"
        URGENTE = "URGENTE", "Urgente"

    class Estado(models.TextChoices):
        ABIERTO = "ABIERTO", "Abierto"
        EN_CURSO = "EN_CURSO", "En curso"
        RESUELTO = "RESUELTO", "Resuelto"
        CERRADO = "CERRADO", "Cerrado"

    titulo = models.CharField(max_length=120)
    descripcion = models.TextField()
    categoria = models.ForeignKey(
        Categoria, on_delete=models.PROTECT, related_name="tickets"
    )
    prioridad = models.CharField(
        max_length=10, choices=Prioridad.choices, default=Prioridad.MEDIA
    )
    estado = models.CharField(
        max_length=10, choices=Estado.choices, default=Estado.ABIERTO
    )
    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tickets_creados",
    )
    tecnico = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tickets_asignados",
    )
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)
    cerrado_el = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creado"]

    def __str__(self):
        return f"#{self.pk} {self.titulo}"

    def save(self, *args, **kwargs):
        # Guarda la fecha de cierre automáticamente al resolver o cerrar
        if self.estado in (self.Estado.RESUELTO, self.Estado.CERRADO):
            if self.cerrado_el is None:
                self.cerrado_el = timezone.now()
        else:
            self.cerrado_el = None
        super().save(*args, **kwargs)

    @property
    def horas_hasta_resolucion(self):
        if self.cerrado_el:
            return round((self.cerrado_el - self.creado).total_seconds() / 3600, 1)
        return None


class Comentario(models.Model):
    ticket = models.ForeignKey(
        Ticket, on_delete=models.CASCADE, related_name="comentarios"
    )
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    texto = models.TextField()
    interno = models.BooleanField(
        default=False, help_text="Solo visible para técnicos y administradores"
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["creado"]

    def __str__(self):
        return f"Comentario de {self.autor} en #{self.ticket_id}"