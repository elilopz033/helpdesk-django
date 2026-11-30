from django.urls import path

from . import views

urlpatterns = [
    path("", views.lista, name="ticket_lista"),
    path("nuevo/", views.crear, name="ticket_crear"),
    path("panel/", views.panel, name="ticket_panel"),
    path("exportar/", views.exportar_csv, name="ticket_exportar"),
    path("<int:pk>/", views.detalle, name="ticket_detalle"),
    path("<int:pk>/comentar/", views.comentar, name="ticket_comentar"),
    path("<int:pk>/gestionar/", views.gestionar, name="ticket_gestionar"),
]