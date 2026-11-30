from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.roles import GRUPO_TECNICOS

from .models import Categoria, Comentario, Ticket

CLAVE = "clave-de-prueba-123"


class BaseTicketsTest(TestCase):
    """Datos comunes: una categoría y cuatro personas con distintos roles."""

    @classmethod
    def setUpTestData(cls):
        cls.categoria = Categoria.objects.create(nombre="Software")
        grupo, _ = Group.objects.get_or_create(name=GRUPO_TECNICOS)

        cls.solicitante = User.objects.create_user("solicitante", password=CLAVE)
        cls.otro = User.objects.create_user("otro", password=CLAVE)
        cls.tecnico = User.objects.create_user("tecnico", password=CLAVE)
        cls.tecnico.groups.add(grupo)
        cls.admin = User.objects.create_user("admin", password=CLAVE, is_staff=True)

    def crear_ticket(self, **extra):
        datos = {
            "titulo": "Fallo de red",
            "descripcion": "No hay conexión con el servidor",
            "categoria": self.categoria,
            "solicitante": self.solicitante,
        }
        datos.update(extra)
        return Ticket.objects.create(**datos)

    def url_detalle(self, ticket):
        return reverse("ticket_detalle", args=[ticket.pk])


# ---------------------------------------------------------------------------
# Modelo
# ---------------------------------------------------------------------------
class ModeloTicketTests(BaseTicketsTest):
    def test_valores_por_defecto(self):
        """Un ticket nuevo nace Abierto, con prioridad Media y sin fecha de cierre."""
        t = self.crear_ticket()
        self.assertEqual(t.estado, Ticket.Estado.ABIERTO)
        self.assertEqual(t.prioridad, Ticket.Prioridad.MEDIA)
        self.assertIsNone(t.cerrado_el)
        self.assertIsNone(t.tecnico)

    def test_str(self):
        t = self.crear_ticket(titulo="Fallo")
        self.assertEqual(str(t), f"#{t.pk} Fallo")

    def test_fecha_de_cierre_al_resolver(self):
        t = self.crear_ticket()
        t.estado = Ticket.Estado.RESUELTO
        t.save()
        self.assertIsNotNone(t.cerrado_el)

    def test_fecha_de_cierre_al_cerrar(self):
        t = self.crear_ticket()
        t.estado = Ticket.Estado.CERRADO
        t.save()
        self.assertIsNotNone(t.cerrado_el)

    def test_fecha_de_cierre_se_borra_al_reabrir(self):
        t = self.crear_ticket(estado=Ticket.Estado.RESUELTO)
        self.assertIsNotNone(t.cerrado_el)
        t.estado = Ticket.Estado.EN_CURSO
        t.save()
        self.assertIsNone(t.cerrado_el)

    def test_horas_hasta_resolucion(self):
        t = self.crear_ticket()
        self.assertIsNone(t.horas_hasta_resolucion)  # sigue abierto

        # Simulamos que se creó hace 5 horas
        Ticket.objects.filter(pk=t.pk).update(creado=timezone.now() - timedelta(hours=5))
        t.refresh_from_db()
        t.estado = Ticket.Estado.RESUELTO
        t.save()
        self.assertAlmostEqual(t.horas_hasta_resolucion, 5.0, places=1)


# ---------------------------------------------------------------------------
# Acceso sin iniciar sesión
# ---------------------------------------------------------------------------
class AccesoAnonimoTests(BaseTicketsTest):
    def test_las_paginas_exigen_iniciar_sesion(self):
        t = self.crear_ticket()
        rutas = [
            reverse("ticket_lista"),
            reverse("ticket_crear"),
            reverse("ticket_panel"),
            reverse("ticket_exportar"),
            self.url_detalle(t),
        ]
        for ruta in rutas:
            with self.subTest(ruta=ruta):
                resp = self.client.get(ruta)
                self.assertRedirects(resp, f"{reverse('login')}?next={ruta}")


# ---------------------------------------------------------------------------
# Lista
# ---------------------------------------------------------------------------
class ListaTests(BaseTicketsTest):
    def pks_en_lista(self, **parametros):
        resp = self.client.get(reverse("ticket_lista"), parametros)
        self.assertEqual(resp.status_code, 200)
        return [t.pk for t in resp.context["pagina"]]

    def test_usuario_solo_ve_sus_tickets(self):
        propio = self.crear_ticket(titulo="Mi ticket")
        ajeno = self.crear_ticket(titulo="Ticket ajeno", solicitante=self.otro)
        self.client.force_login(self.solicitante)

        pks = self.pks_en_lista()
        self.assertIn(propio.pk, pks)
        self.assertNotIn(ajeno.pk, pks)

    def test_tecnico_ve_todos_los_tickets(self):
        a = self.crear_ticket()
        b = self.crear_ticket(solicitante=self.otro)
        self.client.force_login(self.tecnico)

        pks = self.pks_en_lista()
        self.assertIn(a.pk, pks)
        self.assertIn(b.pk, pks)

    def test_administrador_ve_todos_los_tickets(self):
        a = self.crear_ticket()
        b = self.crear_ticket(solicitante=self.otro)
        self.client.force_login(self.admin)
        self.assertCountEqual(self.pks_en_lista(), [a.pk, b.pk])

    def test_filtro_por_estado(self):
        abierto = self.crear_ticket()
        resuelto = self.crear_ticket(estado=Ticket.Estado.RESUELTO)
        self.client.force_login(self.tecnico)

        self.assertEqual(self.pks_en_lista(estado="RESUELTO"), [resuelto.pk])
        self.assertEqual(self.pks_en_lista(estado="ABIERTO"), [abierto.pk])

    def test_filtro_invalido_se_ignora(self):
        a = self.crear_ticket()
        self.client.force_login(self.tecnico)
        self.assertEqual(self.pks_en_lista(estado="INVENTADO"), [a.pk])

    def test_paginacion_de_diez_en_diez(self):
        for i in range(12):
            self.crear_ticket(titulo=f"Ticket {i}")
        self.client.force_login(self.tecnico)

        resp = self.client.get(reverse("ticket_lista"))
        self.assertEqual(len(resp.context["pagina"]), 10)
        resp = self.client.get(reverse("ticket_lista"), {"pagina": 2})
        self.assertEqual(len(resp.context["pagina"]), 2)


# ---------------------------------------------------------------------------
# Crear
# ---------------------------------------------------------------------------
class CrearTicketTests(BaseTicketsTest):
    def datos_validos(self, **extra):
        datos = {
            "titulo": "Impresora sin tóner",
            "descripcion": "La impresora de la planta 2 no imprime",
            "categoria": self.categoria.pk,
            "prioridad": Ticket.Prioridad.ALTA.value,
        }
        datos.update(extra)
        return datos

    def test_crear_ticket_asigna_al_solicitante_y_redirige(self):
        self.client.force_login(self.solicitante)
        # Aunque intente colar otro solicitante, el servidor pone el suyo
        resp = self.client.post(
            reverse("ticket_crear"), self.datos_validos(solicitante=self.otro.pk)
        )
        ticket = Ticket.objects.get(titulo="Impresora sin tóner")
        self.assertEqual(ticket.solicitante, self.solicitante)
        self.assertEqual(ticket.estado, Ticket.Estado.ABIERTO)
        self.assertRedirects(resp, self.url_detalle(ticket))

    def test_formulario_sin_titulo_no_crea_nada(self):
        self.client.force_login(self.solicitante)
        resp = self.client.post(reverse("ticket_crear"), self.datos_validos(titulo=""))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Ticket.objects.count(), 0)

    def test_categoria_inexistente_no_crea_nada(self):
        self.client.force_login(self.solicitante)
        resp = self.client.post(reverse("ticket_crear"), self.datos_validos(categoria=9999))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Ticket.objects.count(), 0)


# ---------------------------------------------------------------------------
# Detalle y permisos
# ---------------------------------------------------------------------------
class DetalleTests(BaseTicketsTest):
    def test_el_solicitante_puede_ver_su_ticket(self):
        t = self.crear_ticket()
        self.client.force_login(self.solicitante)
        self.assertEqual(self.client.get(self.url_detalle(t)).status_code, 200)

    def test_otro_usuario_recibe_403(self):
        t = self.crear_ticket()
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(self.url_detalle(t)).status_code, 403)

    def test_tecnico_y_administrador_pueden_verlo(self):
        t = self.crear_ticket()
        for persona in (self.tecnico, self.admin):
            with self.subTest(persona=persona.username):
                self.client.force_login(persona)
                self.assertEqual(self.client.get(self.url_detalle(t)).status_code, 200)

    def test_ticket_inexistente_da_404(self):
        self.client.force_login(self.tecnico)
        resp = self.client.get(reverse("ticket_detalle", args=[9999]))
        self.assertEqual(resp.status_code, 404)

    def test_panel_de_gestion_solo_para_tecnicos(self):
        t = self.crear_ticket()
        self.client.force_login(self.solicitante)
        self.assertNotContains(self.client.get(self.url_detalle(t)), "Gestión del ticket")
        self.client.force_login(self.tecnico)
        self.assertContains(self.client.get(self.url_detalle(t)), "Gestión del ticket")


# ---------------------------------------------------------------------------
# Comentarios
# ---------------------------------------------------------------------------
class ComentariosTests(BaseTicketsTest):
    def comentar(self, ticket, **datos):
        return self.client.post(reverse("ticket_comentar", args=[ticket.pk]), datos)

    def test_usuario_no_ve_los_comentarios_internos(self):
        t = self.crear_ticket()
        Comentario.objects.create(ticket=t, autor=self.tecnico, texto="Nota solo del equipo", interno=True)
        Comentario.objects.create(ticket=t, autor=self.tecnico, texto="Respuesta pública", interno=False)

        self.client.force_login(self.solicitante)
        resp = self.client.get(self.url_detalle(t))
        self.assertContains(resp, "Respuesta pública")
        self.assertNotContains(resp, "Nota solo del equipo")

    def test_tecnico_ve_los_comentarios_internos(self):
        t = self.crear_ticket()
        Comentario.objects.create(ticket=t, autor=self.tecnico, texto="Nota solo del equipo", interno=True)

        self.client.force_login(self.tecnico)
        self.assertContains(self.client.get(self.url_detalle(t)), "Nota solo del equipo")

    def test_usuario_puede_comentar_y_se_redirige(self):
        t = self.crear_ticket()
        self.client.force_login(self.solicitante)
        resp = self.comentar(t, texto="Sigue sin funcionar")
        self.assertRedirects(resp, self.url_detalle(t))

        comentario = t.comentarios.get()
        self.assertEqual(comentario.autor, self.solicitante)
        self.assertEqual(comentario.texto, "Sigue sin funcionar")

    def test_usuario_no_puede_crear_comentarios_internos(self):
        """Aunque manipule el formulario y envíe interno=on, se guarda como público."""
        t = self.crear_ticket()
        self.client.force_login(self.solicitante)
        self.comentar(t, texto="Intento colar uno interno", interno="on")
        self.assertFalse(t.comentarios.get().interno)

    def test_tecnico_puede_crear_comentarios_internos(self):
        t = self.crear_ticket()
        self.client.force_login(self.tecnico)
        self.comentar(t, texto="Revisar el firewall", interno="on")
        self.assertTrue(t.comentarios.get().interno)

    def test_comentario_vacio_no_se_guarda(self):
        t = self.crear_ticket()
        self.client.force_login(self.solicitante)
        self.comentar(t, texto="")
        self.assertEqual(t.comentarios.count(), 0)

    def test_no_se_puede_comentar_en_ticket_ajeno(self):
        t = self.crear_ticket()
        self.client.force_login(self.otro)
        resp = self.comentar(t, texto="Me meto donde no debo")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(t.comentarios.count(), 0)

    def test_ticket_cerrado_solo_admite_comentarios_del_equipo_tecnico(self):
        t = self.crear_ticket(estado=Ticket.Estado.CERRADO)

        self.client.force_login(self.solicitante)
        self.comentar(t, texto="¿Puedo comentar?")
        self.assertEqual(t.comentarios.count(), 0)

        self.client.force_login(self.tecnico)
        self.comentar(t, texto="Nota posterior al cierre")
        self.assertEqual(t.comentarios.count(), 1)

    def test_comentar_exige_metodo_post(self):
        t = self.crear_ticket()
        self.client.force_login(self.solicitante)
        resp = self.client.get(reverse("ticket_comentar", args=[t.pk]))
        self.assertEqual(resp.status_code, 405)


# ---------------------------------------------------------------------------
# Gestión: cambiar estado, asignar técnico y notas automáticas
# ---------------------------------------------------------------------------
class GestionTests(BaseTicketsTest):
    def gestionar(self, ticket, estado, tecnico=None):
        return self.client.post(
            reverse("ticket_gestionar", args=[ticket.pk]),
            {"estado": estado, "tecnico": tecnico.pk if tecnico else ""},
        )

    def test_usuario_normal_no_puede_gestionar(self):
        t = self.crear_ticket()
        self.client.force_login(self.solicitante)
        resp = self.gestionar(t, Ticket.Estado.CERRADO.value)
        self.assertEqual(resp.status_code, 403)
        t.refresh_from_db()
        self.assertEqual(t.estado, Ticket.Estado.ABIERTO)

    def test_gestionar_exige_metodo_post(self):
        t = self.crear_ticket()
        self.client.force_login(self.tecnico)
        resp = self.client.get(reverse("ticket_gestionar", args=[t.pk]))
        self.assertEqual(resp.status_code, 405)

    def test_cambiar_estado_y_asignar_crea_nota_publica(self):
        t = self.crear_ticket()
        self.client.force_login(self.tecnico)
        resp = self.gestionar(t, Ticket.Estado.EN_CURSO.value, self.tecnico)
        self.assertRedirects(resp, self.url_detalle(t))

        t.refresh_from_db()
        self.assertEqual(t.estado, Ticket.Estado.EN_CURSO)
        self.assertEqual(t.tecnico, self.tecnico)

        nota = t.comentarios.get()
        self.assertFalse(nota.interno)  # el solicitante también la ve
        self.assertEqual(nota.autor, self.tecnico)
        self.assertIn("Actualización automática", nota.texto)
        self.assertIn("«Abierto»", nota.texto)
        self.assertIn("«En curso»", nota.texto)
        self.assertIn("asignado a tecnico", nota.texto)

    def test_sin_cambios_no_crea_nota(self):
        t = self.crear_ticket()
        self.client.force_login(self.tecnico)
        self.gestionar(t, Ticket.Estado.ABIERTO.value)
        self.assertEqual(t.comentarios.count(), 0)

    def test_reasignar_a_otro_tecnico(self):
        t = self.crear_ticket(tecnico=self.tecnico)
        self.client.force_login(self.admin)
        self.gestionar(t, Ticket.Estado.ABIERTO.value, self.admin)

        t.refresh_from_db()
        self.assertEqual(t.tecnico, self.admin)
        self.assertIn("reasignado de tecnico a admin", t.comentarios.get().texto)

    def test_quitar_la_asignacion(self):
        t = self.crear_ticket(tecnico=self.tecnico)
        self.client.force_login(self.tecnico)
        self.gestionar(t, Ticket.Estado.ABIERTO.value, None)

        t.refresh_from_db()
        self.assertIsNone(t.tecnico)
        self.assertIn("quitado la asignación", t.comentarios.get().texto)

    def test_resolver_guarda_fecha_de_cierre(self):
        t = self.crear_ticket(tecnico=self.tecnico)
        self.client.force_login(self.tecnico)
        self.gestionar(t, Ticket.Estado.RESUELTO.value, self.tecnico)

        t.refresh_from_db()
        self.assertEqual(t.estado, Ticket.Estado.RESUELTO)
        self.assertIsNotNone(t.cerrado_el)
        self.assertIn("«Resuelto»", t.comentarios.get().texto)

    def test_no_se_puede_asignar_a_un_usuario_normal(self):
        t = self.crear_ticket()
        self.client.force_login(self.tecnico)
        self.gestionar(t, Ticket.Estado.EN_CURSO.value, self.otro)

        t.refresh_from_db()
        self.assertIsNone(t.tecnico)
        self.assertEqual(t.estado, Ticket.Estado.ABIERTO)
        self.assertEqual(t.comentarios.count(), 0)


# ---------------------------------------------------------------------------
# Panel de métricas
# ---------------------------------------------------------------------------
class PanelTests(BaseTicketsTest):
    def test_usuario_normal_recibe_403(self):
        self.client.force_login(self.solicitante)
        self.assertEqual(self.client.get(reverse("ticket_panel")).status_code, 403)

    def test_panel_sin_tickets_funciona(self):
        self.client.force_login(self.tecnico)
        resp = self.client.get(reverse("ticket_panel"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["total"], 0)
        self.assertIsNone(resp.context["horas_media"])

    def test_indicadores(self):
        self.crear_ticket(prioridad=Ticket.Prioridad.URGENTE.value)  # abierto, urgente, sin técnico
        self.crear_ticket(estado=Ticket.Estado.EN_CURSO, tecnico=self.tecnico)
        resuelto = self.crear_ticket(estado=Ticket.Estado.RESUELTO, tecnico=self.tecnico)
        # El ticket resuelto tardó 4 horas
        Ticket.objects.filter(pk=resuelto.pk).update(creado=timezone.now() - timedelta(hours=4))

        self.client.force_login(self.tecnico)
        ctx = self.client.get(reverse("ticket_panel")).context

        self.assertEqual(ctx["total"], 3)
        self.assertEqual(ctx["n_activos"], 2)
        self.assertEqual(ctx["urgentes"], 1)
        self.assertEqual(ctx["sin_asignar"], 1)
        self.assertEqual(ctx["finalizados"], 1)
        self.assertAlmostEqual(ctx["horas_media"], 4.0, delta=0.1)

    def test_reparto_por_estado(self):
        self.crear_ticket()
        self.crear_ticket()
        self.crear_ticket(estado=Ticket.Estado.EN_CURSO)
        self.client.force_login(self.tecnico)

        por_estado = self.client.get(reverse("ticket_panel")).context["por_estado"]
        totales = {fila["codigo"]: fila["total"] for fila in por_estado}
        self.assertEqual(totales["ABIERTO"], 2)
        self.assertEqual(totales["EN_CURSO"], 1)
        self.assertEqual(totales["CERRADO"], 0)

    def test_carga_por_tecnico_cuenta_solo_activos(self):
        self.crear_ticket(estado=Ticket.Estado.EN_CURSO, tecnico=self.tecnico)
        self.crear_ticket(estado=Ticket.Estado.RESUELTO, tecnico=self.tecnico)
        self.client.force_login(self.tecnico)

        carga = self.client.get(reverse("ticket_panel")).context["carga"]
        self.assertEqual(len(carga), 1)
        self.assertEqual(carga[0]["nombre"], "tecnico")
        self.assertEqual(carga[0]["total"], 1)        # activos
        self.assertEqual(carga[0]["finalizados"], 1)


# ---------------------------------------------------------------------------
# Exportación CSV
# ---------------------------------------------------------------------------
class ExportarCsvTests(BaseTicketsTest):
    def test_usuario_normal_recibe_403(self):
        self.client.force_login(self.solicitante)
        self.assertEqual(self.client.get(reverse("ticket_exportar")).status_code, 403)

    def test_csv_con_cabecera_y_datos(self):
        self.crear_ticket(titulo="Error al iniciar Excel", tecnico=self.tecnico)
        self.client.force_login(self.tecnico)

        resp = self.client.get(reverse("ticket_exportar"))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp["Content-Type"].startswith("text/csv"))
        self.assertIn("attachment", resp["Content-Disposition"])

        contenido = resp.content.decode("utf-8-sig")
        lineas = contenido.splitlines()
        self.assertEqual(
            lineas[0],
            "id;titulo;categoria;prioridad;estado;solicitante;tecnico;creado;cerrado_el",
        )
        self.assertIn("Error al iniciar Excel", lineas[1])
        self.assertIn("solicitante", lineas[1])
        self.assertIn("tecnico", lineas[1])

    def test_los_textos_que_parecen_formulas_se_neutralizan(self):
        """Evita la inyección de fórmulas al abrir el CSV en Excel."""
        self.crear_ticket(titulo="=CMD()")
        self.client.force_login(self.tecnico)

        contenido = self.client.get(reverse("ticket_exportar")).content.decode("utf-8-sig")
        self.assertIn("'=CMD()", contenido)